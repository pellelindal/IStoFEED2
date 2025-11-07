from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


ISO_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"


def _to_iso(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt_utc = dt.astimezone(timezone.utc)
    return dt_utc.strftime(ISO_FORMAT)


def _from_iso(value: str) -> datetime:
    return datetime.strptime(value, ISO_FORMAT)


@dataclass
class RuntimeState:
    last_run: Optional[datetime]


class StateStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> RuntimeState:
        if not self.path.exists():
            return RuntimeState(last_run=None)

        try:
            with self.path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except json.JSONDecodeError:
            return RuntimeState(last_run=None)

        last_run_iso = data.get("lastRun")
        if not last_run_iso:
            return RuntimeState(last_run=None)

        try:
            parsed = _from_iso(last_run_iso)
            return RuntimeState(last_run=parsed.replace(tzinfo=timezone.utc))
        except ValueError:
            return RuntimeState(last_run=None)

    def save(self, run_timestamp: datetime) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as handle:
            json.dump(
                {
                    "lastRun": _to_iso(run_timestamp),
                },
                handle,
            )
