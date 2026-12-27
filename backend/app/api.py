"""FastAPI web demo backend for VeriDiff-RAG with optional Gemini API Q&A."""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from app.veridiff.diff import diff_documents
from app.veridiff.engine import VeriDiffEngine
from experiments.answering.prompts import validate_prompt_output_detailed
from experiments.answering.reconstruction import (
    EvidenceTransition,
    SnapshotAbsenceVerifier,
    format_transitions_concise,
    reconstruct_from_chunk_hit,
    reconstruct_from_delta_hit,
)
from experiments.smoke_test.baselines import B2Adapter, build_b2_index
from experiments.smoke_test.dataset import DatasetBundle

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
MANIFEST_PATH = REPO_ROOT / "data" / "external_pilot" / "manifest.json"
DEFAULT_GEMINI_MODEL = "gemini-3-flash-preview"

app = FastAPI(
    title="VeriDiff-RAG API",
    description="Deterministic diff-indexed bitemporal RAG with optional Gemini API structured Q&A.",
    version="1.0.0",
)


def _utc(ts: str) -> str:
    parsed = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds")


class _RuntimeState:
    def __init__(self) -> None:
        self.ready = False
        self._lock = threading.Lock()
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="veridiff_web_"))
        self.db_path = self.tmp_dir / "veridiff_pilot.sqlite"
        self.manifest: dict[str, Any] = {}
        self.docs_by_id: dict[str, dict[str, Any]] = {}
        self.intervals: dict[str, list[tuple[str, str | None, str]]] = {}
        self.index_stats: dict[str, Any] = {}
        self.adapter: B2Adapter | None = None
        self.engine: VeriDiffEngine | None = None
        self.verifier: SnapshotAbsenceVerifier | None = None

    def ensure_loaded(self) -> None:
        if self.ready:
            return
        with self._lock:
            if self.ready:
                return
            self._load_locked()

    def _load_locked(self) -> None:
        if not MANIFEST_PATH.is_file():
            raise RuntimeError(f"Corpus manifest not found at {MANIFEST_PATH}")
        raw_manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        bundle = DatasetBundle(
            manifest_path=MANIFEST_PATH,
            questions_path=REPO_ROOT / "data" / "external_pilot" / "questions.dev.jsonl",
            repo_root=REPO_ROOT,
            manifest=raw_manifest,
            questions=(),
        )
        self.manifest = raw_manifest
        self.index_stats = build_b2_index(bundle, self.db_path)
        self.adapter = B2Adapter(bundle, self.db_path)
        self.engine = self.adapter.engine
        self.verifier = SnapshotAbsenceVerifier(self.engine.store)

        for doc in raw_manifest["documents"]:
            self.docs_by_id[doc["doc_id"]] = doc
            sv = sorted(doc["versions"], key=lambda v: _utc(v["valid_from"]))
            spans: list[tuple[str, str | None, str]] = []
            for idx, ver in enumerate(sv):
                end = _utc(sv[idx + 1]["valid_from"]) if idx + 1 < len(sv) else None
                spans.append((_utc(ver["valid_from"]), end, ver["version_label"]))
            self.intervals[doc["doc_id"]] = spans
        self.ready = True

    def label_at(self, doc_id: str | None, ts_iso: str, fallback: str) -> str:
        if not doc_id:
            return fallback
        t = _utc(ts_iso)
        for start, end, label in self.intervals.get(doc_id, []):
            if start <= t and (end is None or t < end):
                return label
        return fallback

    def _refresh_stats_locked(self) -> None:
        assert self.engine is not None
        conn = self.engine.store._connect()
        try:
            docs = conn.execute("SELECT COUNT(*) FROM vd_documents").fetchone()[0]
            vers = conn.execute("SELECT COUNT(*) FROM vd_doc_versions").fetchone()[0]
            chunks = conn.execute("SELECT COUNT(*) FROM vd_chunks").fetchone()[0]
            deltas = conn.execute("SELECT COUNT(*) FROM vd_delta_units").fetchone()[0]
        finally:
            conn.close()
        self.index_stats = {
            **self.index_stats,
            "documents": docs,
            "versions": vers,
            "chunks": chunks,
            "deltas": deltas,
            "logical_documents": docs,
            "indexed_snapshots": vers,
        }

    def ingest_user_document(self, req: IngestDocumentRequest) -> dict[str, Any]:
        self.ensure_loaded()
        with self._lock:
            assert self.engine is not None and self.adapter is not None
            doc_id = req.doc_id.strip()
            existing = self.docs_by_id.get(doc_id)
            canonical_uri = (
                existing["canonical_uri"]
                if existing is not None
                else f"user://upload/{doc_id}"
            )
            valid_from = _utc(req.valid_from) if req.valid_from else datetime.now(timezone.utc).isoformat(timespec="microseconds")
            result = self.engine.ingest(
                canonical_uri,
                req.content,
                valid_from=valid_from,
                version_label=req.version_label.strip(),
                source_id=req.source_id.strip() or "user_upload",
            )
            store_doc_id = result["doc_id"]
            version_id = result["version_id"]
            self.adapter.documents[store_doc_id] = doc_id
            self.adapter.labels[(store_doc_id, version_id)] = result["version_label"]

            if existing is None:
                title = (req.title or doc_id).strip()
                project = (req.project or title).strip()
                doc_entry: dict[str, Any] = {
                    "doc_id": doc_id,
                    "project": project,
                    "title": title,
                    "source_id": req.source_id.strip() or "user_upload",
                    "canonical_uri": canonical_uri,
                    "split": "user",
                    "versions": [
                        {"version_label": result["version_label"], "valid_from": valid_from}
                    ],
                }
                self.manifest.setdefault("documents", []).append(doc_entry)
                self.docs_by_id[doc_id] = doc_entry
            elif result.get("changed"):
                existing["versions"].append(
                    {"version_label": result["version_label"], "valid_from": valid_from}
                )
                doc_entry = existing
            else:
                doc_entry = existing

            sv = sorted(doc_entry["versions"], key=lambda v: _utc(v["valid_from"]))
            spans: list[tuple[str, str | None, str]] = []
            for idx, ver in enumerate(sv):
                end = _utc(sv[idx + 1]["valid_from"]) if idx + 1 < len(sv) else None
                spans.append((_utc(ver["valid_from"]), end, ver["version_label"]))
            self.intervals[doc_id] = spans
            self._refresh_stats_locked()
            return {
                **result,
                "external_doc_id": doc_id,
                "canonical_uri": canonical_uri,
                "valid_from": valid_from,
                "index_stats": self.index_stats,
            }


