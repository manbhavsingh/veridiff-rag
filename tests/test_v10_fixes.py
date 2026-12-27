"""Regression tests for VeriDiff-RAG V10 audit corrections."""

from __future__ import annotations

import json
from pathlib import Path

from app.veridiff.engine import VeriDiffEngine
from app.veridiff.sections import parse_markdown_sections
from app.veridiff.store import VeriDiffStore
from experiments.answering.prompts import (
    build_current_prompt,
    build_historical_prompt,
    build_implicit_prompt,
    validate_prompt_output_detailed,
)
from experiments.answering.reconstruction import (
    SnapshotAbsenceVerifier,
    format_transitions_for_prompt,
    reconstruct_from_chunk_hit,
    reconstruct_from_delta_hit,
    validate_transitions,
)
from experiments.smoke_test.baselines import B2Adapter, build_b2_index
from experiments.smoke_test.dataset import DatasetBundle


def test_fenced_code_block_headings_are_ignored() -> None:
    text = (
        "# Guide\n\n"
        "Intro text.\n\n"
        "```python\n"
        "# this is a comment, not a heading\n"
        "x = 1\n"
        "```\n\n"
        "~~~\n"
        "## also not a heading\n"
        "~~~\n\n"
        "## Real Section\n\n"
        "Body text.\n"
    )
    sections = parse_markdown_sections(text)
    paths = [s.section_path for s in sections]
    assert paths == ["Guide", "Guide > Real Section"]
    assert "# this is a comment, not a heading" in sections[0].text
    assert "## also not a heading" in sections[0].text


def test_snapshot_absence_verifier_three_states(tmp_path: Path) -> None:
    store = VeriDiffStore(tmp_path / "vd.sqlite")
    uri = "https://example.test/docs/guide.md"
    v1 = store.ingest_markdown(uri, "# Guide\n\nOld feature alpha.\n", valid_from="2025-01-01T00:00:00Z", version_label="v1")
    v2 = store.ingest_markdown(uri, "# Guide\n\nNew feature beta.\n", valid_from="2025-02-01T00:00:00Z", version_label="v2")

    verifier = SnapshotAbsenceVerifier(store)

    # Absent needle in existing snapshot -> VERIFIED_ABSENT with provenance
    res_absent = verifier.is_verified_absent(v1["doc_id"], v1["version_id"], "Guide", needle="New feature beta.")
    assert res_absent.status == "VERIFIED_ABSENT"
    assert res_absent.provenance is not None
    assert res_absent.provenance.version_id == v1["version_id"]
    assert res_absent.provenance.version_label == "v1"

    # Present needle in existing snapshot -> PRESENT
    res_present = verifier.is_verified_absent(v2["doc_id"], v2["version_id"], "Guide", needle="New feature beta.")
    assert res_present.status == "PRESENT"

    # Missing needle -> UNKNOWN (never VERIFIED_ABSENT)
    res_no_needle = verifier.is_verified_absent(v1["doc_id"], v1["version_id"], "Guide")
    assert res_no_needle.status == "UNKNOWN"

    # Missing version -> UNKNOWN
    res_missing = verifier.is_verified_absent(v1["doc_id"], "does-not-exist", "Guide", needle="anything")
    assert res_missing.status == "UNKNOWN"

    # Mismatched document scope -> UNKNOWN
    res_wrong_doc = verifier.is_verified_absent("other-doc-id", v1["version_id"], "Guide", needle="New feature beta.")
    assert res_wrong_doc.status == "UNKNOWN"


