from __future__ import annotations

import json

import pytest

from pathlib import Path

from experiments.smoke_test.baselines import (
    build_b1_index,
    build_b2_index,
    retrieve_b1,
    retrieve_b2,
    retrieve_b3,
    version_intervals,
)
from experiments.smoke_test.checkpoint import append_checkpoint, read_completed
from experiments.smoke_test.dataset import load_bundle, sha256_file, validate_bundle
from experiments.smoke_test.metrics import evidence_matches, percentile, query_metrics
from experiments.smoke_test.runner import run_baseline


def make_bundle(tmp_path: Path):
    snapshots = {
        "docs/engine-v1.md": "# Engine\n\nThe Engine stores cache entries in local memory cache.\n",
        "docs/engine-v2.md": "# Engine\n\nThe Engine stores cache entries in SQLite storage.\n",
        "docs/engine-v3.md": "# Engine\n\nThe Engine stores cache entries in durable SQLite storage.\n",
    }
    versions = []
    for label, valid_from, relative_path in [
        ("v1", "2025-01-01T00:00:00Z", "docs/engine-v1.md"),
        ("v2", "2025-02-01T00:00:00Z", "docs/engine-v2.md"),
        ("v3", "2025-03-01T00:00:00Z", "docs/engine-v3.md"),
    ]:
        path = tmp_path / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(snapshots[relative_path], encoding="utf-8")
        versions.append({
            "version_label": label,
            "valid_from": valid_from,
            "source_url": f"https://example.test/engine/{label}.md",
            "retrieved_at": "2026-12-15T10:00:00Z",
            "snapshot_path": relative_path,
            "sha256": sha256_file(path),
            "license": "CC-BY-4.0",
            "license_url": "https://example.test/license",
            "attribution": "Example documentation for test use",
            "source_revision": label,
            "valid_from_basis": "release_published_at",
            "valid_from_evidence": f"https://example.test/releases/{label}",
        })
    manifest = {
        "schema_version": 1,
        "dataset_id": "tiny-test",
        "status": "draft",
        "documents": [{
            "doc_id": "engine-guide",
            "canonical_uri": "https://example.test/docs/engine",
            "source_id": "example-project",
            "project": "example-project",
            "title": "Engine guide",
            "license": "CC-BY-4.0",
            "attribution": "Example documentation for test use",
            "versions": versions,
        }],
    }
    questions = [
        {
            "query_id": "q-current",
            "category": "current",
            "question": "Where does the Engine store cache entries in durable SQLite storage?",
            "expected_answer": "In durable SQLite storage.",
            "document_id": "engine-guide",
            "target_valid_time": "2025-03-15T00:00:00Z",
            "target_version_label": "v3",
            "status": "manually_verified",
            "gold_evidence": [{
                "evidence_type": "chunk", "document_id": "engine-guide",
                "version_label": "v3", "section_path": "Engine",
                "quote": "durable SQLite storage",
            }],
        },
        {
            "query_id": "q-historical",
            "category": "historical",
            "question": "Where were cache entries stored in version one?",
            "expected_answer": "In local memory cache.",
            "document_id": "engine-guide",
            "target_valid_time": "2025-01-15T00:00:00Z",
            "target_version_label": "v1",
            "status": "manually_verified",
            "gold_evidence": [{
                "evidence_type": "chunk", "document_id": "engine-guide",
                "version_label": "v1", "section_path": "Engine",
                "quote": "local memory cache",
            }],
        },
        {
            "query_id": "q-change",
            "category": "implicit_change",
            "question": "How did the cache storage change from local memory to SQLite?",
            "expected_answer": "It changed from local memory cache to SQLite storage.",
            "document_id": "engine-guide",
            "target_valid_time": "2025-02-15T00:00:00Z",
            "target_version_label": "v2",
            "status": "manually_verified",
            "gold_evidence": [{
                "evidence_type": "delta", "document_id": "engine-guide",
                "from_version_label": "v1", "to_version_label": "v2",
                "change_type": "MODIFIED",
                "old_quote": "local memory cache",
                "new_quote": "SQLite storage",
            }],
        },
    ]
    manifest_path = tmp_path / "manifest.json"
    questions_path = tmp_path / "questions.jsonl"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    questions_path.write_text(
        "\n".join(json.dumps(item) for item in questions) + "\n",
        encoding="utf-8",
    )
    return load_bundle(manifest_path, questions_path, repo_root=tmp_path)


def test_manifest_and_gold_evidence_validate_with_exact_quotes(tmp_path: Path):
    bundle = make_bundle(tmp_path)
    assert validate_bundle(
        bundle, expected_documents=1, expected_questions=3, require_verified=True
    ) == []


