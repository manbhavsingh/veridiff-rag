"""Validation tests for the expanded N=36 dev_v2 question set."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "external_pilot" / "manifest.json"
ORIG_DEV = ROOT / "data" / "external_pilot" / "questions.dev.jsonl"
DEV_V2 = ROOT / "data" / "external_pilot" / "questions.dev_v2.jsonl"
DEV_DOCS = {"django_url_dispatch", "flask_quickstart_templates", "sqlalchemy_select_attributes"}


def _norm(s: str) -> str:
    return " ".join(s.casefold().split())


def test_dev_v2_dataset_integrity_and_verbatim_quotes() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    snaps: dict[tuple[str, str], str] = {}
    times: dict[tuple[str, str], str] = {}
    for d in manifest["documents"]:
        if d["doc_id"] in DEV_DOCS:
            assert d.get("split") == "development"
            for v in d["versions"]:
                snaps[(d["doc_id"], v["version_label"])] = (ROOT / v["snapshot_path"]).read_text(encoding="utf-8-sig")
                times[(d["doc_id"], v["version_label"])] = v["valid_from"]

    orig = [json.loads(l) for l in ORIG_DEV.read_text(encoding="utf-8").splitlines() if l.strip()]
    v2 = [json.loads(l) for l in DEV_V2.read_text(encoding="utf-8").splitlines() if l.strip()]

    assert len(v2) == 36
    assert len({r["query_id"] for r in v2}) == 36
    assert {r["document_id"] for r in v2} == DEV_DOCS
    for orig_row in orig:
        assert orig_row in v2, f"Original dev row altered or missing: {orig_row['query_id']}"

    for r in v2:
        assert r["target_valid_time"] == times[(r["document_id"], r["target_version_label"])]
        for ev in r["gold_evidence"]:
            if ev["evidence_type"] == "chunk":
                assert _norm(ev["quote"]) in _norm(snaps[(ev["document_id"], ev["version_label"])])
            else:
                if ev["old_quote"]:
                    assert _norm(ev["old_quote"]) in _norm(snaps[(ev["document_id"], ev["from_version_label"])])
                if ev["new_quote"]:
                    assert _norm(ev["new_quote"]) in _norm(snaps[(ev["document_id"], ev["to_version_label"])])
