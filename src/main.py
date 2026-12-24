"""Entrypoint for the daily Economics, Finance & Management Top Journal Digest."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Tuple

# Ensure src/ imports work whether run as `python src/main.py` or from repo root
SRC_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SRC_DIR.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from fetcher import fetch_crossref_papers, fetch_nber_working_papers
from formatter import render_html, render_plain_text, render_subject
from mailer import send_email
from models import JournalConfig, Paper
from storage import SeenStore


def load_dotenv(env_path: Path) -> None:
    """Zero-dependency .env loader (does not overwrite existing environment variables)."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def load_config(config_path: Path) -> Tuple[List[JournalConfig], dict]:
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    journals = [
        JournalConfig(
            name=j["name"],
            abbr=j["abbr"],
            category=j["category"],
            subfield=j.get("subfield", ""),
            issns=j["issns"],
        )
        for j in raw.get("journals", [])
    ]
    nber_cfg = raw.get("nber_rss") or {}
    return journals, nber_cfg


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Capture latest Econ/Finance/Management top journal papers & NBER working papers and email a daily digest."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=PROJECT_ROOT / "config" / "journals.json",
        help="Path to journals.json configuration file.",
    )
    parser.add_argument(
        "--state",
        type=Path,
        default=PROJECT_ROOT / "data" / "seen_papers.json",
        help="Path to deduplication state file.",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="Rolling lookback window in days for Crossref journals (default: LOOKBACK_DAYS env or 3).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch papers and write HTML/text preview to output/ without sending email or updating seen state.",
    )
    parser.add_argument(
        "--no-state",
        action="store_true",
        help="Ignore previously seen paper IDs (useful when generating a sample preview).",
    )
    parser.add_argument(
        "--no-enrich",
        action="store_true",
        help="Skip secondary OpenAlex/Semantic Scholar abstract fallback lookups.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "output",
        help="Directory to write latest_digest.html preview.",
    )
    return parser.parse_args()


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    args = parse_args()

    recipient = (os.getenv("RECIPIENT_EMAIL") or "").strip()
    mailto = (os.getenv("CROSSREF_MAILTO") or recipient or "paper-digest@example.com").strip()
    lookback_days = args.days if args.days is not None else int(os.getenv("LOOKBACK_DAYS") or "3")
    nber_lookback_days = int(os.getenv("NBER_LOOKBACK_DAYS") or "10")
    send_empty = (os.getenv("SEND_EMPTY_DIGEST") or "false").strip().lower() in ("1", "true", "yes")
    tz_offset_hours = int(os.getenv("DISPLAY_TZ_OFFSET_HOURS") or "8")

    run_date = datetime.now(timezone(timedelta(hours=tz_offset_hours)))
    journals, nber_cfg = load_config(args.config)
    print(f"[INFO] Loaded {len(journals)} journals from {args.config}")

    all_papers: List[Paper] = []

    print(f"[INFO] Querying Crossref API (lookback={lookback_days} days)...")
    crossref_papers = fetch_crossref_papers(
        journals,
        lookback_days=lookback_days,
        mailto=mailto,
        enrich_abstracts=not args.no_enrich,
    )
    print(f"[INFO] Crossref returned {len(crossref_papers)} candidate articles.")
    all_papers.extend(crossref_papers)

    if nber_cfg.get("enabled", True) and nber_cfg.get("url"):
        print(f"[INFO] Fetching NBER Working Papers RSS ({nber_cfg['url']})...")
        nber_papers = fetch_nber_working_papers(
            nber_cfg["url"],
            category=nber_cfg.get("category", "NBER Working Papers"),
            mailto=mailto,
            lookback_days=nber_lookback_days,
        )
        print(f"[INFO] NBER RSS returned {len(nber_papers)} candidate working papers.")
        all_papers.extend(nber_papers)

    store = SeenStore(args.state)
    if args.no_state:
        new_papers = all_papers
    else:
        new_papers = [p for p in all_papers if not store.has_seen(p.paper_id)]

    print(f"[INFO] New unseen papers to include in digest: {len(new_papers)}")

    subject = render_subject(new_papers, run_date)
    plain_body = render_plain_text(new_papers, run_date, lookback_days)
    html_body = render_html(new_papers, run_date, lookback_days)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    html_preview_path = args.output_dir / "latest_digest.html"
    txt_preview_path = args.output_dir / "latest_digest.txt"
    html_preview_path.write_text(html_body, encoding="utf-8")
    txt_preview_path.write_text(plain_body, encoding="utf-8")
    print(f"[INFO] Saved preview to {html_preview_path}")

    if args.dry_run:
        print(f"[DRY-RUN] Subject: {subject}")
        print("[DRY-RUN] Email not sent and state file not modified.")
        return 0

    if not new_papers and not send_empty:
        print("[INFO] No new papers today and SEND_EMPTY_DIGEST=false; skipping email.")
        return 0

    smtp_host = (os.getenv("SMTP_HOST") or "smtp.gmail.com").strip()
    smtp_port = int(os.getenv("SMTP_PORT") or "465")
    smtp_user = (os.getenv("SMTP_USER") or recipient).strip()
    smtp_password = (os.getenv("SMTP_PASSWORD") or "").strip()

    if not recipient:
        print("[ERROR] RECIPIENT_EMAIL is not set. Please set it in .env or GitHub Actions Secrets/Variables.", file=sys.stderr)
        return 1

    if not smtp_user:
        print("[ERROR] SMTP_USER is not set. Please set it in .env or GitHub Actions Secrets.", file=sys.stderr)
        return 1

    if not smtp_password:
        print(
            "[ERROR] SMTP_PASSWORD is not set. Please set it in .env or GitHub Actions Secrets "
            "(for Gmail, create a 16-character App Password).",
            file=sys.stderr,
        )
        return 1

    print(f"[INFO] Sending email to {recipient} via {smtp_host}:{smtp_port} ...")
    send_email(
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_user=smtp_user,
        smtp_password=smtp_password,
        recipient=recipient,
        subject=subject,
        plain_body=plain_body,
        html_body=html_body,
    )
    print("[INFO] Email sent successfully!")

    if not args.no_state and new_papers:
        store.mark_seen(p.paper_id for p in new_papers)
        store.save()
        print(f"[INFO] Updated {args.state} ({len(store)} tracked papers).")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
