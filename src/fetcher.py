"""Fetch latest papers from Crossref API and NBER RSS (pure Python stdlib)."""

from __future__ import annotations

import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Dict, List, Optional, Sequence

from models import JournalConfig, Paper

NOISE_TITLE_PATTERNS = re.compile(
    r"^(?:"
    r"editorial\s+board|front\s+matter|back\s+matter|issue\s+information|cover\s+image|"
    r"table\s+of\s+contents|contents|masthead|index\s+to\s+volume|erratum|corrigendum|"
    r"correction\s+to|retraction|list\s+of\s+reviewers|referees|acknowledg(?:e)?ments?\s+to\s+reviewers|"
    r"call\s+for\s+papers|forthcoming\s+papers|books\s+received|book\s+reviews?|"
    r"notes\s+on\s+contributors|about\s+the\s+authors|volume\s+\d+\s+index"
    r")\b",
    re.IGNORECASE,
)

JATS_TAG_RE = re.compile(r"<[^>]+>")
MULTISPACE_RE = re.compile(r"\s+")
LEADING_ABSTRACT_RE = re.compile(r"^(?:abstract|summary)\s*[:.\-—]?\s*", re.IGNORECASE)


def _clean_text(raw: Optional[str], strip_abstract_prefix: bool = False) -> str:
    if not raw:
        return ""
    text = JATS_TAG_RE.sub(" ", raw)
    text = html.unescape(text)
    text = MULTISPACE_RE.sub(" ", text).strip()
    if strip_abstract_prefix:
        text = LEADING_ABSTRACT_RE.sub("", text).strip()
    return text


