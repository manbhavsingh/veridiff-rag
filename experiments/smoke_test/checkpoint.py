"""Append-only JSONL checkpoint helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def read_completed(path: Path, config_fingerprint: str) -> dict[str, dict[str, Any]]:
    completed: dict[str, dict[str, Any]] = {}
    if not path.exists():
        return completed
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get("config_fingerprint") != config_fingerprint:
                raise ValueError(
                    f"checkpoint fingerprint mismatch at {path}:{line_number}; "
                    "use a new run ID instead of mixing configurations"
                )
            if record.get("status") == "completed":
                completed[record["query_id"]] = record
    return completed


def append_checkpoint(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        stream.flush()