STATE = _RuntimeState()


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)
    category: Literal["current", "historical", "implicit_change"] = "current"
    doc_id: str | None = None
    as_of: str | None = None
    top_k: int = Field(default=5, ge=1, le=8)
    use_llm: bool = True


class DiffSandboxRequest(BaseModel):
    old_text: str = Field(..., min_length=1, max_length=50_000)
    new_text: str = Field(..., min_length=1, max_length=50_000)


class IngestDocumentRequest(BaseModel):
    doc_id: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")
    title: str | None = Field(default=None, max_length=200)
    project: str | None = Field(default=None, max_length=100)
    version_label: str = Field(..., min_length=1, max_length=60)
    valid_from: str | None = Field(default=None, max_length=64)
    content: str = Field(..., min_length=1, max_length=200_000)
    source_id: str = Field(default="user_upload", max_length=80)


def _clip(text: str | None, max_chars: int = 4500) -> str:
    t = str(text or "").strip()
    return t if len(t) <= max_chars else t[:max_chars] + " ..."


def _build_v12_prompt(question: str, category: str, evidence_text: str) -> tuple[str, str]:
    if category == "current":
        rule = (
            'Set "change": null and "before": null. Put ONE concise sentence answering '
            'the question in "after". Set "effective_version" to the exact version label '
            "from the cited evidence."
        )
        ex = '{"change": null, "before": null, "after": "The option defaults to true.", "effective_version": "2.0", "evidence_ids": ["e1"]}'
    elif category == "historical":
        rule = (
            'Set "change": null and "before": null. Put ONE concise sentence answering '
            'the historical question in "after". Set "effective_version" to the exact '
            "version label from the cited evidence."
        )
        ex = '{"change": null, "before": null, "after": "The option defaulted to false.", "effective_version": "1.0", "evidence_ids": ["e1"]}'
    else:
        rule = (
            'Put ONE concise sentence naming the exact API, behavior, or text that changed '
            'in "change". Put concise source-grounded states in "before" and "after" '
            '(use null only if verified absent). Set "effective_version" to the exact '
            "destination version label."
        )
        ex = '{"change": "The default changed from false to true.", "before": "default=false", "after": "default=true", "effective_version": "2.0", "evidence_ids": ["e2"]}'

    system = (
        "You are a precise documentation QA assistant. Answer ONLY from the supplied "
        "versioned evidence. Read the entire relevant section carefully, including "
        "deprecation notes and exact code arguments. Set effective_version to ONLY the "
        "bare version tag from the cited evidence header (e.g., '5.2' or 'v2.0.0'); never "
        "include the word 'Version'. Output a single valid JSON object with exactly these "
        "keys: change, before, after, effective_version, evidence_ids. No markdown, no extra text."
    )
    user = f"{rule}\nExample format (illustrative only): {ex}\n\nQUESTION: {question}\n\nEVIDENCE:\n{evidence_text}\n\nJSON:"
    return system, user


