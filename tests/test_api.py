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


def test_api_ingest_new_document_and_version() -> None:
    r1 = api.ingest_document(
        api.IngestDocumentRequest(
            doc_id="user_test_policy",
            title="Test Policy",
            project="Test Policy",
            version_label="1.0",
            valid_from="2026-01-01T00:00:00Z",
            content="# Retry Policy\n\nDefault retry limit is 3.\n",
        )
    )
    assert r1["changed"] is True
    assert r1["version_seq"] == 1
    assert r1["delta_count"] == 0

    r2 = api.ingest_document(
        api.IngestDocumentRequest(
            doc_id="user_test_policy",
            version_label="2.0",
            valid_from="2026-06-01T00:00:00Z",
            content="# Retry Policy\n\nDefault retry limit is 5.\n",
        )
    )
    assert r2["changed"] is True
    assert r2["version_seq"] == 2
    assert r2["delta_count"] == 1

    diffs = api.get_document_diffs(doc_id="user_test_policy", limit=10)
    assert diffs["count"] == 1
    assert diffs["deltas"][0]["change_type"] == "MODIFIED"


def test_api_benchmarks_and_compare() -> None:
    bm = api.get_benchmarks()
    assert len(bm["ablation"]) >= 6
    assert len(bm["held_out_questions"]) == 9
    assert bm["dev_vs_held_out"]["held_out"]["semantic_ver_acc"] == "9/9"

    cmp_res = api.compare_naive_vs_veridiff(
        api.CompareRequest(
            question="In Django 4.2, how does register_converter() work?",
            category="historical",
            doc_id="django_url_dispatch",
            as_of="2023-04-03T08:24:35Z",
            top_k=2,
        )
    )
    assert cmp_res["naive"]["label"] == "Naive Latest-Only RAG"
    assert cmp_res["veridiff"]["label"] == "VeriDiff-RAG (Bitemporal + Delta RRF)"
    assert cmp_res["version_divergence"] is True
