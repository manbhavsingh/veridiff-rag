"""Resumable command-line experiment runner."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from experiments.smoke_test.baselines import (
    B1Adapter,
    B2Adapter,
    build_b1_index,
    build_b2_index,
    version_intervals,
)
from experiments.smoke_test.checkpoint import append_checkpoint, read_completed
from experiments.smoke_test.dataset import (
    DatasetBundle,
    load_bundle,
    manifest_fingerprint,
    validate_bundle,
)
from experiments.smoke_test.metrics import aggregate_metrics, query_metrics

BASELINES = ("b1", "b2", "b3")
DEFAULT_MANIFEST = "data/smoke_test/corpus/manifest.json"
DEFAULT_QUESTIONS = "data/smoke_test/questions.draft.jsonl"
DEFAULT_RESULTS = "results/smoke_test"


def _json_write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _repository_commit(repo_root: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            check=True,
            capture_output=True,
            text=True,
            timeout=3,
        )
        return result.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _environment(repo_root: Path) -> dict[str, Any]:
    return {
        "python": sys.version,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "sqlite_version": sqlite3.sqlite_version,
        "repository_commit": _repository_commit(repo_root),
        "run_timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _load_and_validate(
    args: argparse.Namespace, *, require_verified: bool = False
) -> DatasetBundle:
    bundle = load_bundle(args.manifest, args.questions, repo_root=args.repo_root)
    errors = validate_bundle(bundle, require_verified=require_verified)
    if errors:
        raise ValueError("Dataset validation failed:\n- " + "\n- ".join(errors))
    return bundle


def _make_run(
    bundle: DatasetBundle,
    results_root: Path,
    run_id: str | None,
    top_k: int,
) -> tuple[Path, str]:
    dataset_hash = manifest_fingerprint(bundle)
    code_commit = _repository_commit(bundle.repo_root)
    commit_suffix = code_commit[:7] if code_commit else "nogit"
    chosen_id = run_id or f"smoke-{dataset_hash[:10]}-{commit_suffix}"
    run_dir = results_root / chosen_id
    run_config = {
        "schema_version": 1,
        "run_id": chosen_id,
        "dataset_id": bundle.manifest["dataset_id"],
        "dataset_fingerprint": dataset_hash,
        "repository_commit": code_commit,
        "manifest_path": str(bundle.manifest_path),
        "questions_path": str(bundle.questions_path),
        "top_k": top_k,
        "query_tokenizer": "ASCII word tokens [A-Za-z0-9_]+; OR semantics",
        "baselines": list(BASELINES),
        "baseline_details": {
            "b1": {"store": "legacy SQLiteStore/FTS5Retriever", "chunk_size": 1000, "chunk_overlap": 150},
            "b2": {"store": "VeriDiffStore/FTS5", "temporal_scope": "valid_time+recorded_time"},
            "b3": {"store": "B2 plus time-filtered deltas", "fusion": "RRF", "rrf_k": 60},
        },
        "rrf": {"method": "reciprocal_rank_fusion", "k": 60},
    }
    config_fingerprint = hashlib.sha256(
        json.dumps(run_config, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    config_path = run_dir / "run_config.json"
    if config_path.exists():
        existing = json.loads(config_path.read_text(encoding="utf-8"))
        if existing.get("config_fingerprint") != config_fingerprint:
            raise ValueError(
                f"run ID {chosen_id} already exists with a different configuration; "
                "use a new run ID instead of overwriting results"
            )
    else:
        _json_write(config_path, {**run_config, "config_fingerprint": config_fingerprint})
        _json_write(run_dir / "environment.json", _environment(bundle.repo_root))
    return run_dir, config_fingerprint


def _ensure_indexes(bundle: DatasetBundle, run_dir: Path, baseline: str) -> dict[str, Any]:
    stats_path = run_dir / "index_stats.json"
    stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else {}
    target = "b1" if baseline == "b1" else "b2"
    db_path = run_dir / f"{target}.sqlite"
    if db_path.exists() and target not in stats:
        raise ValueError(
            f"{db_path} exists without completed index statistics; "
            "the prior indexing attempt may have been interrupted. Use a new run ID."
        )
    if target in stats and not db_path.exists():
        raise ValueError(
            f"index statistics exist for {target}, but {db_path} is missing; "
            "use a new run ID to rebuild cleanly"
        )
    if target not in stats:
        stats[target] = (
            build_b1_index(bundle, db_path)
            if target == "b1"
            else build_b2_index(bundle, db_path)
        )
    if stats:
        _json_write(stats_path, stats)
    return stats


def run_baseline(
    bundle: DatasetBundle,
    *,
    baseline: str,
    run_dir: Path,
    config_fingerprint: str,
    top_k: int = 5,
) -> dict[str, Any]:
    if baseline not in BASELINES:
        raise ValueError(f"baseline must be one of {BASELINES}")
    _ensure_indexes(bundle, run_dir, baseline)
    checkpoint_path = run_dir / baseline / "per_query.jsonl"
    completed = read_completed(checkpoint_path, config_fingerprint)
    intervals = version_intervals(bundle)
    # Open databases and build logical-ID maps once, outside query-latency timing.
    adapter: Any
    if baseline == "b1":
        adapter = B1Adapter(bundle, run_dir / "b1.sqlite")
    else:
        adapter = B2Adapter(bundle, run_dir / "b2.sqlite")

    for question in bundle.questions:
        if question["query_id"] in completed:
            continue
        try:
            started = time.perf_counter()
            if baseline == "b1":
                retrieved = adapter.search(question, top_k=top_k)
            elif baseline == "b2":
                retrieved = adapter.search_chunks(question, top_k=top_k)
            else:
                retrieved = adapter.search_b3(question, top_k=top_k)
            latency_ms = (time.perf_counter() - started) * 1000.0
            metrics = query_metrics(
                question, retrieved, version_intervals=intervals, top_k=top_k
            )
            record = {
                "status": "completed",
                "query_id": question["query_id"],
                "baseline": baseline,
                "config_fingerprint": config_fingerprint,
                "category": question["category"],
                "question": question["question"],
                "expected_answer": question["expected_answer"],
                "target_valid_time": question["target_valid_time"],
                "target_version_label": question.get("target_version_label"),
                "gold_evidence": question["gold_evidence"],
                "retrieved": retrieved,
                "latency_ms": latency_ms,
                **metrics,
            }
            append_checkpoint(checkpoint_path, record)
            completed[question["query_id"]] = record
        except Exception as exc:
            append_checkpoint(run_dir / "errors.jsonl", {
                "status": "error",
                "query_id": question["query_id"],
                "baseline": baseline,
                "config_fingerprint": config_fingerprint,
                "error_type": type(exc).__name__,
                "error": str(exc),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            raise

    order = {question["query_id"]: index for index, question in enumerate(bundle.questions)}
    all_records = sorted(completed.values(), key=lambda item: order.get(item["query_id"], 10**9))
    complete = len(all_records) == len(bundle.questions)
    summary = {
        "baseline": baseline,
        "complete": complete,
        "expected_query_count": len(bundle.questions),
        **aggregate_metrics(all_records),
    }
    _json_write(run_dir / baseline / "summary.json", summary)
    return summary


def ingest_all(bundle: DatasetBundle, run_dir: Path) -> dict[str, Any]:
    """Build clean baseline indexes; refuse to overwrite existing databases."""
    paths = (run_dir / "b1.sqlite", run_dir / "b2.sqlite")
    existing = [str(path) for path in paths if path.exists()]
    if existing:
        raise ValueError(
            "index files already exist; use a new run ID to avoid overwriting: "
            + ", ".join(existing)
        )
    stats = {
        "b1": build_b1_index(bundle, paths[0]),
        "b2": build_b2_index(bundle, paths[1]),
    }
    _json_write(run_dir / "index_stats.json", stats)
    return stats


def compare_report(run_dir: Path) -> dict[str, Any]:
    summaries: dict[str, Any] = {}
    for baseline in BASELINES:
        path = run_dir / baseline / "summary.json"
        if path.exists():
            summaries[baseline] = json.loads(path.read_text(encoding="utf-8"))
    report = {
        "run_id": run_dir.name,
        "complete_baselines": [
            baseline for baseline, summary in summaries.items() if summary.get("complete")
        ],
        "baselines": summaries,
        "interpretation_note": (
            "Retrieval-only experiment: no generator or answer-accuracy claim. "
            "Compare baselines using identical question IDs and top-k."
        ),
    }
    _json_write(run_dir / "comparison_report.json", report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VeriDiff-RAG zero-GPU smoke test")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST)
    parser.add_argument("--questions", default=DEFAULT_QUESTIONS)
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--results-root", default=DEFAULT_RESULTS)
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate_parser = subparsers.add_parser("validate", help="validate corpus and question files")
    validate_parser.add_argument("--require-verified", action="store_true")

    ingest_parser = subparsers.add_parser("ingest", help="build fresh B1 and B2 indexes")
    ingest_parser.add_argument("--run-id", default=None)

    run_parser = subparsers.add_parser("run", help="run one retrieval baseline (resumable)")
    run_parser.add_argument("--baseline", choices=BASELINES, required=True)
    run_parser.add_argument("--run-id", default=None)
    run_parser.add_argument("--top-k", type=int, default=5)
    run_parser.add_argument(
        "--allow-draft",
        action="store_true",
        help="exploratory only; results must not be reported as official benchmark results",
    )

    report_parser = subparsers.add_parser("report", help="summarise completed baseline runs")
    report_parser.add_argument("--run-id", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    results_root = Path(args.results_root).expanduser()
    try:
        if args.command == "validate":
            bundle = load_bundle(args.manifest, args.questions, repo_root=args.repo_root)
            errors = validate_bundle(bundle, require_verified=args.require_verified)
            if errors:
                print(json.dumps({"valid": False, "errors": errors}, indent=2))
                return 1
            print(json.dumps({
                "valid": True,
                "dataset_id": bundle.manifest["dataset_id"],
                "documents": len(bundle.manifest["documents"]),
                "questions": len(bundle.questions),
                "question_status_counts": {
                    status: sum(item.get("status") == status for item in bundle.questions)
                    for status in sorted({item.get("status") for item in bundle.questions})
                },
                "fingerprint": manifest_fingerprint(bundle),
            }, indent=2))
            return 0
        if args.command == "report":
            report = compare_report(results_root / args.run_id)
            print(json.dumps(report, indent=2))
            return 0

        if args.command == "run" and not args.allow_draft:
            bundle = _load_and_validate(args, require_verified=True)
        else:
            bundle = _load_and_validate(args, require_verified=False)

        run_id = getattr(args, "run_id", None)
        top_k = getattr(args, "top_k", 5)
        if top_k <= 0:
            raise ValueError("--top-k must be greater than zero")
        run_dir, fingerprint = _make_run(bundle, results_root, run_id, top_k)

        if args.command == "ingest":
            result = ingest_all(bundle, run_dir)
            print(json.dumps({"run_id": run_dir.name, "index_stats": result}, indent=2))
            return 0
        if args.command == "run":
            summary = run_baseline(
                bundle,
                baseline=args.baseline,
                run_dir=run_dir,
                config_fingerprint=fingerprint,
                top_k=top_k,
            )
            print(json.dumps({"run_id": run_dir.name, "summary": summary}, indent=2))
            return 0
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
