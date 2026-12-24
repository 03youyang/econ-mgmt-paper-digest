"""Data models for the daily academic paper digest."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class JournalConfig:
    name: str
    abbr: str
    category: str
    subfield: str
    issns: List[str]


@dataclass
class Paper:
    paper_id: str
    title: str
    abstract: str
    url: str
    journal: str
    category: str
    subfield: str = ""
    authors: List[str] = field(default_factory=list)
    published_date: str = ""
    source: str = "crossref"