def _norm_ver_tag(label: str) -> str:
    s = str(label or "").strip().casefold()
    s = re.sub(r"^(?:version|ver)\s+", "", s).strip()
    return s.lstrip("v")


def _canonicalize_effective_version(raw_output: str, transitions: list[EvidenceTransition]) -> str:
    """Normalize harmless 'Version 5.2' / 'v5.2' formatting to the exact cited label.

    Only rewrites when the stripped version matches an actual cited evidence item's
    `to_version_label` — never accepts or invents an unsupported version.
    """
    try:
        obj = json.loads(raw_output)
    except json.JSONDecodeError:
        return raw_output
    if not isinstance(obj, dict):
        return raw_output
    ver = obj.get("effective_version")
    eids = obj.get("evidence_ids")
    if not isinstance(ver, str) or not isinstance(eids, list):
        return raw_output
    by_id = {t.evidence_id: t.to_version_label for t in transitions}
    cited_labels = [by_id[i] for i in eids if isinstance(i, str) and i in by_id]
    if ver in cited_labels:
        return raw_output
    norm_pred = _norm_ver_tag(ver)
    matches = [lbl for lbl in cited_labels if _norm_ver_tag(lbl) == norm_pred]
    if matches:
        obj["effective_version"] = matches[0]
        return json.dumps(obj, ensure_ascii=False)
    return raw_output


def _call_gemini(system_prompt: str, user_prompt: str) -> tuple[str, str]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set.")
    requested = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    candidates_models = [requested]
    for fallback in ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-3-flash-preview", "gemini-3-pro-preview"):
        if fallback not in candidates_models:
            candidates_models.append(fallback)

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 2048,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    encoded = json.dumps(payload).encode("utf-8")

    last_err: Exception | None = None
    data: dict[str, Any] | None = None
    used_model = requested
    for model in candidates_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        req = urllib.request.Request(
            url,
            data=encoded,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                used_model = model
                break
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (404, 400):
                continue
            raise

    if data is None:
        if last_err is not None:
            raise last_err
        raise RuntimeError("No compatible Gemini model responded.")

    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini returned no candidates.")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```\s*$", "", text)
    return text, used_model


