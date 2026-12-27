from pathlib import Path

import pytest

from app.veridiff.engine import VeriDiffEngine
from app.veridiff.store import VeriDiffStore

URI = "https://example.test/docs/guide.md"


def test_ingest_preserves_versions_and_closes_previous_validity(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "memory.db")
    first = engine.ingest(URI, "# Guide\n\nInstall version 1.0.\n", "2025-01-01T00:00:00Z", "v1")
    second = engine.ingest(URI, "# Guide\n\nInstall version 2.0.\n", "2025-02-01T00:00:00Z", "v2")

    assert first["version_seq"] == 1
    assert second["version_seq"] == 2
    assert first["doc_id"] == second["doc_id"]
    versions = engine.store.list_versions(URI)
    assert len(versions) == 2
    assert versions[0]["valid_to"] == "2025-02-01T00:00:00.000000+00:00"
    assert versions[0]["superseded_by"] == second["version_id"]
    assert versions[1]["valid_to"] is None


def test_valid_time_boundaries_return_correct_revision(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "memory.db")
    engine.ingest(URI, "# Guide\n\nVersion one.", "2025-01-01T00:00:00Z")
    engine.ingest(URI, "# Guide\n\nVersion two.", "2025-02-01T00:00:00Z")
    assert engine.version_at(URI, "2025-01-31T23:59:59Z")["version_seq"] == 1
    assert engine.version_at(URI, "2025-02-01T00:00:00Z")["version_seq"] == 2


def test_transaction_time_reconstructs_prior_knowledge(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "memory.db")
    engine.ingest(URI, "# Guide\n\nVersion one.", "2025-01-01T00:00:00Z")
    first_record = engine.store.list_versions(URI)[0]["recorded_at"]
    engine.ingest(URI, "# Guide\n\nVersion two.", "2025-02-01T00:00:00Z")
    old = engine.version_at(URI, "2025-02-15T00:00:00Z", recorded_as_of=first_record)
    current = engine.version_at(URI, "2025-02-15T00:00:00Z")
    assert old["version_seq"] == 1
    assert old["interval_valid_to"] is None
    assert current["version_seq"] == 2


def test_identical_current_content_is_an_idempotent_noop(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "memory.db")
    kwargs = {"valid_from": "2025-01-01T00:00:00Z", "version_label": "v1"}
    first = engine.ingest(URI, "# Guide\n\nSame text.", **kwargs)
    second = engine.ingest(URI, "# Guide\n\nSame text.", **kwargs)
    assert first["changed"] is True
    assert second["changed"] is False
    assert second["version_id"] == first["version_id"]
    assert len(engine.store.list_versions(URI)) == 1


def test_reverting_to_older_content_creates_a_new_version(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "memory.db")
    engine.ingest(URI, "# Guide\n\nVersion one.", "2025-01-01T00:00:00Z")
    engine.ingest(URI, "# Guide\n\nVersion two.", "2025-02-01T00:00:00Z")
    third = engine.ingest(URI, "# Guide\n\nVersion one.", "2025-03-01T00:00:00Z")
    assert third["version_seq"] == 3
    assert len(engine.store.list_versions(URI)) == 3


def test_delta_units_are_persisted_and_searchable(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "memory.db")
    engine.ingest(URI, "# Guide\n\nInstall version 1.0.\n", "2025-01-01T00:00:00Z")
    result = engine.ingest(URI, "# Guide\n\nInstall version 2.0.\n", "2025-02-01T00:00:00Z")
    matches = engine.search_changes("version 2.0", doc_id=result["doc_id"])
    assert matches
    assert "2.0" in matches[0]["diff_text"]
    assert matches[0]["change_type"] == "MODIFIED"


def test_chunks_are_retained_for_both_versions(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "memory.db")
    one = engine.ingest(URI, "# Guide\n\nVersion one.", "2025-01-01T00:00:00Z")
    two = engine.ingest(URI, "# Guide\n\nVersion two.", "2025-02-01T00:00:00Z")
    assert engine.store.get_chunks(one["version_id"])
    assert engine.store.get_chunks(two["version_id"])


def test_invalid_timestamps_and_backdated_revisions_are_rejected(tmp_path: Path) -> None:
    store = VeriDiffStore(tmp_path / "memory.db")
    with pytest.raises(ValueError, match="explicit timezone"):
        store.ingest_markdown(URI, "# Guide\n\nText", valid_from="2025-01-01T00:00:00")
    store.ingest_markdown(URI, "# Guide\n\nFirst", valid_from="2025-02-01T00:00:00Z")
    with pytest.raises(ValueError, match="later than the current version"):
        store.ingest_markdown(URI, "# Guide\n\nBackdated", valid_from="2025-01-15T00:00:00Z")


def test_delta_search_rejects_invalid_limit_and_ignores_punctuation(tmp_path: Path) -> None:
    store = VeriDiffStore(tmp_path / "memory.db")
    assert store.search_deltas("?! -- ...") == []
    with pytest.raises(ValueError, match="limit"):
        store.search_deltas("anything", limit=0)


def test_chunk_search_can_be_scoped_to_valid_time(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "memory.db")
    engine.ingest(URI, "# Guide\n\nInstall tool version alpha.", "2025-01-01T00:00:00Z")
    engine.ingest(URI, "# Guide\n\nInstall tool version beta.", "2025-02-01T00:00:00Z")
    january = engine.search_chunks("Install tool", canonical_uri=URI, as_of="2025-01-15T00:00:00Z")
    march = engine.search_chunks("Install tool", canonical_uri=URI, as_of="2025-03-01T00:00:00Z")
    assert len(january) == 1 and "alpha" in january[0]["text"]
    assert len(march) == 1 and "beta" in march[0]["text"]


def test_delta_search_returns_old_and_new_text(tmp_path: Path) -> None:
    store = VeriDiffStore(tmp_path / "memory.db")
    uri = "https://example.test/docs/api.md"
    store.ingest_markdown(uri, "# API\n\nUse timeout=30.\n", valid_from="2025-01-01T00:00:00Z", version_label="v1")
    store.ingest_markdown(uri, "# API\n\nUse timeout=60.\n", valid_from="2025-02-01T00:00:00Z", version_label="v2")

    hits = store.search_deltas("timeout", canonical_uri=uri)
    assert len(hits) == 1
    hit = hits[0]
    assert hit["change_type"] == "MODIFIED"
    assert "timeout=30" in hit["old_text"]
    assert "timeout=60" in hit["new_text"]
    assert "Old:" in hit["diff_text"] and "New:" in hit["diff_text"]
