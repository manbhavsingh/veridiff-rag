"""Validate external pilot provenance, split isolation, source hashes and quotes."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parents[1]
sys.path.insert(0, str(REPO_ROOT))

from experiments.smoke_test.dataset import load_bundle, validate_bundle

manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
provenance = json.loads((ROOT / "provenance.json").read_text(encoding="utf-8"))
assert len(manifest["documents"]) == 6
assert {d["split"] for d in manifest["documents"]} == {"development", "held_out"}
assert all(len(d["versions"]) == 3 for d in manifest["documents"])

existing = set(provenance["existing_v8_2_repositories"])
new = {d["source_id"] for d in manifest["documents"]}
assert len(new) == 6 and not (existing & new), sorted(existing & new)
assert set(manifest["splits"]["development"]).isdisjoint(manifest["splits"]["held_out"])
assert new == set(manifest["splits"]["development"]) | set(manifest["splits"]["held_out"])

def normalized_text(value: str) -> str:
    return " ".join(value.casefold().split())

all_questions = []
for split, filename in (("development", "questions.dev.jsonl"), ("held_out", "questions.test.jsonl")):
    bundle = load_bundle(ROOT / "manifest.json", ROOT / filename, repo_root=REPO_ROOT)
    errors = validate_bundle(bundle, expected_documents=6, expected_questions=9, verify_hashes=True, verify_quotes=True)
    assert not errors, "\n".join(errors)
    assert {q["document_id"] for q in bundle.questions} == {d["doc_id"] for d in manifest["documents"] if d["split"] == split}
    assert all(q.get("status") == "draft" and q.get("annotation_status") == "reviewed" for q in bundle.questions)
    all_questions.extend(bundle.questions)
    docs_by_id = {d["doc_id"]: d for d in manifest["documents"]}
    for q in bundle.questions:
        doc = docs_by_id[q["document_id"]]
        versions = {v["version_label"]: v for v in doc["versions"]}
        for gold in q["gold_evidence"]:
            change_type = gold.get("change_type")
            if change_type not in {"ADDED", "REMOVED"}:
                continue
            required_side = "old" if change_type == "ADDED" else "new"
            required_label = gold["from_version_label"] if required_side == "old" else gold["to_version_label"]
            checks = [c for c in gold.get("state_absence_checks", []) if c.get("missing_side") == required_side]
            assert len(checks) == 1, f"{q['query_id']}: missing {required_side} absence check"
            check = checks[0]
            version = versions[required_label]
            assert check.get("version_label") == required_label
            assert check.get("snapshot_sha256") == version["sha256"]
            assert check.get("method") == "casefold_whitespace_collapse_substring_absence"
            assert check.get("check_status") == "textually_absent_pending_semantic_review"
            assert check.get("needle", "").strip()
            text = (REPO_ROOT / version["snapshot_path"]).read_text(encoding="utf-8-sig")
            assert normalized_text(check["needle"]) not in normalized_text(text), f"{q['query_id']}: absence needle found"

assert len(all_questions) == 18
assert len({q["query_id"] for q in all_questions}) == 18
for q in all_questions:
    assert all(g.get("document_id") == q["document_id"] for g in q["gold_evidence"])
print("External pilot validation passed: 6 repositories, 18 questions, 3 snapshots each, repository-disjoint splits, all hashes/quotes and state-absence checks valid, annotations pending.")
