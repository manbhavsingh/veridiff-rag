"""B1/B2/B3 adapters using the repository's existing SQLite implementations."""

from __future__ import annotations

import re
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.db.sqlite_store import SQLiteStore
from app.ingestion.chunker import chunk_text
from app.ingestion.parser import parse_document
from app.retrieval.fts import FTS5Retriever
from app.veridiff.engine import VeriDiffEngine

from experiments.smoke_test.dataset import DatasetBundle


def _utc_iso(value: str) -> str:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamps must include an explicit timezone")
    return parsed.astimezone(timezone.utc).isoformat()


def version_intervals(bundle: DatasetBundle) -> dict[tuple[str, str], tuple[str, str | None]]:
    intervals: dict[tuple[str, str], tuple[str, str | None]] = {}
    for doc in bundle.manifest["documents"]:
        versions = sorted(doc["versions"], key=lambda item: _utc_iso(item["valid_from"]))
        for index, version in enumerate(versions):
            end = _utc_iso(versions[index + 1]["valid_from"]) if index + 1 < len(versions) else None
            intervals[(doc["doc_id"], version["version_label"])] = (
                _utc_iso(version["valid_from"]), end
            )
    return intervals


def _db_stats(
    db_path: Path, baseline: str, elapsed: float, logical_documents: int
) -> dict[str, Any]:
    connection = sqlite3.connect(db_path)
    try:
        if baseline == "b1":
            document_count = connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            counts = {
                "documents": document_count,
                "versions": document_count,
                "chunks": connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0],
                "deltas": 0,
            }
        else:
            counts = {
                "documents": connection.execute("SELECT COUNT(*) FROM vd_documents").fetchone()[0],
                "versions": connection.execute("SELECT COUNT(*) FROM vd_doc_versions").fetchone()[0],
                "chunks": connection.execute("SELECT COUNT(*) FROM vd_chunks").fetchone()[0],
                "deltas": connection.execute("SELECT COUNT(*) FROM vd_delta_units").fetchone()[0],
            }
    finally:
        connection.close()
    return {
        **counts,
        "logical_documents": logical_documents,
        "indexed_snapshots": counts["versions"] if baseline == "b1" else counts["versions"],
        "indexing_seconds": elapsed,
        "database_size_bytes": db_path.stat().st_size if db_path.exists() else 0,
    }