def test_reconstruct_added_removed_modified_with_absence_verifier(tmp_path: Path) -> None:
    store = VeriDiffStore(tmp_path / "vd.sqlite")
    uri = "https://example.test/docs/ref.md"
    v1 = store.ingest_markdown(
        uri,
        "# Ref\n\nKeep this.\n\n## Deprecated\n\nOld deprecated line.\n",
        valid_from="2025-01-01T00:00:00Z",
        version_label="1.0",
    )
    v2 = store.ingest_markdown(
        uri,
        "# Ref\n\nKeep this updated.\n\n## Added\n\nBrand new feature line.\n",
        valid_from="2025-02-01T00:00:00Z",
        version_label="2.0",
    )
    verifier = SnapshotAbsenceVerifier(store)

    # ADDED
    added_hit = {
        "delta_id": "d1", "doc_id": v2["doc_id"],
        "from_version_id": v1["version_id"], "to_version_id": v2["version_id"],
        "from_version_label": "1.0", "to_version_label": "2.0",
        "change_type": "ADDED", "section_path": "Ref > Added",
        "old_text": "", "new_text": "Brand new feature line.", "diff_text": "Added section",
    }
    t_add = reconstruct_from_delta_hit(added_hit, evidence_id="e1", absence_verifier=verifier)
    assert t_add.before.status == "VERIFIED_ABSENT"
    assert t_add.before.provenance is not None and t_add.before.provenance.version_label == "1.0"
    assert t_add.after.status == "PRESENT"
    assert "Brand new feature line." in (t_add.after.text or "")
    assert validate_transitions([t_add]) == []

    # REMOVED
    removed_hit = {
        "delta_id": "d2", "doc_id": v2["doc_id"],
        "from_version_id": v1["version_id"], "to_version_id": v2["version_id"],
        "from_version_label": "1.0", "to_version_label": "2.0",
        "change_type": "REMOVED", "section_path": "Ref > Deprecated",
        "old_text": "Old deprecated line.", "new_text": "", "diff_text": "Removed section",
    }
    t_rem = reconstruct_from_delta_hit(removed_hit, evidence_id="e2", absence_verifier=verifier)
    assert t_rem.before.status == "PRESENT"
    assert t_rem.after.status == "VERIFIED_ABSENT"
    assert t_rem.after.provenance is not None and t_rem.after.provenance.version_label == "2.0"
    assert validate_transitions([t_rem]) == []

    # MODIFIED
    mod_hit = {
        "delta_id": "d3", "doc_id": v2["doc_id"],
        "from_version_id": v1["version_id"], "to_version_id": v2["version_id"],
        "from_version_label": "1.0", "to_version_label": "2.0",
        "change_type": "MODIFIED", "section_path": "Ref",
        "old_text": "Keep this.", "new_text": "Keep this updated.", "diff_text": "Modified",
    }
    t_mod = reconstruct_from_delta_hit(mod_hit, evidence_id="e3", absence_verifier=verifier)
    assert t_mod.before.status == "PRESENT"
    assert t_mod.after.status == "PRESENT"
    assert validate_transitions([t_mod]) == []

    # Without verifier, ADDED before stays UNKNOWN (never auto-verified)
    t_add_unverified = reconstruct_from_delta_hit(added_hit, evidence_id="e4", absence_verifier=None)
    assert t_add_unverified.before.status == "UNKNOWN"

    # Prompt rendering preserves explicit status markers
    rendered = format_transitions_for_prompt([t_add, t_rem, t_mod])
    assert "[VERIFIED_ABSENT]" in rendered
    assert "[PRESENT]" in rendered