def test_manifest_rejects_revisions_listed_out_of_valid_time_order(tmp_path: Path):
    bundle = make_bundle(tmp_path)
    manifest = bundle.manifest
    manifest["documents"][0]["versions"].reverse()
    bundle.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    reordered = load_bundle(bundle.manifest_path, bundle.questions_path, repo_root=tmp_path)
    errors = validate_bundle(
        reordered, expected_documents=1, expected_questions=3
    )
    assert any("strictly increasing valid_from order" in error for error in errors)


def test_stale_rate_ignores_unrelated_document_timelines():
    question = {
        "category": "current",
        "document_id": "doc-a",
        "target_version_label": "v2",
        "target_valid_time": "2025-03-01T00:00:00Z",
        "gold_evidence": [{
            "evidence_type": "chunk", "document_id": "doc-a",
            "version_label": "v2", "quote": "current fact",
        }],
    }
    retrieved = [
        {
            "evidence_type": "chunk", "document_id": "doc-b",
            "version_label": "old", "text": "unrelated document result",
        },
        {
            "evidence_type": "chunk", "document_id": "doc-a",
            "version_label": "v1", "text": "superseded target document result",
        },
        {
            "evidence_type": "chunk", "document_id": "doc-a",
            "version_label": "v2", "text": "current fact",
        },
    ]
    intervals = {
        ("doc-a", "v1"): ("2025-01-01T00:00:00+00:00", "2025-02-01T00:00:00+00:00"),
        ("doc-a", "v2"): ("2025-02-01T00:00:00+00:00", None),
        ("doc-b", "old"): ("2024-01-01T00:00:00+00:00", "2024-06-01T00:00:00+00:00"),
    }
    result = query_metrics(question, retrieved, version_intervals=intervals)
    assert result["stale_version_rate"] == 0.5


def test_manifest_rejects_hash_mismatch_and_unreviewed_questions(tmp_path: Path):
    bundle = make_bundle(tmp_path)
    snapshot = bundle.repo_root / bundle.manifest["documents"][0]["versions"][0]["snapshot_path"]
    snapshot.write_text(snapshot.read_text() + "\nchanged", encoding="utf-8")
    errors = validate_bundle(
        bundle,
        expected_documents=1,
        expected_questions=3,
        require_verified=True,
    )
    assert any("SHA-256 mismatch" in error for error in errors)

    draft = make_bundle(tmp_path / "draft")
    question_path = draft.questions_path
    rows = [json.loads(line) for line in question_path.read_text().splitlines()]
    rows[0]["status"] = "draft"
    question_path.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
    bundle2 = load_bundle(draft.manifest_path, question_path, repo_root=draft.repo_root)
    assert any("not manually_verified" in error for error in validate_bundle(
        bundle2, expected_documents=1, expected_questions=3, require_verified=True
    ))


def test_b1_indexes_all_revisions_as_distinct_snapshots(tmp_path: Path):
    bundle = make_bundle(tmp_path)
    stats = build_b1_index(bundle, tmp_path / "b1.sqlite", chunk_size=500, chunk_overlap=50)
    assert stats["documents"] == 3
    assert stats["versions"] == 3
    assert stats["chunks"] >= 3

    hits = retrieve_b1(bundle, tmp_path / "b1.sqlite", bundle.questions[0], top_k=5)
    assert hits
    assert {hit["version_label"] for hit in hits} >= {"v1", "v2", "v3"}


def test_b2_scopes_historical_retrieval_to_valid_revision(tmp_path: Path):
    bundle = make_bundle(tmp_path)
    build_b2_index(bundle, tmp_path / "b2.sqlite")
    hits = retrieve_b2(bundle, tmp_path / "b2.sqlite", bundle.questions[1], top_k=5)
    assert hits
    assert all(hit["version_label"] == "v1" for hit in hits)
    assert any("local memory cache" in hit["text"] for hit in hits)


def test_b3_retrieves_delta_and_excludes_future_transition(tmp_path: Path):
    bundle = make_bundle(tmp_path)
    build_b2_index(bundle, tmp_path / "b2.sqlite")
    hits = retrieve_b3(bundle, tmp_path / "b2.sqlite", bundle.questions[2], top_k=5)
    deltas = [hit for hit in hits if hit["evidence_type"] == "delta"]
    assert deltas
    assert any(
        hit["from_version_label"] == "v1" and hit["to_version_label"] == "v2"
        for hit in deltas
    )
    assert not any(
        hit["from_version_label"] == "v2" and hit["to_version_label"] == "v3"
        for hit in deltas
    )


def test_metrics_recall_version_accuracy_and_latency_percentiles(tmp_path: Path):
    bundle = make_bundle(tmp_path)
    intervals = version_intervals(bundle)
    question = bundle.questions[1]
    retrieved = [{
        "result_id": "c1",
        "evidence_type": "chunk",
        "document_id": "engine-guide",
        "version_label": "v1",
        "text": "The Engine stores cache entries in local memory cache.",
    }]
    result = query_metrics(question, retrieved, version_intervals=intervals, top_k=5)
    assert result["recall_at_5"] == 1.0
    assert result["hit_at_5"] == 1.0
    assert result["strict_version_accuracy"] == 1.0
    assert result["interval_correct_temporal_accuracy"] == 1.0
    assert percentile([1, 2, 3, 4, 5], 0.5) == 3.0
    assert percentile([1, 2, 3, 4, 5], 0.95) == 4.8


