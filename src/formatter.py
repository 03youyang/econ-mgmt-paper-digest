"""HTML and plain-text email formatter for the daily academic paper digest."""

from __future__ import annotations

import html
from collections import OrderedDict
from datetime import datetime
from typing import Dict, List, Tuple

from models import Paper

CATEGORY_META: Dict[str, Tuple[str, str]] = {
    "Econ Top 5": ("#b91c1c", "#fef2f2"),
    "Econ General & Review": ("#9a3412", "#fff7ed"),
    "Econ Field Top": ("#1d4ed8", "#eff6ff"),
    "Finance Top 3": ("#047857", "#ecfdf5"),
    "Management Top": ("#6d28d9", "#f5f3ff"),
    "NBER Working Papers": ("#0f766e", "#f0fdfa"),
}

CATEGORY_ORDER = [
    "Econ Top 5",
    "Econ General & Review",
    "Econ Field Top",
    "Finance Top 3",
    "Management Top",
    "NBER Working Papers",
]


def _group_by_category(papers: List[Paper]) -> "OrderedDict[str, List[Paper]]":
    grouped: "OrderedDict[str, List[Paper]]" = OrderedDict()
    for cat in CATEGORY_ORDER:
        items = [p for p in papers if p.category == cat]
        if items:
            grouped[cat] = items
    for p in papers:
        if p.category not in grouped:
            grouped.setdefault(p.category, []).append(p)
    return grouped


def render_subject(papers: List[Paper], run_date: datetime) -> str:
    date_str = run_date.strftime("%Y-%m-%d")
    total = len(papers)
    if total == 0:
        return f"[Paper Digest] {date_str} | 今日暂无新论文更新"
    top5 = sum(1 for p in papers if p.category == "Econ Top 5")
    nber = sum(1 for p in papers if p.category == "NBER Working Papers")
    mgmt = sum(1 for p in papers if p.category == "Management Top")
    parts = [f"{total} 篇新论文"]
    highlights = []
    if top5:
        highlights.append(f"Top5:{top5}")
    if mgmt:
        highlights.append(f"管理学:{mgmt}")
    if nber:
        highlights.append(f"NBER:{nber}")
    if highlights:
        parts.append(" / ".join(highlights))
    return f"[Paper Digest] {date_str} | " + " · ".join(parts)


def render_plain_text(papers: List[Paper], run_date: datetime, lookback_days: int) -> str:
    date_str = run_date.strftime("%Y-%m-%d")
    lines = [
        f"Economics, Finance & Management Top Journal Daily Digest ({date_str})",
        f"Total new papers: {len(papers)} (rolling {lookback_days}-day window, deduplicated)",
        "=" * 72,
        "",
    ]
    if not papers:
        lines.append("No new papers were indexed across the tracked journals and NBER feed today.")
        return "\n".join(lines)

    grouped = _group_by_category(papers)
    for cat, items in grouped.items():
        lines.append(f"## {cat} ({len(items)})")
        lines.append("-" * 72)
        for idx, p in enumerate(items, 1):
            authors = ", ".join(p.authors) if p.authors else "Authors not listed"
            subfield = f" [{p.subfield}]" if p.subfield else ""
            lines.append(f"{idx}. {p.title}")
            lines.append(f"   Journal : {p.journal}{subfield} | Date: {p.published_date}")
            lines.append(f"   Authors : {authors}")
            lines.append(f"   Link    : {p.url}")
            if p.abstract:
                lines.append(f"   Abstract: {p.abstract}")
            else:
                lines.append("   Abstract: (Not provided by publisher API — open link to view on journal site)")
            lines.append("")
    return "\n".join(lines)


