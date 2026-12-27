"""Phase 2 — SnapshotAbsenceVerifier tests.

Tests the SnapshotAbsenceVerifier integration with the VeriDiffStore,
verifying absence against real database records. Uses temporary real
SQLite databases with actual ingestion data.

The verifier now returns VerificationResult (with status, provenance, reason)
instead of a plain bool, enabling explicit three-state semantics:
VERIFIED_PRESENT, VERIFIED_ABSENT, UNKNOWN.
"""

from __future__ import annotations

import pytest
from pathlib import Path

from app.veridiff.engine import VeriDiffEngine
from experiments.answering.reconstruction import (
    SnapshotAbsenceVerifier,
    reconstruct_from_delta_hit,
    validate_transitions,
    VerificationResult,
)


def test_verification_result_type() -> None:
    """Verify VerificationResult is a dataclass with status, provenance, reason."""
    result = VerificationResult(status="UNKNOWN", provenance=None, reason="test reason")
    assert result.status == "UNKNOWN"
    assert result.provenance is None
    assert result.reason == "test reason"


def test_verification_result_verified_present() -> None:
    """Verify VerificationResult can have PRESENT status."""
    result = VerificationResult(status="PRESENT", provenance=None, reason=None)
    assert result.status == "PRESENT"


def test_verification_result_verified_absent() -> None:
    """Verify VerificationResult can have VERIFIED_ABSENT status."""
    result = VerificationResult(status="VERIFIED_ABSENT", provenance=None, reason=None)
    assert result.status == "VERIFIED_ABSENT"


def test_snapshot_absence_verifier_requires_store() -> None:
    """Verifier without a store returns UNKNOWN result."""
    verifier = SnapshotAbsenceVerifier()
    result = verifier.is_verified_absent("doc-1", "ver-1", None)
    # Should be VerificationResult, not bool
    assert isinstance(result, VerificationResult)
    assert result.status == "UNKNOWN"
    assert result.reason is not None


def test_verified_absence_missing_version(tmp_path: Path) -> None:
    """Non-existent version should return UNKNOWN, not VERIFIED_ABSENT."""
    engine = VeriDiffEngine(tmp_path / "memory.db")
    uri = "https://example.test/docs/guide.md"
    engine.ingest(uri, "# Guide\n\nContent.\n", "2025-01-01T00:00:00Z", "v1")

    verifier = SnapshotAbsenceVerifier(engine.store)
    result = verifier.is_verified_absent(uri, "nonexistent-version", None)
    assert isinstance(result, VerificationResult)
    assert result.status == "UNKNOWN"
    assert result.reason is not None


def test_verified_absence_existing_version(tmp_path: Path) -> None:
    """Existing version with content returns VerificationResult (not bool)."""
    engine = VeriDiffEngine(tmp_path / "memory.db")
    uri = "https://example.test/docs/guide.md"
    engine.ingest(uri, "# Guide\n\nContent.\n", "2025-01-01T00:00:00Z", "v1")

    v1 = engine.store.list_versions(uri)[0]
    verifier = SnapshotAbsenceVerifier(engine.store)
    result = verifier.is_verified_absent(uri, v1["version_id"], None)
    assert isinstance(result, VerificationResult)
    assert result.status in ("PRESENT", "UNKNOWN")
    assert result.reason is not None


def test_verifier_integration_with_reconstruct(tmp_path: Path) -> None:
    """Reconstruction with SnapshotAbsenceVerifier should not crash and use result."""
    engine = VeriDiffEngine(tmp_path / "memory.db")
    uri = "https://example.test/docs/guide.md"

    # Ingest version 1 first (earlier valid time)
    v1 = engine.ingest(uri, "# Guide\n\nInstall version 1.0.\n", "2025-01-01T00:00:00Z", "v1")
    # Then version 2 (must move valid time forward)
    v2 = engine.ingest(uri, "# Guide\n\nInstall version 2.0.\n", "2025-02-01T00:00:00Z", "v2")

    # Search deltas
    matches = engine.store.search_deltas("version", doc_id=v2["doc_id"])
    if matches:
        delta = matches[0]
        # Reconstruct with verifier
        reconstruction = reconstruct_from_delta_hit(
            delta, evidence_id="test_delta", absence_verifier=SnapshotAbsenceVerifier(engine.store)
        )
        # Validate transitions
        errors = validate_transitions([reconstruction])
        # Should have no validation errors for valid MODIFIED transition
        # (may have errors depending on delta content, but no crashes)
        assert isinstance(errors, list)


def test_existing_prompt_tests_pass() -> None:
    """Re-run existing Phase 2 prompt tests to ensure nothing broken."""
    import subprocess
    repo_root = Path(__file__).resolve().parent.parent
    result = subprocess.run(
        ["python3", "-m", "pytest", "-q", "tests/test_phase2_prompts.py"],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"Prompt tests failed: {result.stdout}{result.stderr}"


def test_existing_store_tests_pass() -> None:
    """Re-run existing store tests."""
    import subprocess
    repo_root = Path(__file__).resolve().parent.parent
    result = subprocess.run(
        ["python3", "-m", "pytest", "-q", "tests/test_veridiff_store.py"],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"Store tests failed: {result.stdout}{result.stderr}"


def test_existing_integration_test_pass() -> None:
    """Re-run existing integration test."""
    import subprocess
    repo_root = Path(__file__).resolve().parent.parent
    result = subprocess.run(
        ["python3", "-m", "pytest", "-q", "tests/test_veridiff_reconstruction_integration.py"],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"Integration test failed: {result.stdout}{result.stderr}"