def test_delta_evidence_match_uses_both_sides_of_transition():
    gold = {
        "evidence_type": "delta", "document_id": "d",
        "from_version_label": "v1", "to_version_label": "v2",
        "change_type": "MODIFIED",
        "old_quote": "local memory cache", "new_quote": "SQLite storage",
    }
    result = {
        "evidence_type": "delta", "document_id": "d",
        "from_version_label": "v1", "to_version_label": "v2",
        "change_type": "MODIFIED",
        "text": "[Guide | MODIFIED] | Old: local memory cache | New: SQLite storage",
    }
    assert evidence_matches(gold, result)


def test_added_and_removed_delta_gold_evidence_match():
    from experiments.smoke_test.metrics import evidence_matches

    added_gold = {
        "evidence_type": "delta", "document_id": "d",
        "from_version_label": "v1", "to_version_label": "v2",
        "change_type": "ADDED", "new_quote": "Added API endpoint",
    }
    added_result = {
        "evidence_type": "delta", "document_id": "d",
        "from_version_label": "v1", "to_version_label": "v2",
        "change_type": "ADDED", "text": "[API | ADDED] | New: Added API endpoint",
    }
    removed_gold = {
        "evidence_type": "delta", "document_id": "d",
        "from_version_label": "v1", "to_version_label": "v2",
        "change_type": "REMOVED", "old_quote": "Deprecated API endpoint",
    }
    removed_result = {
        "evidence_type": "delta", "document_id": "d",
        "from_version_label": "v1", "to_version_label": "v2",
        "change_type": "REMOVED", "text": "[API | REMOVED] | Old: Deprecated API endpoint",
    }
    assert evidence_matches(added_gold, added_result)
    assert evidence_matches(removed_gold, removed_result)


def test_temporal_delta_search_respects_recorded_as_of(tmp_path: Path):
    from app.veridiff.engine import VeriDiffEngine

    engine = VeriDiffEngine(tmp_path / "temporal.db")
    uri = "https://example.test/docs/retention"
    first = engine.ingest(
        uri,
        "# Retention\n\nThe retention period is 30 days.\n",
        valid_from="2025-01-01T00:00:00Z",
        version_label="v1",
    )
    first_recorded = engine.store.list_versions(uri)[0]["recorded_at"]
    second = engine.ingest(
        uri,
        "# Retention\n\nThe retention period is 90 days.\n",
        valid_from="2025-02-01T00:00:00Z",
        version_label="v2",
    )
    second_recorded = engine.store.list_versions(uri)[1]["recorded_at"]

    historically_known = engine.search_changes(
        "retention 90 days",
        as_of="2025-03-01T00:00:00Z",
        recorded_as_of=first_recorded,
    )
    currently_known = engine.search_changes(
        "retention 90 days",
        as_of="2025-03-01T00:00:00Z",
        recorded_as_of=second_recorded,
    )
    before_effective_time = engine.search_changes(
        "retention 90 days",
        as_of="2025-01-15T00:00:00Z",
        recorded_as_of=second_recorded,
    )

    assert first["changed"] is True and second["changed"] is True
    assert historically_known == []
    assert currently_known
    assert currently_known[0]["effective_at"] == "2025-02-01T00:00:00.000000+00:00"
    assert before_effective_time == []


def test_checkpoint_resume_is_idempotent_and_fingerprint_bound(tmp_path: Path):
    path = tmp_path / "per_query.jsonl"
    record = {
        "status": "completed", "query_id": "q1",
        "config_fingerprint": "fingerprint-a",
    }
    append_checkpoint(path, record)
    completed = read_completed(path, "fingerprint-a")
    assert list(completed) == ["q1"]
    with pytest.raises(ValueError, match="fingerprint mismatch"):
        read_completed(path, "fingerprint-b")


def test_run_baseline_resumes_and_writes_a_complete_summary(tmp_path: Path):
    bundle = make_bundle(tmp_path)
    run_dir = tmp_path / "runs" / "run-1"
    summary = run_baseline(
        bundle, baseline="b3", run_dir=run_dir,
        config_fingerprint="test-config", top_k=5,
    )
    assert summary["complete"] is True
    assert summary["query_count"] == 3
    first_content = (run_dir / "b3" / "per_query.jsonl").read_text()
    repeated = run_baseline(
        bundle, baseline="b3", run_dir=run_dir,
        config_fingerprint="test-config", top_k=5,
    )
    assert repeated == summary
    assert (run_dir / "b3" / "per_query.jsonl").read_text() == first_content
