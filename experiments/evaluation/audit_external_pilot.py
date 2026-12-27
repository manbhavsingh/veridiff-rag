#!/usr/bin/env python3
"""Read-only provenance, split, hash, annotation and quote audit for V9 pilot.

The script is intentionally strict: unresolved repository identity, missing
version metadata, quote mismatch, or non-pending annotations are reported as
errors. It does not certify upstream GitHub identity by network lookup; that
still requires human review of the canonical repository and ref URLs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
EXPECTED_SPLITS = {"development": "dev", "held_out": "test"}
REQUIRED_CATEGORIES = {"current", "historical", "implicit_change"}


def _read_jsonl(path: Path, errors: list[str]) -> list[dict[str, Any]]:
    if not path.is_file():
        errors.append(f"missing question file: {path}")
        return []
    rows = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{path}:{line_no}: invalid JSON: {exc.msg}")
            continue
        if not isinstance(value, dict):
            errors.append(f"{path}:{line_no}: question must be an object")
            continue
        rows.append(value)
    return rows


def _norm_split(value: Any) -> str:
    aliases = {"development": "dev", "dev": "dev", "held_out": "test", "heldout": "test", "test": "test"}
    return aliases.get(str(value or "").casefold(), str(value or "").casefold())


def _snapshot_path(root: Path, item: dict[str, Any]) -> Path | None:
    rel = item.get("snapshot_path") or item.get("local_path") or item.get("path")
    if not isinstance(rel, str) or not rel:
        return None
    supplied = Path(rel)
    candidates = [(root / supplied).resolve()]
    if supplied.parts[:2] == ("data", "external_pilot"):
        candidates.append((root.parent.parent / supplied).resolve())
    return next((candidate for candidate in candidates if candidate.is_file()), candidates[0])


def _quote_present(path: Path, quote: Any) -> bool:
    return isinstance(quote, str) and bool(quote) and quote in path.read_text(encoding="utf-8")


def _absence_check_valid(
    item: dict[str, Any], missing_side: str, version_label: str, path: Path,
    errors: list[str], qid: str, evidence_index: int,
) -> bool:
    """Recompute an absence claim from its hash-bound full snapshot."""
    checks = item.get("state_absence_checks")
    matching = [c for c in checks if isinstance(c, dict) and c.get("missing_side") == missing_side] if isinstance(checks, list) else []
    if len(matching) != 1:
        errors.append(f"{qid}.gold_evidence[{evidence_index}]: expected one {missing_side}-side full-snapshot absence check")
        return False
    check = matching[0]
    if check.get("version_label") != version_label:
        errors.append(f"{qid}.gold_evidence[{evidence_index}]: absence check is bound to {check.get('version_label')!r}, expected {version_label!r}")
        return False
    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    if check.get("snapshot_sha256") != actual_hash:
        errors.append(f"{qid}.gold_evidence[{evidence_index}]: absence check snapshot hash does not match {version_label}")
        return False
    if check.get("method") != "casefold_whitespace_collapse_substring_absence":
        errors.append(f"{qid}.gold_evidence[{evidence_index}]: unsupported absence-check method {check.get('method')!r}")
        return False
    needle = check.get("needle")
    if not isinstance(needle, str) or not needle.strip():
        errors.append(f"{qid}.gold_evidence[{evidence_index}]: absence-check needle is empty")
        return False
    normalize = lambda value: " ".join(value.casefold().split())
    if normalize(needle) in normalize(path.read_text(encoding="utf-8")):
        errors.append(f"{qid}.gold_evidence[{evidence_index}]: declared absent text occurs in full {version_label} snapshot")
        return False
    if check.get("check_status") not in {"textually_absent_pending_semantic_review", "verified_textually_absent"}:
        errors.append(f"{qid}.gold_evidence[{evidence_index}]: absence check status is not a recognized pending/verified state")
        return False
    return True


def _version_map(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result = {}
    for version in doc.get("versions", []):
        label = version.get("version_label") or version.get("label") or version.get("version")
        if isinstance(label, str):
            result[label] = version
    return result


def audit_external_pilot(root: Path, original_manifest_path: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    manifest_path = root / "manifest.json"
    provenance_path = root / "provenance.json"
    if not manifest_path.is_file():
        return {"status": "blocked", "errors": [f"manifest not present: {manifest_path}"], "warnings": []}
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"status": "blocked", "errors": [f"manifest cannot be parsed: {exc}"], "warnings": []}

    try:
        original = json.loads(original_manifest_path.read_text(encoding="utf-8"))
        original_repos = {
            str(d.get("source_id") or d.get("repository") or d.get("project"))
            for d in original.get("documents", [])
        }
        original_repos.discard("None")
    except Exception as exc:
        errors.append(f"cannot read original manifest {original_manifest_path}: {exc}")
        original_repos = set()

    if manifest.get("status") not in {"draft", "pending", "pending_review"}:
        errors.append(f"manifest status must remain pending/draft, found {manifest.get('status')!r}")
    docs = manifest.get("documents")
    if not isinstance(docs, list):
        errors.append("manifest.documents must be an array")
        docs = []

    by_repo: dict[str, set[str]] = defaultdict(set)
    doc_map: dict[str, dict[str, Any]] = {}
    repo_splits: dict[str, str] = {}
    version_count = 0
    snapshot_paths: set[Path] = set()

    provenance_sources: dict[str, dict[str, Any]] = {}
    if provenance_path.is_file():
        try:
            provenance_obj = json.loads(provenance_path.read_text(encoding="utf-8"))
            provenance_sources = {
                str(item.get("doc_id")): item
                for item in provenance_obj.get("sources", [])
                if isinstance(item, dict) and item.get("doc_id")
            }
            declared_provenance = provenance_obj.get("repository_splits", {})
            for key, split_key in (("development", "dev"), ("held_out", "test")):
                if sorted(declared_provenance.get(key, [])) != sorted(by_repo[split_key]):
                    # by_repo is filled below; check after the document pass.
                    pass
        except Exception as exc:
            errors.append(f"provenance.json cannot be parsed: {exc}")

    for index, doc in enumerate(docs):
        label = f"documents[{index}]"
        doc_id = doc.get("doc_id")
        repo = doc.get("source_id") or doc.get("repository") or doc.get("project")
        split = _norm_split(doc.get("split"))
        if not isinstance(doc_id, str) or not doc_id:
            errors.append(f"{label}: doc_id is missing")
            continue
        if doc_id in doc_map:
            errors.append(f"duplicate doc_id: {doc_id}")
        doc_map[doc_id] = doc
        pdoc = provenance_sources.get(doc_id)
        if provenance_sources and pdoc is None:
            errors.append(f"{doc_id}: document missing from provenance sources")
        if not isinstance(repo, str) or "/" not in repo:
            errors.append(f"{doc_id}: source_id/repository must be owner/repo, found {repo!r}")
            continue
        by_repo[split].add(repo)
        previous_split = repo_splits.setdefault(repo, split)
        if previous_split != split:
            errors.append(f"repository crosses splits: {repo}: {previous_split} and {split}")
        if repo in original_repos:
            errors.append(f"repository overlaps original corpus: {repo}")
        if pdoc and (pdoc.get("repository") != repo or _norm_split(pdoc.get("split")) != split):
            errors.append(f"{doc_id}: provenance repository/split disagrees with manifest")
        if split not in {"dev", "test"}:
            errors.append(f"{doc_id}: invalid split {split!r}")

        versions = doc.get("versions")
        if not isinstance(versions, list) or len(versions) < 3:
            errors.append(f"{doc_id}: expected at least 3 versions, found {len(versions) if isinstance(versions, list) else 'non-list'}")
            versions = versions if isinstance(versions, list) else []
        version_count += len(versions)
        labels_seen = set()
        dates = []
        for vi, version in enumerate(versions):
            vl = version.get("version_label") or version.get("label") or version.get("version")
            vname = f"{doc_id}.versions[{vi}]"
            if not isinstance(vl, str) or not vl:
                errors.append(f"{vname}: missing version label")
            elif vl in labels_seen:
                errors.append(f"{doc_id}: duplicate version label {vl}")
            labels_seen.add(vl)
            revision = version.get("source_revision") or version.get("commit_sha") or version.get("revision")
            if not isinstance(revision, str) or not SHA_RE.fullmatch(revision):
                errors.append(f"{vname}: revision is not a 40-hex commit SHA: {revision!r}")
            source_url = version.get("source_url") or version.get("url")
            if not isinstance(source_url, str) or urlparse(source_url).scheme != "https":
                errors.append(f"{vname}: source_url must be an HTTPS URL")
            license_name = version.get("license") or doc.get("license")
            license_url = version.get("license_url") or doc.get("license_url")
            if not isinstance(license_name, str) or not license_name.strip():
                errors.append(f"{vname}: license identifier missing")
            if not isinstance(license_url, str) or urlparse(license_url).scheme != "https":
                errors.append(f"{vname}: HTTPS license_url missing")
            valid_from = version.get("valid_from") or version.get("version_date") or version.get("date")
            try:
                dates.append(datetime.fromisoformat(str(valid_from).replace("Z", "+00:00")))
            except Exception:
                errors.append(f"{vname}: valid-from/version date is missing or invalid: {valid_from!r}")
            retrieved = version.get("retrieved_at") or version.get("recorded_at")
            try:
                datetime.fromisoformat(str(retrieved).replace("Z", "+00:00"))
            except Exception:
                errors.append(f"{vname}: retrieved_at/recorded_at is missing or invalid: {retrieved!r}")
            path = _snapshot_path(root, version)
            expected_hash = version.get("sha256") or version.get("content_sha256")
            if path is None:
                errors.append(f"{vname}: local snapshot path missing")
            elif root.resolve() not in path.parents:
                errors.append(f"{vname}: snapshot path escapes dataset root: {path}")
            elif not path.is_file():
                errors.append(f"{vname}: snapshot missing: {path}")
            else:
                actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
                if actual_hash != expected_hash:
                    errors.append(f"{vname}: SHA-256 mismatch for {path}")
                snapshot_paths.add(path)
            if not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
                errors.append(f"{vname}: invalid/missing SHA-256")
        if len(dates) == len(versions) and dates != sorted(dates):
            errors.append(f"{doc_id}: versions are not in ascending valid-time order")
        pversions = {str(v.get("version_label")): v for v in (pdoc or {}).get("versions", [])}
        for version in versions:
            vl = version.get("version_label") or version.get("label") or version.get("version")
            pv = pversions.get(str(vl))
            if pdoc and pv is None:
                errors.append(f"{doc_id}: version {vl!r} missing from provenance")
                continue
            if pv:
                manifest_sha = version.get("sha256") or version.get("content_sha256")
                provenance_sha = pv.get("snapshot_sha256") or pv.get("sha256")
                manifest_rev = version.get("source_revision") or version.get("commit_sha") or version.get("revision")
                provenance_rev = pv.get("commit_sha") or pv.get("source_revision")
                if manifest_sha != provenance_sha:
                    errors.append(f"{doc_id} {vl}: manifest/provenance snapshot hashes disagree")
                if manifest_rev != provenance_rev:
                    errors.append(f"{doc_id} {vl}: manifest/provenance commit SHAs disagree")

    if len(repo_splits) != 6:
        errors.append(f"expected 6 distinct external repositories, found {len(repo_splits)}")
    if len(by_repo["dev"]) != 3 or len(by_repo["test"]) != 3:
        errors.append(f"expected 3 repos in each split, found dev={len(by_repo['dev'])}, test={len(by_repo['test'])}")
    declared_splits = manifest.get("splits", {})
    for key, split_key in (("development", "dev"), ("held_out", "test")):
        declared = {_norm_split(repo) for repo in declared_splits.get(key, []) if isinstance(repo, str)}
        if declared and declared != by_repo[split_key]:
            errors.append(f"manifest.splits.{key} disagrees with document split assignments")
    if provenance_path.is_file():
        try:
            declared_provenance = json.loads(provenance_path.read_text(encoding="utf-8")).get("repository_splits", {})
            for key, split_key in (("development", "dev"), ("held_out", "test")):
                if sorted(declared_provenance.get(key, [])) != sorted(by_repo[split_key]):
                    errors.append(f"provenance repository_splits.{key} disagrees with manifest")
        except Exception:
            pass

    question_counts: Counter[str] = Counter()
    category_counts: dict[str, Counter[str]] = {"dev": Counter(), "test": Counter()}
    questions_seen: set[str] = set()
    quote_checks = 0
    for split_name, filename, expected_split in (
        ("dev", "questions.dev.jsonl", "dev"),
        ("test", "questions.test.jsonl", "test"),
    ):
        path = root / filename
        questions = _read_jsonl(path, errors)
        for qi, q in enumerate(questions):
            qid = q.get("query_id") or q.get("question_id")
            if not isinstance(qid, str) or not qid:
                errors.append(f"{filename}[{qi}]: missing question ID")
                continue
            if qid in questions_seen:
                errors.append(f"duplicate question ID across splits: {qid}")
            questions_seen.add(qid)
            qsplit = _norm_split(q.get("split") or q.get("data_split") or expected_split)
            if qsplit != expected_split:
                errors.append(f"{qid}: question split {qsplit!r} conflicts with file {filename}")
            doc_id = q.get("document_id") or q.get("doc_id")
            doc = doc_map.get(doc_id)
            if not doc:
                errors.append(f"{qid}: document_id {doc_id!r} missing from manifest")
                continue
            if _norm_split(doc.get("split")) != expected_split:
                errors.append(f"{qid}: question is in {expected_split}, document {doc_id} is in {_norm_split(doc.get('split'))}")
            category = q.get("category")
            if category not in REQUIRED_CATEGORIES:
                errors.append(f"{qid}: unexpected question category {category!r}")
            else:
                category_counts[expected_split][category] += 1
            question_counts[expected_split] += 1
            if q.get("status") not in {"draft", "pending", "pending_review"}:
                errors.append(f"{qid}: status is not pending/draft: {q.get('status')!r}")
            if q.get("annotation_status") not in {"pending_independent_review", "pending", "draft"}:
                errors.append(f"{qid}: annotation_status is not pending: {q.get('annotation_status')!r}")
            versions = _version_map(doc)
            gold = q.get("gold_evidence", [])
            if not isinstance(gold, list) or not gold:
                errors.append(f"{qid}: no gold evidence annotation")
                continue
            for gi, item in enumerate(gold):
                kind = item.get("evidence_type")
                if kind == "chunk":
                    vl = item.get("version_label")
                    ver = versions.get(vl)
                    spath = _snapshot_path(root, ver) if ver else None
                    quote = item.get("quote")
                    if spath is None or not spath.is_file() or not _quote_present(spath, quote):
                        errors.append(f"{qid}.gold_evidence[{gi}]: exact chunk quote missing from version {vl!r}")
                    else:
                        quote_checks += 1
                elif kind == "delta":
                    from_label = item.get("from_version_label")
                    to_label = item.get("to_version_label")
                    old_ver = versions.get(from_label)
                    new_ver = versions.get(to_label)
                    old_path = _snapshot_path(root, old_ver) if old_ver else None
                    new_path = _snapshot_path(root, new_ver) if new_ver else None
                    old_quote = item.get("old_quote")
                    new_quote = item.get("new_quote")
                    ctype = str(item.get("change_type") or "").upper()
                    if old_path is None or new_path is None:
                        errors.append(f"{qid}.gold_evidence[{gi}]: delta source versions not found")
                        continue
                    if ctype not in {"ADDED", "REMOVED", "MODIFIED"}:
                        errors.append(f"{qid}.gold_evidence[{gi}]: invalid change_type {ctype!r}")
                    if old_quote:
                        if not old_path.is_file() or not _quote_present(old_path, old_quote):
                            errors.append(f"{qid}.gold_evidence[{gi}]: old quote absent from {from_label}")
                        else:
                            quote_checks += 1
                    elif ctype != "ADDED":
                        errors.append(f"{qid}.gold_evidence[{gi}]: empty old quote without ADDED type")
                    else:
                        _absence_check_valid(item, "old", from_label, old_path, errors, qid, gi)
                    if new_quote:
                        if not new_path.is_file() or not _quote_present(new_path, new_quote):
                            errors.append(f"{qid}.gold_evidence[{gi}]: new quote absent from {to_label}")
                        else:
                            quote_checks += 1
                    elif ctype != "REMOVED":
                        errors.append(f"{qid}.gold_evidence[{gi}]: empty new quote without REMOVED type")
                    else:
                        _absence_check_valid(item, "new", to_label, new_path, errors, qid, gi)
                    if ctype == "ADDED" and old_quote:
                        warnings.append(f"{qid}: ADDED delta has an old quote; inspect annotation")
                    if ctype == "REMOVED" and new_quote:
                        warnings.append(f"{qid}: REMOVED delta has a new quote; inspect annotation")
                else:
                    errors.append(f"{qid}.gold_evidence[{gi}]: unsupported evidence_type {kind!r}")

            if category in {"current", "historical"}:
                target = q.get("target_version_label")
                if target not in versions:
                    errors.append(f"{qid}: target version {target!r} is not in document")
            elif category == "implicit_change":
                if not any(x.get("evidence_type") == "delta" for x in gold):
                    errors.append(f"{qid}: implicit_change lacks delta evidence")
                if not any(
                    x.get("evidence_type") == "delta"
                    and ((x.get("old_quote") and x.get("new_quote"))
                         or (str(x.get("change_type", "")).upper() == "ADDED"
                             and any(c.get("missing_side") == "old" for c in x.get("state_absence_checks", []) if isinstance(c, dict)))
                         or (str(x.get("change_type", "")).upper() == "REMOVED"
                             and any(c.get("missing_side") == "new" for c in x.get("state_absence_checks", []) if isinstance(c, dict))))
                    for x in gold
                ):
                    warnings.append(f"{qid}: implicit change has no gold delta with both nonempty state quotes; check add/remove absence proof")

    for split in ("dev", "test"):
        if not question_counts[split]:
            errors.append(f"no questions in {split} split")
        missing_categories = REQUIRED_CATEGORIES - set(category_counts[split])
        if missing_categories:
            errors.append(f"{split}: missing categories {sorted(missing_categories)}")

    if not provenance_path.is_file():
        errors.append(f"missing provenance file: {provenance_path}")
    else:
        try:
            provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
            status = provenance.get("status") or provenance.get("annotation_status")
            if status not in {"draft", "pending", "pending_review", "pending_independent_review"}:
                errors.append(f"provenance annotation status must remain pending, found {status!r}")
        except Exception as exc:
            errors.append(f"provenance.json cannot be parsed: {exc}")

    return {
        "status": "pass" if not errors else "fail",
        "errors": errors,
        "warnings": warnings,
        "repository_splits": {key: sorted(value) for key, value in sorted(by_repo.items())},
        "question_counts": dict(question_counts),
        "category_counts": {key: dict(value) for key, value in category_counts.items()},
        "document_count": len(doc_map),
        "version_count": version_count,
        "snapshot_count_checked": len(snapshot_paths),
        "exact_quote_checks": quote_checks,
        "original_repository_overlap": sorted(set(repo_splits) & original_repos),
        "upstream_identity_network_review": "not performed by this local structural/hash audit",
        "annotation_semantic_review": "pending independent human review",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("data/external_pilot"))
    parser.add_argument("--original-manifest", type=Path, default=Path("data/smoke_test/corpus/manifest.json"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = audit_external_pilot(args.root, args.original_manifest)
    rendered = json.dumps(result, indent=2)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    raise SystemExit(0 if result["status"] == "pass" else 1)


if __name__ == "__main__":
    main()
