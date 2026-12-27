"""Unit tests for the FastAPI web demo backend (no network or live API key)."""

from __future__ import annotations

import json
import pytest

fastapi = pytest.importorskip("fastapi")

from app import api  # noqa: E402


def test_api_health_and_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    h = api.health()
    assert h["status"] == "ok"
    assert h["llm_enabled"] is False
    assert h["index_stats"]["documents"] == 6
    assert h["index_stats"]["chunks"] > 100

    docs = api.list_documents()
    assert len(docs["documents"]) == 6


def test_api_diff_and_sandbox() -> None:
    diffs = api.get_document_diffs(doc_id="django_url_dispatch", limit=10)
    assert diffs["count"] >= 1
    assert diffs["deltas"][0]["change_type"] in {"ADDED", "REMOVED", "MODIFIED"}

    sb = api.diff_sandbox(
        api.DiffSandboxRequest(
            old_text="# API\n\ntimeout=10\n",
            new_text="# API\n\ntimeout=30\n",
        )
    )
    assert sb["count"] == 1
    assert sb["deltas"][0]["change_type"] == "MODIFIED"


def test_api_query_evidence_only_and_mocked_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    res = api.query_veridiff(
        api.QueryRequest(
            question="In Django 5.2, what does register_converter() say about overriding?",
            category="current",
            doc_id="django_url_dispatch",
            as_of="2025-04-02T12:56:34Z",
            use_llm=True,
        )
    )
    assert res["llm_status"] == "disabled_no_api_key"
    assert len(res["evidence"]) >= 1
    assert res["evidence"][0]["to_version_label"] == "5.2"

    # Mock Gemini response and verify strict validator accepts it
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    fake_json = json.dumps({
        "change": None,
        "before": None,
        "after": "Overriding existing converters with django.urls.register_converter() is deprecated.",
        "effective_version": "5.2",
        "evidence_ids": ["e1"],
    })
    monkeypatch.setattr(api, "_call_gemini", lambda s, u: (fake_json, "gemini-2.5-flash"))
    res_llm = api.query_veridiff(
        api.QueryRequest(
            question="In Django 5.2, what does register_converter() say about overriding?",
            category="current",
            doc_id="django_url_dispatch",
            as_of="2025-04-02T12:56:34Z",
            use_llm=True,
        )
    )
    assert res_llm["llm_status"] == "ok"
    assert res_llm["validation"]["valid"] is True
    assert res_llm["answer"]["effective_version"] == "5.2"
