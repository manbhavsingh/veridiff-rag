from pathlib import Path

import pytest

from app.veridiff.engine import VeriDiffEngine


def test_active_version_only_excludes_superseded_transitions(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "active-delta.sqlite")
    uri = "https://example.test/docs/guide.md"
    engine.ingest(uri, "# Guide\n\nCache uses memory storage.", "2025-01-01T00:00:00Z", "v1")
    engine.ingest(uri, "# Guide\n\nCache uses SQLite storage.", "2025-02-01T00:00:00Z", "v2")
    engine.ingest(uri, "# Guide\n\nCache uses durable SQLite storage.", "2025-03-01T00:00:00Z", "v3")

    as_of = "2025-03-15T00:00:00Z"
    all_visible = engine.search_changes("cache storage", as_of=as_of)
    active_only = engine.search_changes(
        "cache storage", as_of=as_of, active_version_only=True
    )

    assert len(all_visible) == 2
    assert len(active_only) == 1
    assert active_only[0]["to_version_id"] == engine.version_at(uri, as_of)["version_id"]


def test_active_version_only_requires_valid_time(tmp_path: Path) -> None:
    engine = VeriDiffEngine(tmp_path / "active-delta.sqlite")
    with pytest.raises(ValueError, match="requires an as_of timestamp"):
        engine.search_changes("cache storage", active_version_only=True)
