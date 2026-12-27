#!/usr/bin/env python3
"""Recompute stored retrieval traces with the project's auditable metrics.

Each input JSONL must contain one run record per query with `query_id` and a
`retrieved` list. Gold evidence comes only from the separate questions JSONL;
generation should already be complete before this scoring command is run.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from experiments.smoke_test.baselines import version_intervals
from experiments.smoke_test.dataset import load_bundle
from experiments.smoke_test.metrics import query_metrics


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        if not isinstance(value, dict):
            raise ValueError(f"{path}:{line_no}: each JSONL line must be an object")
        rows.append(value)
    return rows


def recompute(trace: Path, questions: dict[str, dict[str, Any]], intervals: dict, top_k: int) -> list[dict[str, Any]]:
    result = []
    seen = set()
    for record in read_jsonl(trace):
        qid = record.get("query_id")
        if qid not in questions:
            raise ValueError(f"Trace query id {qid!r} is absent from questions")
        if qid in seen:
            raise ValueError(f"Duplicate trace query id: {qid}")
        seen.add(qid)
        metrics = query_metrics(
            questions[qid], record.get("retrieved", []),
            version_intervals=intervals, top_k=top_k,
        )
        result.append({"query_id": qid, **metrics})
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--trace", type=Path, action="append", required=True,
                        help="repeat for each retrieval JSONL")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    bundle = load_bundle(args.manifest, args.questions)
    questions = {q["query_id"]: q for q in bundle.questions}
    intervals = version_intervals(bundle)
    all_rows = []
    for path in args.trace:
        system = path.parent.name
        rows = recompute(path, questions, intervals, args.top_k)
        all_rows.extend({"system": system, **row} for row in rows)
        if len(rows) != len(questions):
            raise ValueError(f"{system}: trace has {len(rows)} rows, expected {len(questions)}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"Recomputed {len(all_rows)} query-system rows into {args.output}")


if __name__ == "__main__":
    main()
