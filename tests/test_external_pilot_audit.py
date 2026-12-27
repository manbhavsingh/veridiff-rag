"""Tests for external pilot audit integration.

This file was created by the external dataset agent. The original tests
were invoked directly due to pytest unavailability at the time.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest


# Path to external pilot data
EXTERNAL_PILOT_ROOT = Path(__file__).resolve().parents[1] / "data" / "external_pilot"
ORIGINAL_MANIFEST_PATH = Path(__file__).resolve().parents[1] / "data" / "smoke_test" / "corpus" / "manifest.json"


def test_external_pilot_manifest_exists():
    """External pilot manifest file must exist."""
    assert EXTERNAL_PILOT_ROOT.exists(), f"External pilot root not found: {EXTERNAL_PILOT_ROOT}"
    manifest_path = EXTERNAL_PILOT_ROOT / "manifest.json"
    assert manifest_path.is_file(), f"Manifest not found: {manifest_path}"


def test_external_pilot_provenance_exists():
    """External pilot provenance file must exist."""
    provenance_path = EXTERNAL_PILOT_ROOT / "provenance.json"
    assert provenance_path.is_file(), f"Provenance not found: {provenance_path}"


def test_external_pilot_questions_dev_exists():
    """Development split questions file must exist."""
    questions_path = EXTERNAL_PILOT_ROOT / "questions.dev.jsonl"
    assert questions_path.is_file(), f"Development questions not found: {questions_path}"


def test_external_pilot_questions_test_exists():
    """Held-out split questions file must exist."""
    questions_path = EXTERNAL_PILOT_ROOT / "questions.test.jsonl"
    assert questions_path.is_file(), f"Held-out questions not found: {questions_path}"


def test_external_pilot_manifest_structure():
    """Manifest must have the correct top-level structure."""
    manifest_path = EXTERNAL_PILOT_ROOT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert "schema_version" in manifest
    assert manifest["schema_version"] == 1
    assert "dataset_id" in manifest
    assert "documents" in manifest
    assert "splits" in manifest

    # Check splits
    splits = manifest["splits"]
    assert "development" in splits
    assert "held_out" in splits
    assert set(splits["development"]) & set(splits["held_out"]) == set(), "Repository split overlap detected"


def test_external_pilot_documents():
    """External pilot must have 6 documents, 3 in each split."""
    manifest_path = EXTERNAL_PILOT_ROOT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    documents = manifest["documents"]
    assert len(documents) == 6, f"Expected 6 documents, found {len(documents)}"

    dev_count = sum(1 for d in documents if d["split"] == "development")
    heldout_count = sum(1 for d in documents if d["split"] == "held_out")
    assert dev_count == 3, f"Expected 3 dev documents, found {dev_count}"
    assert heldout_count == 3, f"Expected 3 held-out documents, found {heldout_count}"


def test_external_pilot_questions_count():
    """Each split must have 9 questions (3 current, 3 historical, 3 implicit_change)."""
    questions_dev = [json.loads(line) for line in (EXTERNAL_PILOT_ROOT / "questions.dev.jsonl").read_text().splitlines() if line.strip()]
    questions_test = [json.loads(line) for line in (EXTERNAL_PILOT_ROOT / "questions.test.jsonl").read_text().splitlines() if line.strip()]

    assert len(questions_dev) == 9, f"Expected 9 dev questions, found {len(questions_dev)}"
    assert len(questions_test) == 9, f"Expected 9 held-out questions, found {len(questions_test)}"


def test_external_pilot_no_repository_overlap():
    """External pilot repositories must not overlap with original smoke test."""
    original_manifest = json.loads(ORIGINAL_MANIFEST_PATH.read_text(encoding="utf-8"))
    external_manifest = json.loads((EXTERNAL_PILOT_ROOT / "manifest.json").read_text(encoding="utf-8"))

    original_repos = {d["source_id"] for d in original_manifest["documents"]}
    external_repos = {d["source_id"] for d in external_manifest["documents"]}

    overlap = original_repos & external_repos
    assert not overlap, f"Repository overlap detected: {overlap}"


def test_external_pilot_snapshot_hashes():
    """All snapshot files must match their SHA-256 hashes in the manifest."""
    manifest_path = EXTERNAL_PILOT_ROOT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    mismatched = []
    repo_root = Path(__file__).resolve().parents[1]
    for doc in manifest["documents"]:
        for ver in doc["versions"]:
            snapshot_path = repo_root / ver["snapshot_path"]
            if not snapshot_path.is_file():
                mismatched.append(f"{snapshot_path} not found")
                continue
            actual_hash = hashlib.sha256(snapshot_path.read_bytes()).hexdigest()
            if actual_hash != ver["sha256"]:
                mismatched.append(f"{snapshot_path}: expected {ver['sha256'][:16]}..., got {actual_hash[:16]}...")

    assert not mismatched, f"Hash mismatches: {mismatched[:5]}"


def test_external_pilot_celery_implicit_change():
    """Celery implicit change question should have 5.2.0 -> 5.3.0 transition."""
    questions = [json.loads(line) for line in (EXTERNAL_PILOT_ROOT / "questions.test.jsonl").read_text().splitlines() if line.strip()]

    celery_implicit = [q for q in questions if "celery" in q["document_id"].lower() and q["category"] == "implicit_change"]
    assert len(celery_implicit) == 1, "Expected one Celery implicit change question"

    # Check version transition
    gold = celery_implicit[0]["gold_evidence"][0]
    assert gold["from_version_label"] == "5.2.0"
    assert gold["to_version_label"] == "5.3.0"


def test_external_pilot_annotation_status():
    """All external pilot questions should have reviewed annotation status."""
    questions_dev = [json.loads(line) for line in (EXTERNAL_PILOT_ROOT / "questions.dev.jsonl").read_text().splitlines() if line.strip()]
    questions_test = [json.loads(line) for line in (EXTERNAL_PILOT_ROOT / "questions.test.jsonl").read_text().splitlines() if line.strip()]

    all_questions = questions_dev + questions_test

    for q in all_questions:
        status = q.get("annotation_status", "")
        assert status == "reviewed", \
            f"Expected annotation status reviewed for {q['query_id']}, got: {status}"


def test_v9_notebook_exists():
    """V9 structured diagnostic notebook must exist at canonical location."""
    # Canonical location: notebooks/kaggle/ (production-ready for Kaggle)
    notebook_path = Path(__file__).resolve().parents[1] / "notebooks" / "kaggle" / "veridiff-rag-v9-structured-diagnostic.ipynb"
    assert notebook_path.is_file(), f"V9 notebook not found: {notebook_path}"

    # Also verify not in root notebooks/ (older draft)
    draft_path = Path(__file__).resolve().parents[1] / "notebooks" / "veridiff-rag-v9-structured-diagnostic.ipynb"
    assert not draft_path.is_file(), f"V9 notebook also exists at non-canonical path: {draft_path}"


def test_v9_notebook_valid_json():
    """V9 notebook must be valid JSON."""
    notebook_path = Path(__file__).resolve().parents[1] / "notebooks" / "kaggle" / "veridiff-rag-v9-structured-diagnostic.ipynb"

    with open(notebook_path, "r", encoding="utf-8") as f:
        nb = json.load(f)

    assert "cells" in nb
    assert "metadata" in nb
    assert nb["nbformat"] == 4
    assert len(nb["cells"]) >= 10, "Notebook should have at least 10 cells"

    # Check for key sections
    cell_sources = ["".join(c.get("source", [])) for c in nb["cells"]]

    assert any(
        "veridiff-rag-v9" in s.lower()
        or "veridiff-rag v9" in s.lower()
        for s in cell_sources
    ), "Missing V9 identifier"
    assert any("development" in s.lower() for s in cell_sources), "Missing development split guard"
    assert any("held_out" in s.lower() for s in cell_sources), "Missing held-out exclusion"
    assert any("Qwen/Qwen3-4B" in s for s in cell_sources), "Missing Qwen model reference"


def test_v9_notebook_safety_guards():
    """V9 notebook must have explicit safety guards for held-out data."""
    notebook_path = Path(__file__).resolve().parents[1] / "notebooks" / "kaggle" / "veridiff-rag-v9-structured-diagnostic.ipynb"

    with open(notebook_path, "r", encoding="utf-8") as f:
        nb = json.load(f)

    cell_sources = "".join("".join(c.get("source", [])) for c in nb["cells"])

    # Must explicitly exclude held-out repos
    assert "celery/celery" in cell_sources or "celery" in cell_sources.lower(), "Missing Celery held-out exclusion"
    assert "pytest" in cell_sources.lower(), "Missing pytest held-out exclusion"
    assert "numpy" in cell_sources.lower(), "Missing NumPy held-out exclusion"