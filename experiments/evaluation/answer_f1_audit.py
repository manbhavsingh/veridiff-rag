#!/usr/bin/env python3
"""Independently recompute paired answer F1 and repository-cluster intervals.

Input is a CSV with one row per question and the columns written by the V8.2
paired comparison or by the V9 answer evaluator. Expected answers belong only
in this post-generation scoring input. The inference pipeline must not import
or read this CSV.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


TOKEN_RE = re.compile(r"[a-z0-9_]+")


def token_f1(prediction: str, reference: str) -> float:
    """V8.2-compatible lowercase multiset token F1."""
    pred = TOKEN_RE.findall(str(prediction or "").lower())
    ref = TOKEN_RE.findall(str(reference or "").lower())
    if not pred or not ref:
        return 0.0
    overlap = sum((Counter(pred) & Counter(ref)).values())
    if not overlap:
        return 0.0
    precision = overlap / len(pred)
    recall = overlap / len(ref)
    return 2 * precision * recall / (precision + recall)


def _field(row: dict[str, str], *names: str, default: str | None = None) -> str:
    for name in names:
        if name in row:
            return row[name]
    if default is not None:
        return default
    raise ValueError(f"Missing required column; expected one of {names!r}")


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _summarize(rows: list[dict[str, Any]], group_key: str) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[str(row[group_key])].append(row)
    result = []
    for key in sorted(groups):
        items = groups[key]
        result.append({
            group_key: key,
            "question_count": len(items),
            "qwen_mean_f1": _mean([x["qwen_f1"] for x in items]),
            "improved_mean_f1": _mean([x["improved_f1"] for x in items]),
            "structured_change_mean_f1": _mean([x["change_f1"] for x in items]),
            "before_mean_f1": _mean([x["before_f1"] for x in items if x["before_f1"] is not None]),
            "after_mean_f1": _mean([x["after_f1"] for x in items if x["after_f1"] is not None]),
            "paired_mean_delta": _mean([x["paired_delta"] for x in items]),
        })
    return result


def _cluster_bootstrap(rows: list[dict[str, Any]], *, n_boot: int, seed: int) -> dict[str, Any]:
    grouped: dict[str, list[float]] = defaultdict(list)
    for row in rows:
        grouped[str(row["source_repository"])].append(float(row["paired_delta"]))
    repositories = sorted(grouped)
    if not repositories:
        return {"repository_count": 0, "draws": n_boot, "seed": seed, "mean_delta": None, "ci95": [None, None]}
    repo_effects = [sum(grouped[r]) / len(grouped[r]) for r in repositories]

    # A tiny, deterministic local PRNG avoids a mandatory numpy dependency.
    import random

    rng = random.Random(seed)
    draws = []
    for _ in range(n_boot):
        sampled = [repo_effects[rng.randrange(len(repo_effects))] for _ in repositories]
        draws.append(sum(sampled) / len(sampled))
    draws.sort()
    low = draws[max(0, int(0.025 * n_boot) - 1)]
    high = draws[min(n_boot - 1, int(0.975 * n_boot))]
    return {
        "repository_count": len(repositories),
        "draws": n_boot,
        "seed": seed,
        "mean_delta": sum(repo_effects) / len(repo_effects),
        "ci95": [low, high],
        "repository_effects": dict(zip(repositories, repo_effects)),
    }


def score_csv(path: Path, *, n_boot: int = 10_000, seed: int = 42) -> dict[str, Any]:
    with path.open(encoding="utf-8", newline="") as stream:
        source_rows = list(csv.DictReader(stream))
    if not source_rows:
        raise ValueError("Input CSV has no question rows")

    scored: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in source_rows:
        qid = _field(row, "query_id", "question_id")
        if qid in seen:
            raise ValueError(f"Duplicate question id: {qid}")
        seen.add(qid)
        reference = _field(row, "expected_answer", "reference_answer")
        qwen = _field(row, "qwen_answer", "baseline_answer")
        improved = _field(row, "improved_answer", "structured_change")
        change = _field(row, "structured_change", default=improved)
        before = _field(row, "structured_before", "before_answer")
        after = _field(row, "structured_after", "after_answer")
        before_ref = _field(row, "before_reference", "before_gold")
        after_ref = _field(row, "after_reference", "after_gold")
        category = _field(row, "category")
        repository = _field(row, "source_repository", "repository")
        base_f1 = token_f1(qwen, reference)
        improved_f1 = token_f1(improved, reference)
        scored.append({
            "query_id": qid,
            "category": category,
            "split": _field(row, "split", "evaluation_split", default="unknown"),
            "source_repository": repository,
            "qwen_f1": base_f1,
            "improved_f1": improved_f1,
            "change_f1": token_f1(change, reference),
            "before_f1": token_f1(before, before_ref) if before_ref.strip() else None,
            "after_f1": token_f1(after, after_ref) if after_ref.strip() else None,
            "paired_delta": improved_f1 - base_f1,
        })

    repos = sorted({row["source_repository"] for row in scored})
    overall = {
        "question_count": len(scored),
        "repository_count": len(repos),
        "qwen_mean_f1": _mean([r["qwen_f1"] for r in scored]),
        "improved_mean_f1": _mean([r["improved_f1"] for r in scored]),
        "structured_change_mean_f1": _mean([r["change_f1"] for r in scored]),
        "before_mean_f1": _mean([r["before_f1"] for r in scored if r["before_f1"] is not None]),
        "after_mean_f1": _mean([r["after_f1"] for r in scored if r["after_f1"] is not None]),
        "paired_mean_delta": _mean([r["paired_delta"] for r in scored]),
        "repository_macro_qwen_f1": _mean([x["qwen_mean_f1"] for x in _summarize(scored, "source_repository")]),
        "repository_macro_improved_f1": _mean([x["improved_mean_f1"] for x in _summarize(scored, "source_repository")]),
    }
    return {
        "overall": overall,
        "categories": _summarize(scored, "category"),
        "splits": _summarize(scored, "split"),
        "repositories": _summarize(scored, "source_repository"),
        "bootstrap": _cluster_bootstrap(scored, n_boot=n_boot, seed=seed),
        "per_question": scored,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input_csv", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--draws", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    result = score_csv(args.input_csv, n_boot=args.draws, seed=args.seed)
    for name, rows in (("per_question_f1.csv", result["per_question"]),
                       ("category_f1_summary.csv", result["categories"]),
                       ("split_f1_summary.csv", result["splits"]),
                       ("repository_f1_summary.csv", result["repositories"])):
        if rows:
            with (args.output_dir / name).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
    (args.output_dir / "f1_bootstrap_intervals.json").write_text(
        json.dumps({"overall": result["overall"], "bootstrap": result["bootstrap"]}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"overall": result["overall"], "bootstrap": result["bootstrap"]}, indent=2))


if __name__ == "__main__":
    main()
