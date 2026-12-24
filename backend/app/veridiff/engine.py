"""High-level local-first VeriDiff ingestion facade."""

from pathlib import Path
from typing import Any

from app.ingestion.parser import parse_document
from app.veridiff.store import VeriDiffStore, _normalize_timestamp


class VeriDiffEngine:
    """Expose a small API for ingesting and querying versioned documents."""

    def __init__(self, database_path: str | Path = "data/memory_engine.db") -> None:
        self.store = VeriDiffStore(database_path)

    def ingest(
        self,
        doc_uri: str,
        content: str,
        valid_from: str,
        version_label: str | None = None,
        source_id: str = "default",
        source_authority: float = 0.5,
    ) -> dict[str, Any]:
        """Ingest a Markdown revision while preserving previous versions."""
        return self.store.ingest_markdown(
            doc_uri,
            content,
            valid_from=valid_from,
            version_label=version_label,
            source_id=source_id,
            source_authority=source_authority,
        )

    def ingest_file(
        self,
        file_path: str | Path,
        valid_from: str,
        version_label: str | None = None,
        source_id: str = "default",
        source_authority: float = 0.5,
        *,
        canonical_uri: str | None = None,
    ) -> dict[str, Any]:
        """Parse a PDF, TXT, or Markdown file and ingest it as a new revision.

        Parsing is delegated to parse_document, so unsupported extensions,
        missing files, and files with no extractable text fail exactly as they
        do in the inherited pipeline. canonical_uri identifies the document
        lineage; when omitted it is the file:// URI of the resolved absolute
        path. PDF page spans are forwarded so chunks record page_start/page_end.
        The returned dict is the store's result plus canonical_uri and file_type.
        """
        # Fail fast on a bad timestamp before spending time parsing a large PDF.
        _normalize_timestamp(valid_from, "valid_from")
        parsed = parse_document(file_path)
        uri = (
            Path(parsed.source_path).as_uri()
            if canonical_uri is None
            else canonical_uri
        )
        result = self.store.ingest_markdown(
            uri,
            parsed.text,
            valid_from=valid_from,
            version_label=version_label,
            source_id=source_id,
            source_authority=source_authority,
            page_spans=parsed.page_spans,
        )
        return {**result, "canonical_uri": uri.strip(), "file_type": parsed.file_type}

    def version_at(
        self, doc_uri: str, as_of: str, recorded_as_of: str | None = None
    ) -> dict[str, Any] | None:
        return self.store.get_version_as_of(doc_uri, as_of, recorded_as_of)

    def search_chunks(
        self,
        query: str,
        *,
        canonical_uri: str | None = None,
        as_of: str | None = None,
        recorded_as_of: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        return self.store.search_chunks(
            query,
            canonical_uri=canonical_uri,
            as_of=as_of,
            recorded_as_of=recorded_as_of,
            limit=limit,
        )

    def search_changes(
        self,
        query: str,
        *,
        doc_id: str | None = None,
        canonical_uri: str | None = None,
        as_of: str | None = None,
        recorded_as_of: str | None = None,
        limit: int = 5,
        active_version_only: bool = False,
    ) -> list[dict[str, Any]]:
        """Search changes, optionally restricting them to an active bitemporal version."""
        return self.store.search_deltas(
            query,
            doc_id=doc_id,
            canonical_uri=canonical_uri,
            as_of=as_of,
            recorded_as_of=recorded_as_of,
            limit=limit,
            active_version_only=active_version_only,
        )