def render_html(papers: List[Paper], run_date: datetime, lookback_days: int) -> str:
    date_str = run_date.strftime("%Y-%m-%d")
    grouped = _group_by_category(papers)

    summary_pills = []
    for cat, items in grouped.items():
        fg, bg = CATEGORY_META.get(cat, ("#334155", "#f1f5f9"))
        anchor = cat.lower().replace(" ", "-").replace("&", "and")
        summary_pills.append(
            f'<a href="#{anchor}" style="display:inline-block;margin:4px 6px 4px 0;padding:6px 12px;'
            f'border-radius:999px;background:{bg};color:{fg};font-size:13px;font-weight:600;'
            f'text-decoration:none;border:1px solid {fg}22;">'
            f'{html.escape(cat)} ({len(items)})</a>'
        )

    sections_html = []
    for cat, items in grouped.items():
        fg, bg = CATEGORY_META.get(cat, ("#334155", "#f1f5f9"))
        anchor = cat.lower().replace(" ", "-").replace("&", "and")
        cards = []
        for p in items:
            title_esc = html.escape(p.title)
            url_esc = html.escape(p.url)
            journal_esc = html.escape(p.journal)
            date_esc = html.escape(p.published_date)
            authors_esc = html.escape(", ".join(p.authors)) if p.authors else "Authors not listed"
            subfield_badge = (
                f'<span style="display:inline-block;margin-left:6px;padding:2px 8px;border-radius:4px;'
                f'background:#f1f5f9;color:#475569;font-size:11px;font-weight:600;">'
                f'{html.escape(p.subfield)}</span>'
                if p.subfield
                else ""
            )
            if p.abstract:
                abstract_block = (
                    f'<p style="margin:10px 0 12px 0;color:#334155;font-size:14px;line-height:1.65;">'
                    f'{html.escape(p.abstract)}</p>'
                )
            else:
                abstract_block = (
                    '<p style="margin:10px 0 12px 0;color:#94a3b8;font-size:13px;font-style:italic;">'
                    'Abstract not exposed by publisher API yet — click the link below to read on the journal website.</p>'
                )

            cards.append(
                f"""
                <div style="background:#ffffff;border:1px solid #e2e8f0;border-left:4px solid {fg};
                            border-radius:8px;padding:16px 18px;margin-bottom:14px;">
                  <div style="margin-bottom:6px;">
                    <span style="display:inline-block;padding:2px 8px;border-radius:4px;background:{bg};
                                 color:{fg};font-size:12px;font-weight:700;">{journal_esc}</span>
                    {subfield_badge}
                    <span style="color:#64748b;font-size:12px;margin-left:8px;">{date_esc}</span>
                  </div>
                  <h3 style="margin:6px 0 6px 0;font-size:16px;line-height:1.4;font-weight:700;">
                    <a href="{url_esc}" target="_blank" rel="noopener noreferrer"
                       style="color:#0f172a;text-decoration:none;">{title_esc}</a>
                  </h3>
                  <div style="color:#475569;font-size:13px;margin-bottom:8px;">{authors_esc}</div>
                  {abstract_block}
                  <div>
                    <a href="{url_esc}" target="_blank" rel="noopener noreferrer"
                       style="display:inline-block;font-size:13px;font-weight:600;color:{fg};
                              text-decoration:none;">Read Paper &rarr;</a>
                  </div>
                </div>
                """
            )

        sections_html.append(
            f"""
            <div id="{anchor}" style="margin-top:26px;">
              <h2 style="margin:0 0 12px 0;padding-bottom:8px;border-bottom:2px solid {fg};
                         color:#0f172a;font-size:18px;font-weight:700;">
                {html.escape(cat)}
                <span style="color:#64748b;font-size:14px;font-weight:500;">({len(items)})</span>
              </h2>
              {"".join(cards)}
            </div>
            """
        )

    body_content = (
        "".join(sections_html)
        if sections_html
        else (
            '<div style="background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:24px;'
            'text-align:center;color:#64748b;margin-top:20px;">'
            "No new papers were indexed across the tracked journals and NBER feed today."
            "</div>"
        )
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Daily Academic Paper Digest - {date_str}</title>
</head>
<body style="margin:0;padding:0;background:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;color:#0f172a;">
  <div style="max-width:780px;margin:0 auto;padding:24px 16px;">
    <div style="background:linear-gradient(135deg,#0f172a 0%,#1e293b 100%);color:#ffffff;
                border-radius:12px;padding:24px 26px;">
      <div style="font-size:12px;letter-spacing:0.08em;text-transform:uppercase;color:#94a3b8;font-weight:600;">
        Daily Research Monitor
      </div>
      <h1 style="margin:6px 0 8px 0;font-size:22px;line-height:1.3;font-weight:700;">
        Econ, Finance &amp; Management Top Journal Digest
      </h1>
      <div style="font-size:14px;color:#cbd5e1;">
        {date_str} &middot; <strong>{len(papers)}</strong> new papers captured (rolling {lookback_days}-day window, deduplicated)
      </div>
    </div>

    <div style="margin-top:16px;">
      {"".join(summary_pills)}
    </div>

    {body_content}

    <div style="margin-top:32px;padding-top:16px;border-top:1px solid #e2e8f0;
                color:#94a3b8;font-size:12px;text-align:center;">
      Automated digest via Crossref API &amp; NBER RSS &middot; Edit <code>config/journals.json</code> to customize tracked journals.
    </div>
  </div>
</body>
</html>
"""
