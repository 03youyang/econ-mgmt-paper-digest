"""Lightweight JSON-backed deduplication store for sent papers."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Iterable


class SeenStore:
    """Tracks paper IDs already emailed so rolling lookback windows never duplicate."""

    def __init__(self, path: Path, retention_days: int = 90) -> None:
        self.path = path
        self.retention_days = retention_days
        self._records: Dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            self._records = {}
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._records = {str(k): str(v) for k, v in raw.items()}
        except (OSError, json.JSONDecodeError):
            self._records = {}

    def has_seen(self, paper_id: str) -> bool:
        return paper_id in self._records

    def mark_seen(self, paper_ids: Iterable[str]) -> None:
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for pid in paper_ids:
            if pid:
                self._records[pid] = now_iso

    def prune(self) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.retention_days)
        removed = 0
        kept: Dict[str, str] = {}
        for pid, ts in self._records.items():
            try:
                dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                if dt >= cutoff:
                    kept[pid] = ts
                else:
                    removed += 1
            except ValueError:
                kept[pid] = ts
        self._records = kept
        return removed

    def save(self) -> None:
        self.prune()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self._records, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def __len__(self) -> int:
        return len(self._records)