def build_b1_index(
    bundle: DatasetBundle,
    db_path: Path,
    *,
    chunk_size: int = 1000,
    chunk_overlap: int = 150,
) -> dict[str, Any]:
    """Index each revision as a unique legacy document snapshot.

    The manifest requires a distinct snapshot_path per revision because the
    legacy store replaces content when source_path is reused.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    store = SQLiteStore(db_path)
    started = time.perf_counter()
    for doc in bundle.manifest["documents"]:
        for version in doc["versions"]:
            parsed = parse_document(bundle.repo_root / version["snapshot_path"])
            chunks = chunk_text(
                parsed.text,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                page_spans=parsed.page_spans,
            )
            store.save_document(
                parsed,
                chunks,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )
    elapsed = time.perf_counter() - started
    return _db_stats(db_path, "b1", elapsed, len(bundle.manifest["documents"]))


def build_b2_index(bundle: DatasetBundle, db_path: Path) -> dict[str, Any]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = VeriDiffEngine(db_path)
    started = time.perf_counter()
    for doc in bundle.manifest["documents"]:
        for version in sorted(doc["versions"], key=lambda item: _utc_iso(item["valid_from"])):
            engine.ingest_file(
                bundle.repo_root / version["snapshot_path"],
                valid_from=version["valid_from"],
                version_label=version["version_label"],
                source_id=doc["source_id"],
                canonical_uri=doc["canonical_uri"],
            )
    elapsed = time.perf_counter() - started
    return _db_stats(db_path, "b2", elapsed, len(bundle.manifest["documents"]))


def _b1_map(bundle: DatasetBundle) -> dict[str, dict[str, str]]:
    mapping: dict[str, dict[str, str]] = {}
    for doc in bundle.manifest["documents"]:
        for version in doc["versions"]:
            parsed_path = str((bundle.repo_root / version["snapshot_path"]).resolve())
            mapping[parsed_path] = {
                "document_id": doc["doc_id"],
                "version_label": version["version_label"],
            }
    return mapping


def _veridiff_maps(
    bundle: DatasetBundle, engine: VeriDiffEngine
) -> tuple[dict[str, str], dict[tuple[str, str], str]]:
    documents: dict[str, str] = {}
    version_labels: dict[tuple[str, str], str] = {}
    for doc in bundle.manifest["documents"]:
        for version in doc["versions"]:
            result = engine.version_at(
                doc["canonical_uri"], as_of=version["valid_from"]
            )
            if result is None:
                continue
            documents[result["doc_id"]] = doc["doc_id"]
            version_labels[(result["doc_id"], result["version_id"])] = version["version_label"]
    return documents, version_labels


def _normalise_query(query: str) -> str:
    """Use the intersection tokenizer shared by the legacy and VeriDiff FTS APIs."""
    return " ".join(re.findall(r"[A-Za-z0-9_]+", query))


class B1Adapter:
    def __init__(self, bundle: DatasetBundle, db_path: Path) -> None:
        self.mapping = _b1_map(bundle)
        self.retriever = FTS5Retriever(SQLiteStore(db_path))

    def search(self, question: dict[str, Any], *, top_k: int = 5) -> list[dict[str, Any]]:
        query = _normalise_query(question["question"])
        if not query:
            return []
        hits = self.retriever.search(query, top_k=top_k)
        results = []
        for rank, hit in enumerate(hits, start=1):
            source = self.mapping.get(str(Path(hit.source_path).resolve()), {})
            results.append({
                "result_id": hit.chunk_id,
                "evidence_type": "chunk",
                "document_id": source.get("document_id"),
                "version_label": source.get("version_label"),
                "section_path": None,
                "text": hit.text,
                "rank": rank,
                "bm25_score": hit.score,
            })
        return results


class B2Adapter:
    def __init__(self, bundle: DatasetBundle, db_path: Path) -> None:
        self.engine = VeriDiffEngine(db_path)
        self.documents, self.labels = _veridiff_maps(bundle, self.engine)

    def search_chunks(self, question: dict[str, Any], *, top_k: int = 5) -> list[dict[str, Any]]:
        query = _normalise_query(question["question"])
        if not query:
            return []
        hits = self.engine.search_chunks(
            query,
            as_of=question["target_valid_time"],
            recorded_as_of=question.get("recorded_as_of"),
            limit=top_k,
        )
        results = []
        for rank, hit in enumerate(hits, start=1):
            key = (hit["doc_id"], hit["version_id"])
            results.append({
                "result_id": hit["chunk_id"],
                "evidence_type": "chunk",
                "doc_id": hit["doc_id"],
                "version_id": hit["version_id"],
                "document_id": self.documents.get(hit["doc_id"]),
                "version_label": self.labels.get(key),
                "section_path": hit["section_path"],
                "text": hit["text"],
                "rank": rank,
                "bm25_score": hit.get("rank"),
            })
        return results

    def search_b3(
        self,
        question: dict[str, Any],
        *,
        top_k: int = 5,
        rrf_k: int = 60,
    ) -> list[dict[str, Any]]:
        """For change questions, fuse chunk and delta rankings with RRF.

        Current and historical questions use the B2 chunk path only. Raw BM25
        scores from the chunk and delta indexes are never compared directly.
        """
        chunk_hits = self.search_chunks(question, top_k=top_k)
        if question.get("category") != "implicit_change":
            return chunk_hits
        query = _normalise_query(question["question"])
        if not query:
            return chunk_hits
        delta_hits = self.engine.search_changes(
            query,
            as_of=question["target_valid_time"],
            recorded_as_of=question.get("recorded_as_of"),
            limit=top_k,
            active_version_only=True,
        )
        candidates: list[dict[str, Any]] = []
        for rank, hit in enumerate(chunk_hits, start=1):
            candidates.append({
                **hit,
                "source_rank": rank,
                "rrf_score": 1.0 / (rrf_k + rank),
                "retrieval_channel": "version_chunks",
            })
        for rank, hit in enumerate(delta_hits, start=1):
            candidates.append({
                "result_id": hit["delta_id"],
                "delta_id": hit["delta_id"],
                "evidence_type": "delta",
                "doc_id": hit["doc_id"],
                "from_version_id": hit["from_version_id"],
                "to_version_id": hit["to_version_id"],
                "document_id": self.documents.get(hit["doc_id"]),
                "from_version_label": self.labels.get((hit["doc_id"], hit["from_version_id"])),
                "to_version_label": self.labels.get((hit["doc_id"], hit["to_version_id"])),
                "change_type": hit["change_type"],
                "section_path": hit["section_path"],
                "old_text": hit.get("old_text", ""),
                "new_text": hit.get("new_text", ""),
                "diff_text": hit["diff_text"],
                "text": hit["diff_text"],
                "effective_at": hit.get("effective_at"),
                "source_rank": rank,
                "rrf_score": 1.0 / (rrf_k + rank),
                "retrieval_channel": "materialized_deltas",
            })
        candidates.sort(
            key=lambda item: (-item["rrf_score"], item["evidence_type"], item["result_id"])
        )
        for rank, item in enumerate(candidates[:top_k], start=1):
            item["rank"] = rank
        return candidates[:top_k]


def retrieve_b1(
    bundle: DatasetBundle,
    db_path: Path,
    question: dict[str, Any],
    *,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    return B1Adapter(bundle, db_path).search(question, top_k=top_k)


def retrieve_b2(
    bundle: DatasetBundle,
    db_path: Path,
    question: dict[str, Any],
    *,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    return B2Adapter(bundle, db_path).search_chunks(question, top_k=top_k)


def retrieve_b3(
    bundle: DatasetBundle,
    db_path: Path,
    question: dict[str, Any],
    *,
    top_k: int = 5,
    rrf_k: int = 60,
) -> list[dict[str, Any]]:
    return B2Adapter(bundle, db_path).search_b3(question, top_k=top_k, rrf_k=rrf_k)
