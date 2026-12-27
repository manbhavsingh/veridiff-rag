import json
import pytest
from pathlib import Path

from app.veridiff.store import VeriDiffStore
from experiments.answering.reconstruction import reconstruct_from_delta_hit, validate_transitions


def test_store_to_reconstruction_integration(tmp_path: Path) -> None:
    """V10: Full end-to-end integration test.
    
    Exercise the real pipeline:
    - Ingest two document versions
    - Search deltas
    - Reconstruct from delta record
    - Validate transitions
    """
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    URI = "https://example.test/docs/guide.md"
    
    # Step 1: Ingest two versions using the production API
    store = VeriDiffStore(tmp / "memory.db")
    result1 = store.ingest_markdown(
        URI, "# Guide\n\nInstall version alpha.\n", valid_from="2025-01-01T00:00:00Z"
    )
    result2 = store.ingest_markdown(
        URI, "# Guide\n\nInstall version beta.\n", valid_from="2025-02-01T00:00:00Z"
    )
    doc_id = result2["doc_id"]
    
    # Step 2: Execute actual search_deltas()
    # Note: search_deltas returns dict with delta_id, doc_id, from_version_id,
    # to_version_id, section_path, change_type, diff_text, effective_at,
    # old_text, new_text
    matches = store.search_deltas("version", doc_id=doc_id)
    assert len(matches) >= 1, "should find delta records"
    delta = matches[0]
    
    # Step 2 verified: actual search_deltas() returns old_text and new_text
    assert "old_text" in delta, "old_text should be present in delta record"
    assert "new_text" in delta, "new_text should be present in delta record"
    assert "diff_text" in delta, "diff_text should be present"
    assert "change_type" in delta, "change_type should be present"
    assert isinstance(delta["delta_id"], str)
    assert delta["delta_id"]
    assert delta["doc_id"] == doc_id
    # Verify change_type is MODIFIED (production behavior)
    assert delta["change_type"] == "MODIFIED", f"Expected MODIFIED, got {delta['change_type']}"
    # Verify old_text contains expected content
    assert "Install version alpha" in (delta["old_text"] or ""), "old_text should contain alpha content"
    # Verify new_text contains expected content
    assert "Install version beta" in (delta["new_text"] or ""), "new_text should contain beta content"
    # Verify diff_text describes the change
    assert "version" in (delta["diff_text"] or "").lower(), "diff_text should describe the change"
    
    # Step 2 verified: actual search_deltas() returns old_text and new_text
    
    # Step 3: Pass actual returned delta into reconstruction
    reconstruction = reconstruct_from_delta_hit(delta, evidence_id="test_delta")
    
    # Step 4: Validate through validate_transitions
    errors = validate_transitions([reconstruction])
    # Should have no errors for valid MODIFIED transition
    assert len(errors) == 0, f"Validation errors: {errors}"
    
    # Verify key fields are preserved
    assert reconstruction.change_type == "MODIFIED"
    assert reconstruction.before.status == "PRESENT"
    assert reconstruction.after.status == "PRESENT"
    # Verify source provenance is tracked
    assert reconstruction.before.provenance is not None
    assert reconstruction.after.provenance is not None
    # Verify delta_id is preserved
    assert reconstruction.evidence_id == "test_delta"