def test_b3_adapter_propagates_old_new_text_and_ids(tmp_path: Path) -> None:
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    v1_path = docs_dir / "v1.md"
    v2_path = docs_dir / "v2.md"
    v1_path.write_text("# Config\n\nUse timeout=10.\n", encoding="utf-8")
    v2_path.write_text("# Config\n\nUse timeout=30.\n", encoding="utf-8")

    manifest = {
        "schema_version": 1,
        "dataset_id": "test",
        "documents": [{
            "doc_id": "cfg",
            "canonical_uri": "https://example.test/cfg",
            "source_id": "test/repo",
            "project": "test",
            "title": "Config",
            "versions": [
                {"version_label": "1.0", "valid_from": "2025-01-01T00:00:00Z", "snapshot_path": "docs/v1.md"},
                {"version_label": "2.0", "valid_from": "2025-02-01T00:00:00Z", "snapshot_path": "docs/v2.md"},
            ],
        }],
    }
    bundle = DatasetBundle(tmp_path / "m.json", tmp_path / "q.jsonl", tmp_path, manifest, ())
    db_path = tmp_path / "b2.sqlite"
    build_b2_index(bundle, db_path)
    adapter = B2Adapter(bundle, db_path)

    hits = adapter.search_b3({
        "query_id": "q1",
        "category": "implicit_change",
        "question": "How did timeout change?",
        "target_valid_time": "2025-02-15T00:00:00Z",
    }, top_k=5)
    delta_hits = [h for h in hits if h["evidence_type"] == "delta"]
    assert delta_hits, "expected at least one delta hit"
    d = delta_hits[0]
    assert "timeout=10" in d["old_text"]
    assert "timeout=30" in d["new_text"]
    assert d["from_version_id"] and d["to_version_id"]
    assert d["from_version_label"] == "1.0" and d["to_version_label"] == "2.0"

    chunk_hits = [h for h in hits if h["evidence_type"] == "chunk"]
    assert chunk_hits
    assert chunk_hits[0]["version_id"] and chunk_hits[0]["doc_id"]


def test_prompts_and_detailed_validator_with_transitions() -> None:
    t_chunk = reconstruct_from_chunk_hit(
        {"doc_id": "d1", "version_id": "v2", "version_label": "5.2", "section_path": "URLs", "text": "Overriding is deprecated."},
        evidence_id="e1",
    )
    current_prompt = build_current_prompt("What is deprecated?", [t_chunk])
    assert "[PRESENT] (5.2): Overriding is deprecated." in current_prompt
    hist_prompt = build_historical_prompt("What was documented?", [t_chunk])
    assert "historical" in hist_prompt.lower()
    imp_prompt = build_implicit_prompt("What changed?", [t_chunk])
    assert "implicit-change" in imp_prompt.lower()

    # Current/historical allow change=None and before=None
    res_cur = validate_prompt_output_detailed(
        json.dumps({"change": None, "before": None, "after": "Overriding is deprecated.", "effective_version": "5.2", "evidence_ids": ["e1"]}),
        [t_chunk],
        category="current",
    )
    assert res_cur["valid"] is True and res_cur["abstained"] is False and res_cur["status"] == "valid"

    # Valid abstention is distinct from invalid JSON
    res_abs = validate_prompt_output_detailed(
        json.dumps({"change": "INSUFFICIENT_EVIDENCE", "before": None, "after": None, "effective_version": None, "evidence_ids": []}),
        [t_chunk],
        category="current",
    )
    assert res_abs["valid"] is True and res_abs["abstained"] is True and res_abs["status"] == "valid_abstention"

    res_bad = validate_prompt_output_detailed('{"change": "unterminated', [t_chunk], category="current")
    assert res_bad["valid"] is False and res_bad["abstained"] is False and res_bad["status"] == "truncated_json"


def test_rst_section_parsing_and_concise_formatter() -> None:
    from experiments.answering.reconstruction import format_transitions_concise

    rst = (
        "Main Title\n"
        "==========\n\n"
        "Intro text.\n\n"
        "Sub Section\n"
        "-----------\n\n"
        "Details about templates.\n"
    )
    sections = parse_markdown_sections(rst)
    assert [s.section_path for s in sections] == ["Main Title", "Main Title > Sub Section"]
    assert "Details about templates." in sections[1].text

    t_chunk = reconstruct_from_chunk_hit(
        {"doc_id": "d1", "version_id": "v2", "version_label": "5.2", "section_path": "Sub Section", "text": "Details about templates."},
        evidence_id="e1",
    )
    concise = format_transitions_concise([t_chunk])
    assert "[e1] Version 5.2 | Section: Sub Section" in concise
    assert "[PRESENT]" not in concise
    assert "n/a ->" not in concise