@app.get("/", response_class=HTMLResponse)
def serve_home() -> FileResponse:
    index_file = STATIC_DIR / "index.html"
    if not index_file.is_file():
        raise HTTPException(status_code=500, detail="Frontend index.html missing.")
    return FileResponse(index_file)


@app.get("/api/health")
def health() -> dict[str, Any]:
    STATE.ensure_loaded()
    return {
        "status": "ok",
        "index_stats": STATE.index_stats,
        "llm_enabled": bool(os.environ.get("GEMINI_API_KEY", "").strip()),
        "llm_provider": "gemini",
        "llm_model": os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
    }


@app.get("/api/documents")
def list_documents() -> dict[str, Any]:
    STATE.ensure_loaded()
    docs = []
    for doc in STATE.manifest.get("documents", []):
        docs.append({
            "doc_id": doc["doc_id"],
            "project": doc["project"],
            "title": doc["title"],
            "source_id": doc["source_id"],
            "split": doc.get("split", "unknown"),
            "versions": [
                {"version_label": v["version_label"], "valid_from": v["valid_from"]}
                for v in doc["versions"]
            ],
        })
    return {"documents": docs}


@app.post("/api/documents")
def ingest_document(req: IngestDocumentRequest) -> dict[str, Any]:
    try:
        return STATE.ingest_user_document(req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/diff")
def get_document_diffs(
    doc_id: str = Query(..., description="Document ID from /api/documents"),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    STATE.ensure_loaded()
    assert STATE.engine is not None
    doc = STATE.docs_by_id.get(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Unknown doc_id: {doc_id}")
    conn = STATE.engine.store._connect()
    try:
        rows = conn.execute(
            """SELECT d.delta_id, d.section_path, d.change_type, d.old_text, d.new_text,
                      d.effective_at, fv.version_label AS from_version, tv.version_label AS to_version
               FROM vd_delta_units AS d
               JOIN vd_documents AS doc ON doc.doc_id = d.doc_id
               JOIN vd_doc_versions AS fv ON fv.version_id = d.from_version_id
               JOIN vd_doc_versions AS tv ON tv.version_id = d.to_version_id
               WHERE doc.canonical_uri = ?
               ORDER BY d.effective_at DESC
               LIMIT ?""",
            (doc["canonical_uri"], limit),
        ).fetchall()
    finally:
        conn.close()
    return {
        "doc_id": doc_id,
        "project": doc["project"],
        "count": len(rows),
        "deltas": [dict(r) for r in rows],
    }


@app.post("/api/diff/sandbox")
def diff_sandbox(req: DiffSandboxRequest) -> dict[str, Any]:
    deltas = diff_documents(req.old_text, req.new_text)
    return {
        "count": len(deltas),
        "deltas": [
            {
                "change_type": d.change_type.value,
                "section_path": d.section_path,
                "old_text": d.old_text,
                "new_text": d.new_text,
                "old_start": d.old_start,
                "old_end": d.old_end,
                "new_start": d.new_start,
                "new_end": d.new_end,
            }
            for d in deltas
        ],
    }


@app.post("/api/query")
def query_veridiff(req: QueryRequest) -> dict[str, Any]:
    STATE.ensure_loaded()
    assert STATE.adapter is not None and STATE.verifier is not None

    started = time.perf_counter()
    target_doc = STATE.docs_by_id.get(req.doc_id) if req.doc_id else None
    if req.doc_id and target_doc is None:
        raise HTTPException(status_code=404, detail=f"Unknown doc_id: {req.doc_id}")

    if req.as_of:
        target_time = req.as_of
    elif target_doc is not None:
        target_time = max(target_doc["versions"], key=lambda v: _utc(v["valid_from"]))["valid_from"]
    else:
        all_times = [
            _utc(v["valid_from"])
            for d in STATE.manifest.get("documents", [])
            for v in d.get("versions", [])
        ]
        target_time = max(all_times) if all_times else datetime.now(timezone.utc).isoformat(timespec="microseconds")

    q_dict: dict[str, Any] = {
        "query_id": "web_query",
        "category": req.category,
        "question": req.question,
        "target_valid_time": target_time,
    }
    hits = STATE.adapter.search_b3(q_dict, top_k=req.top_k, rrf_k=60)
    if req.doc_id:
        doc_hits = [h for h in hits if h.get("document_id") == req.doc_id]
        if doc_hits:
            hits = doc_hits

    transitions: list[EvidenceTransition] = []
    evidence_cards: list[dict[str, Any]] = []
    for idx, h in enumerate(hits, start=1):
        eid = f"e{idx}"
        if h.get("evidence_type") == "delta":
            t = reconstruct_from_delta_hit(h, evidence_id=eid, absence_verifier=STATE.verifier)
        else:
            resolved_label = STATE.label_at(h.get("document_id"), target_time, str(h.get("version_label") or "unknown"))
            t = reconstruct_from_chunk_hit({**h, "version_label": resolved_label}, evidence_id=eid)
        transitions.append(t)
        evidence_cards.append({
            "evidence_id": t.evidence_id,
            "evidence_type": h.get("evidence_type"),
            "document_id": h.get("document_id"),
            "section_path": h.get("section_path"),
            "change_type": t.change_type,
            "from_version_label": t.from_version_label,
            "to_version_label": t.to_version_label,
            "before_status": t.before.status,
            "before_text": _clip(t.before.text, 1200) if t.before.text else None,
            "after_status": t.after.status,
            "after_text": _clip(t.after.text, 1200) if t.after.text else None,
            "retrieval_channel": t.retrieval_channel,
        })

    # Build concise evidence text for V12 prompt
    clipped_transitions = []
    for t in transitions:
        clipped_transitions.append(t)
    ev_text = _clip(format_transitions_concise(clipped_transitions), 16_000)
    sys_prompt, user_prompt = _build_v12_prompt(req.question, req.category, ev_text)

    retrieval_ms = round((time.perf_counter() - started) * 1000.0, 2)

    answer_obj: dict[str, Any] | None = None
    validation: dict[str, Any] | None = None
    llm_status = "skipped_by_user"
    llm_model: str | None = None
    raw_output: str | None = None
    llm_ms: float | None = None

    if req.use_llm:
        if not os.environ.get("GEMINI_API_KEY", "").strip():
            llm_status = "disabled_no_api_key"
        elif not transitions:
            llm_status = "no_evidence_retrieved"
        else:
            t_llm = time.perf_counter()
            try:
                raw_output, llm_model = _call_gemini(sys_prompt, user_prompt)
                llm_ms = round((time.perf_counter() - t_llm) * 1000.0, 1)
                raw_output = _canonicalize_effective_version(raw_output, transitions)
                validation = validate_prompt_output_detailed(raw_output, transitions, category=req.category)
                if validation["valid"]:
                    answer_obj = validation["value"]
                    llm_status = "ok"
                else:
                    try:
                        answer_obj = json.loads(raw_output)
                    except json.JSONDecodeError:
                        answer_obj = None
                    llm_status = f"validation_failed:{validation['status']}"
            except urllib.error.HTTPError as exc:
                llm_status = f"gemini_http_error:{exc.code}"
            except Exception as exc:
                llm_status = f"gemini_error:{type(exc).__name__}"

    return {
        "question": req.question,
        "category": req.category,
        "target_valid_time": target_time,
        "retrieval_ms": retrieval_ms,
        "llm_ms": llm_ms,
        "llm_status": llm_status,
        "llm_model": llm_model,
        "answer": answer_obj,
        "validation": validation,
        "raw_output": raw_output,
        "evidence": evidence_cards,
    }