def _http_get(
    url: str,
    *,
    mailto: str,
    timeout: int = 25,
    retries: int = 3,
    extra_headers: Optional[Dict[str, str]] = None,
) -> bytes:
    headers = {
        "User-Agent": f"EconMgmtPaperDigest/1.0 (mailto:{mailto})",
        "Accept": "application/json, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    if extra_headers:
        headers.update(extra_headers)

    last_err: Optional[Exception] = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(2 ** (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < retries - 1:
                time.sleep(2 ** (attempt + 1))
                continue
            raise
    if last_err:
        raise last_err
    raise RuntimeError(f"Failed to fetch {url}")


def _extract_authors(item: dict) -> List[str]:
    authors: List[str] = []
    for a in item.get("author") or []:
        given = (a.get("given") or "").strip()
        family = (a.get("family") or "").strip()
        name = f"{given} {family}".strip() or (a.get("name") or "").strip()
        if name:
            authors.append(name)
    return authors


def _extract_date(item: dict) -> str:
    created = (item.get("created") or {}).get("date-time")
    if isinstance(created, str) and len(created) >= 10:
        return created[:10]
    for key in ("published-online", "published-print", "issued", "deposited"):
        parts = (item.get(key) or {}).get("date-parts")
        if parts and parts[0]:
            dp = parts[0]
            if len(dp) >= 3:
                return f"{dp[0]:04d}-{dp[1]:02d}-{dp[2]:02d}"
            if len(dp) == 2:
                return f"{dp[0]:04d}-{dp[1]:02d}"
            if len(dp) == 1:
                return f"{dp[0]:04d}"
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _reconstruct_openalex_abstract(inverted_index: Optional[dict]) -> str:
    if not isinstance(inverted_index, dict) or not inverted_index:
        return ""
    words_by_pos: Dict[int, str] = {}
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int):
                words_by_pos[pos] = word
    if not words_by_pos:
        return ""
    ordered = [words_by_pos[i] for i in sorted(words_by_pos.keys())]
    return _clean_text(" ".join(ordered), strip_abstract_prefix=True)


def _enrich_missing_abstracts(papers: List[Paper], mailto: str) -> None:
    """Best-effort abstract fallback via OpenAlex / Semantic Scholar for Elsevier/Chicago/AOM papers."""
    missing = [p for p in papers if not p.abstract and p.paper_id.startswith("doi:")]
    if not missing:
        return

    openalex_key = os.getenv("OPENALEX_API_KEY", "").strip()
    s2_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "").strip()

    # Limit enrichment calls per run to stay fast and polite.
    for paper in missing[:30]:
        doi = paper.paper_id[4:]
        encoded_doi = urllib.parse.quote(doi, safe="")

        # 1) Try OpenAlex DOI lookup
        try:
            oa_url = f"https://api.openalex.org/works/https://doi.org/{encoded_doi}"
            if openalex_key:
                oa_url += f"?api_key={urllib.parse.quote(openalex_key)}"
            raw = _http_get(oa_url, mailto=mailto, timeout=10, retries=1)
            data = json.loads(raw.decode("utf-8"))
            abstract = _reconstruct_openalex_abstract(data.get("abstract_inverted_index"))
            if abstract:
                paper.abstract = abstract
                continue
        except Exception:
            pass

        # 2) Try Semantic Scholar Graph API
        try:
            s2_url = f"https://api.semanticscholar.org/graph/v1/paper/DOI:{encoded_doi}?fields=abstract"
            extra = {"x-api-key": s2_key} if s2_key else None
            raw = _http_get(s2_url, mailto=mailto, timeout=10, retries=1, extra_headers=extra)
            data = json.loads(raw.decode("utf-8"))
            abstract = _clean_text(data.get("abstract"), strip_abstract_prefix=True)
            if abstract:
                paper.abstract = abstract
        except Exception:
            pass


def fetch_crossref_papers(
    journals: Sequence[JournalConfig],
    *,
    lookback_days: int = 3,
    mailto: str = "your_email@example.com",
    batch_size: int = 10,
    enrich_abstracts: bool = True,
) -> List[Paper]:
    """Query Crossref in fast ISSN batches for newly created journal articles."""
    since_date = (datetime.now(timezone.utc) - timedelta(days=lookback_days)).strftime("%Y-%m-%d")

    # Map normalized ISSN -> JournalConfig
    issn_to_journal: Dict[str, JournalConfig] = {}
    for j in journals:
        for issn in j.issns:
            issn_to_journal[issn.upper().strip()] = j

    papers_by_id: Dict[str, Paper] = {}
    journal_list = list(journals)

    for start in range(0, len(journal_list), batch_size):
        chunk = journal_list[start : start + batch_size]
        filter_parts = [f"issn:{issn}" for j in chunk for issn in j.issns]
        filter_parts.append(f"from-created-date:{since_date}")
        filter_parts.append("type:journal-article")
        filter_str = ",".join(filter_parts)

        cursor = "*"
        pages_fetched = 0
        while cursor and pages_fetched < 5:
            params = urllib.parse.urlencode(
                {
                    "filter": filter_str,
                    "rows": 100,
                    "sort": "created",
                    "order": "desc",
                    "cursor": cursor,
                    "mailto": mailto,
                    "select": "DOI,title,abstract,author,ISSN,container-title,created,published-online,published-print,issued,URL",
                }
            )
            url = f"https://api.crossref.org/works?{params}"
            try:
                raw = _http_get(url, mailto=mailto, timeout=25, retries=3)
                payload = json.loads(raw.decode("utf-8"))
            except Exception as exc:
                print(f"[WARN] Crossref batch {start}..{start + len(chunk) - 1} failed: {exc}")
                break

            msg = payload.get("message") or {}
            items = msg.get("items") or []
            if not items:
                break

            for item in items:
                doi = (item.get("DOI") or "").strip().lower()
                titles = item.get("title") or []
                title = _clean_text(titles[0] if titles else "")
                if not doi or not title:
                    continue
                if NOISE_TITLE_PATTERNS.search(title):
                    continue

                matched_journal: Optional[JournalConfig] = None
                for raw_issn in item.get("ISSN") or []:
                    key = str(raw_issn).upper().strip()
                    if key in issn_to_journal:
                        matched_journal = issn_to_journal[key]
                        break
                if not matched_journal:
                    continue

                paper_id = f"doi:{doi}"
                if paper_id in papers_by_id:
                    continue

                abstract = _clean_text(item.get("abstract"), strip_abstract_prefix=True)
                link = (item.get("URL") or "").strip() or f"https://doi.org/{doi}"
                papers_by_id[paper_id] = Paper(
                    paper_id=paper_id,
                    title=title,
                    abstract=abstract,
                    url=link,
                    journal=f"{matched_journal.name} ({matched_journal.abbr})",
                    category=matched_journal.category,
                    subfield=matched_journal.subfield,
                    authors=_extract_authors(item),
                    published_date=_extract_date(item),
                    source="crossref",
                )

            next_cursor = msg.get("next-cursor")
            pages_fetched += 1
            if len(items) < 100 or not next_cursor or next_cursor == cursor:
                break
            cursor = next_cursor

        # Polite pause between batches
        time.sleep(0.2)

    papers = list(papers_by_id.values())
    if enrich_abstracts:
        _enrich_missing_abstracts(papers, mailto=mailto)

    papers.sort(key=lambda p: (p.published_date, p.journal, p.title), reverse=True)
    return papers


def fetch_nber_working_papers(
    rss_url: str,
    *,
    category: str = "NBER Working Papers",
    mailto: str = "your_email@example.com",
    lookback_days: int = 10,
) -> List[Paper]:
    """Fetch new NBER Working Papers from the official NBER RSS feed."""
    try:
        raw = _http_get(rss_url, mailto=mailto, timeout=25, retries=3)
    except Exception as exc:
        print(f"[WARN] NBER RSS fetch failed ({rss_url}): {exc}")
        return []

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        print(f"[WARN] NBER RSS XML parse failed: {exc}")
        return []

    cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
    papers: List[Paper] = []

    for item in root.findall(".//item"):
        raw_title = (item.findtext("title") or "").strip()
        raw_link = (item.findtext("link") or "").strip()
        raw_desc = (item.findtext("description") or "").strip()
        raw_pub = (item.findtext("pubDate") or "").strip()

        if not raw_title or not raw_link:
            continue

        # Clean tracking fragment #fromrss
        clean_link = raw_link.split("#")[0]

        # NBER title format: "Paper Title -- by Author One, Author Two"
        title = raw_title
        authors: List[str] = []
        if " -- by " in raw_title:
            title_part, author_part = raw_title.split(" -- by ", 1)
            title = _clean_text(title_part)
            authors = [a.strip() for a in author_part.split(",") if a.strip()]
        else:
            title = _clean_text(raw_title)

        pub_date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if raw_pub:
            try:
                dt = parsedate_to_datetime(raw_pub)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                if dt < cutoff:
                    continue
                pub_date_str = dt.astimezone(timezone.utc).strftime("%Y-%m-%d")
            except (TypeError, ValueError):
                pass

        # Stable ID from NBER paper number e.g. w36147
        match = re.search(r"/papers/(w\d+)", clean_link, re.IGNORECASE)
        paper_id = f"nber:{match.group(1).lower()}" if match else f"nber:{clean_link}"

        abstract = _clean_text(raw_desc, strip_abstract_prefix=True)
        papers.append(
            Paper(
                paper_id=paper_id,
                title=title,
                abstract=abstract,
                url=clean_link,
                journal="NBER Working Papers",
                category=category,
                subfield="Working Paper",
                authors=authors,
                published_date=pub_date_str,
                source="nber_rss",
            )
        )

    return papers
