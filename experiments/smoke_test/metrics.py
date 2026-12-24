"""Auditable retrieval metrics for the zero-GPU smoke test."""

from __future__ import annotations

import re
from datetime import datetime
from statistics import mean
from typing import Any


def _normalise(value: str) -> str:
    return " ".join(re.sub(r"\s+", " ", value.casefold()).split())


def _as_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def percentile(values: list[float], fraction: float) -> float | None:
    """Linear-interpolated percentile; returns None for an empty sample."""
    if not values:
        return None
    if not 0.0 <= fraction <= 1.0:
        raise ValueError("fraction must be between 0 and 1")
    ordered = sorted(float(value) for value in values)
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def evidence_matches(gold: dict[str, Any], result: dict[str, Any]) -> bool:
    evidence_type = gold.get("evidence_type")
    if evidence_type != result.get("evidence_type"):
        return False
    if gold.get("document_id") != result.get("document_id"):
        return False
    if evidence_type == "chunk":
        if gold.get("version_label") != result.get("version_label"):
            return False
        quote = _normalise(gold.get("quote", ""))
        return bool(quote) and quote in _normalise(result.get("text", ""))
    if evidence_type == "delta":
        if gold.get("from_version_label") != result.get("from_version_label"):
            return False
        if gold.get("to_version_label") != result.get("to_version_label"):
            return False
        if gold.get("change_type") and gold["change_type"] != result.get("change_type"):
            return False
        text = _normalise(result.get("text", ""))
        old_quote = _normalise(gold.get("old_quote", ""))
        new_quote = _normalise(gold.get("new_quote", ""))
        change_type = gold.get("change_type")
        if change_type == "ADDED":
            return bool(new_quote and new_quote in text)
        if change_type == "REMOVED":
            return bool(old_quote and old_quote in text)
        if change_type == "MODIFIED":
            return bool(old_quote and new_quote and old_quote in text and new_quote in text)
        return False
    return False


def query_metrics(
    question: dict[str, Any],
    retrieved: list[dict[str, Any]],
    *,
    version_intervals: dict[tuple[str, str], tuple[str, str | None]],
    top_k: int = 5,
) -> dict[str, Any]:
    top = retrieved[:top_k]
    gold = question["gold_evidence"]
    matched = [item for item in gold if any(evidence_matches(item, result) for result in top)]
    recall = len(matched) / len(gold) if gold else 0.0
    hit = 1.0 if matched else 0.0
    target_doc = question["document_id"]
    target_label = question.get("target_version_label")
    top1 = top[0] if top else None

    strict_version: float | None = None
    interval_correct: float | None = None
    if question.get("category") in {"current", "historical"}:
        strict_version = float(
            bool(top1)
            and top1.get("document_id") == target_doc
            and top1.get("version_label") == target_label
        )
        interval_correct = 0.0
        if top1 and top1.get("document_id") == target_doc and top1.get("version_label"):
            interval = version_intervals.get((target_doc, top1["version_label"]))
            if interval:
                valid_from, valid_to = interval
                target_time = _as_datetime(question["target_valid_time"])
                start = _as_datetime(valid_from)
                end = _as_datetime(valid_to) if valid_to else None
                interval_correct = float(start <= target_time and (end is None or target_time < end))

    # Stale-version rate is measured within the target document lineage.
    # Other logical documents have independent publication/validity timelines.
    target_doc_results = [
        item for item in top
        if item.get("document_id") == target_doc and item.get("evidence_type") == "chunk"
    ]
    stale_rate: float | None = None
    if target_doc_results:
        stale_count = 0
        for item in target_doc_results:
            interval = version_intervals.get((item.get("document_id"), item.get("version_label")))
            if not interval:
                stale_count += 1
                continue
            valid_from, valid_to = interval
            target_time = _as_datetime(question["target_valid_time"])
            start = _as_datetime(valid_from)
            end = _as_datetime(valid_to) if valid_to else None
            if not (start <= target_time and (end is None or target_time < end)):
                stale_count += 1
        stale_rate = stale_count / len(target_doc_results)

    implicit_hit: float | None = None
    if question.get("category") == "implicit_change":
        delta_gold = [item for item in gold if item.get("evidence_type") == "delta"]
        implicit_hit = float(
            any(evidence_matches(item, result) for item in delta_gold for result in top)
        ) if delta_gold else 0.0

    return {
        "recall_at_5": recall,
        "hit_at_5": hit,
        "strict_version_accuracy": strict_version,
        "interval_correct_temporal_accuracy": interval_correct,
        "implicit_change_evidence_hit": implicit_hit,
        "stale_version_rate": stale_rate,
        "gold_evidence_count": len(gold),
        "matched_gold_evidence_count": len(matched),
    }


def aggregate_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    fields = (
        "recall_at_5",
        "hit_at_5",
        "strict_version_accuracy",
        "interval_correct_temporal_accuracy",
        "implicit_change_evidence_hit",
        "stale_version_rate",
        "latency_ms",
    )
    summary: dict[str, Any] = {"query_count": len(records)}
    for field in fields:
        values = [float(record[field]) for record in records if record.get(field) is not None]
        summary[field] = mean(values) if values else None
        summary[f"{field}_n"] = len(values)
    latencies = [float(record["latency_ms"]) for record in records if record.get("latency_ms") is not None]
    summary["latency_p50_ms"] = percentile(latencies, 0.50)
    summary["latency_p95_ms"] = percentile(latencies, 0.95)
    return summary
