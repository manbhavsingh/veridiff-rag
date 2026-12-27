"""Append-only document-version storage backed by a single SQLite file."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.models import PageSpan
from app.veridiff.diff import diff_documents
from app.veridiff.models import DeltaUnit, SectionBlock
from app.veridiff.pages import page_range, validate_page_spans
from app.veridiff.sections import parse_markdown_sections

_TOKEN = re.compile(r"[A-Za-z0-9_]+")


class VeriDiffStore:
    """Persist immutable document versions, section chunks, and verbatim deltas.

    The tables are namespaced with 'vd_' so this schema can share the
    existing UAME SQLite database without colliding with its v0.1 tables.
    """

    def __init__(self, database_path: str | Path = "data/memory_engine.db") -> None:
        self.database_path = str(database_path)
        if self.database_path == ":memory:":
            raise ValueError("use a file-backed SQLite database for persistent VeriDiff state")
        Path(self.database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        connection = self._connect()
        try:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS vd_documents (
                    doc_id TEXT PRIMARY KEY,
                    canonical_uri TEXT NOT NULL UNIQUE,
                    source_id TEXT NOT NULL,
                    source_authority REAL NOT NULL DEFAULT 0.5,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS vd_doc_versions (
                    version_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    version_label TEXT,
                    version_seq INTEGER NOT NULL,
                    content_hash TEXT NOT NULL,
                    raw_content TEXT NOT NULL,
                    valid_from TEXT NOT NULL,
                    valid_to TEXT,
                    recorded_at TEXT NOT NULL,
                    superseded_by TEXT,
                    FOREIGN KEY(doc_id) REFERENCES vd_documents(doc_id),
                    FOREIGN KEY(superseded_by) REFERENCES vd_doc_versions(version_id),
                    UNIQUE(doc_id, version_seq)
                );

                CREATE INDEX IF NOT EXISTS vd_versions_validity
                    ON vd_doc_versions(doc_id, valid_from, valid_to);

                CREATE TABLE IF NOT EXISTS vd_version_intervals (
                    interval_id TEXT PRIMARY KEY,
                    version_id TEXT NOT NULL,
                    valid_from TEXT NOT NULL,
                    valid_to TEXT,
                    recorded_from TEXT NOT NULL,
                    recorded_to TEXT,
                    FOREIGN KEY(version_id) REFERENCES vd_doc_versions(version_id)
                );

                CREATE INDEX IF NOT EXISTS vd_version_intervals_lookup
                    ON vd_version_intervals(version_id, valid_from, valid_to,
                                            recorded_from, recorded_to);

                CREATE TABLE IF NOT EXISTS vd_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    version_id TEXT NOT NULL,
                    doc_id TEXT NOT NULL,
                    section_path TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    char_start INTEGER NOT NULL,
                    char_end INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    chunk_hash TEXT NOT NULL,
                    page_start INTEGER,
                    page_end INTEGER,
                    FOREIGN KEY(version_id) REFERENCES vd_doc_versions(version_id),
                    FOREIGN KEY(doc_id) REFERENCES vd_documents(doc_id),
                    UNIQUE(version_id, chunk_index)
                );

                CREATE INDEX IF NOT EXISTS vd_chunks_doc_version
                    ON vd_chunks(doc_id, version_id, chunk_index);

                CREATE VIRTUAL TABLE IF NOT EXISTS vd_chunks_fts
                    USING fts5(chunk_id UNINDEXED, doc_id UNINDEXED,
                               version_id UNINDEXED, section_path, text);

                CREATE TABLE IF NOT EXISTS vd_delta_units (
                    delta_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    from_version_id TEXT NOT NULL,
                    to_version_id TEXT NOT NULL,
                    section_path TEXT NOT NULL,
                    change_type TEXT NOT NULL CHECK(
                        change_type IN ('ADDED', 'REMOVED', 'MODIFIED')
                    ),
                    old_chunk_id TEXT,
                    new_chunk_id TEXT,
                    old_text TEXT NOT NULL,
                    new_text TEXT NOT NULL,
                    diff_text TEXT NOT NULL,
                    effective_at TEXT NOT NULL,
                    FOREIGN KEY(doc_id) REFERENCES vd_documents(doc_id),
                    FOREIGN KEY(from_version_id) REFERENCES vd_doc_versions(version_id),
                    FOREIGN KEY(to_version_id) REFERENCES vd_doc_versions(version_id),
                    FOREIGN KEY(old_chunk_id) REFERENCES vd_chunks(chunk_id),
                    FOREIGN KEY(new_chunk_id) REFERENCES vd_chunks(chunk_id)
                );

                CREATE VIRTUAL TABLE IF NOT EXISTS vd_deltas_fts
                    USING fts5(delta_id UNINDEXED, doc_id UNINDEXED,
                               from_version_id UNINDEXED, to_version_id UNINDEXED,
                               section_path, change_type UNINDEXED, diff_text);
                """
            )
            self._migrate_schema(connection)
        finally:
            connection.close()

    @staticmethod
    def _migrate_schema(connection: sqlite3.Connection) -> None:
        """Upgrade vd_ tables created by earlier versions, in place and idempotently.

        CREATE TABLE IF NOT EXISTS never alters an existing table, so columns
        added after a database was first created must be added explicitly.
        Existing rows keep NULL for new nullable columns, which is correct:
        they were ingested without page metadata.
        """
        _add_column_if_missing(connection, "vd_chunks", "page_start", "INTEGER")
        _add_column_if_missing(connection, "vd_chunks", "page_end", "INTEGER")

    def ingest_markdown(
        self,
        canonical_uri: str,
        content: str,
        *,
        valid_from: str,
        version_label: str | None = None,
        source_id: str = "default",
        source_authority: float = 0.5,
        page_spans: Sequence[PageSpan] | None = None,
    ) -> dict[str, Any]:
        """Store a new immutable Markdown revision and materialize its deltas.

        page_spans optionally maps character ranges of content to PDF pages
        (offsets are indices into content exactly as passed). When given, each
        chunk records the first and last page it overlaps; otherwise those
        columns stay NULL.

        valid_from must be an ISO-8601 timestamp with an explicit timezone.
        Re-ingesting identical content is an idempotent no-op. New revisions
        must move valid time forward; retroactive corrections need a separate
        audit workflow and are deliberately rejected by this first version.
        """
        canonical_uri = canonical_uri.strip()
        source_id = source_id.strip()
        if not canonical_uri:
            raise ValueError("canonical_uri must not be empty")
        if not source_id:
            raise ValueError("source_id must not be empty")
        if not 0.0 <= source_authority <= 1.0:
            raise ValueError("source_authority must be between 0 and 1")
        effective_time = _normalize_timestamp(valid_from, "valid_from")
        if not content.strip():
            raise ValueError("content must not be empty")
        spans = tuple(page_spans or ())
        if spans:
            validate_page_spans(spans, len(content))

        content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
        doc_id = hashlib.sha256(canonical_uri.encode("utf-8")).hexdigest()[:24]
        sections = parse_markdown_sections(content)
        recorded_at = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            document = connection.execute(
                "SELECT * FROM vd_documents WHERE canonical_uri = ?", (canonical_uri,)
            ).fetchone()
            if document is None:
                connection.execute(
                    """INSERT INTO vd_documents
                       (doc_id, canonical_uri, source_id, source_authority, created_at)
                       VALUES (?, ?, ?, ?, ?)""",
                    (doc_id, canonical_uri, source_id, source_authority, recorded_at),
                )
            else:
                doc_id = document["doc_id"]
                connection.execute(
                    """UPDATE vd_documents SET source_id = ?, source_authority = ?
                       WHERE doc_id = ?""",
                    (source_id, source_authority, doc_id),
                )

            previous = connection.execute(
                """SELECT * FROM vd_doc_versions
                   WHERE doc_id = ? AND valid_to IS NULL
                   ORDER BY version_seq DESC LIMIT 1""",
                (doc_id,),
            ).fetchone()
            if previous is not None and previous["content_hash"] == content_hash:
                connection.commit()
                return {
                    "doc_id": doc_id,
                    "version_id": previous["version_id"],
                    "version_seq": previous["version_seq"],
                    "version_label": previous["version_label"],
                    "changed": False,
                    "delta_count": 0,
                }
            if previous is not None and effective_time <= previous["valid_from"]:
                raise ValueError(
                    "valid_from must be later than the current version; "
                    "retroactive revisions are not supported yet"
                )

            version_seq = 1 if previous is None else previous["version_seq"] + 1
            version_id = hashlib.sha256(
                f"{doc_id}:{version_seq}:{content_hash}".encode("utf-8")
            ).hexdigest()[:32]
            connection.execute(
                """INSERT INTO vd_doc_versions
                   (version_id, doc_id, version_label, version_seq, content_hash,
                    raw_content, valid_from, valid_to, recorded_at, superseded_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?, NULL)""",
                (
                    version_id, doc_id, version_label, version_seq, content_hash,
                    content, effective_time, recorded_at,
                ),
            )

            if previous is not None:
                connection.execute(
                    """UPDATE vd_doc_versions SET valid_to = ?, superseded_by = ?
                       WHERE version_id = ?""",
                    (effective_time, version_id, previous["version_id"]),
                )
                connection.execute(
                    """UPDATE vd_version_intervals SET recorded_to = ?
                       WHERE version_id = ? AND recorded_to IS NULL""",
                    (recorded_at, previous["version_id"]),
                )
                prior_interval_id = hashlib.sha256(
                    f"{previous['version_id']}:{effective_time}:{recorded_at}".encode("utf-8")
                ).hexdigest()[:32]
                connection.execute(
                    """INSERT INTO vd_version_intervals
                       (interval_id, version_id, valid_from, valid_to,
                        recorded_from, recorded_to)
                       VALUES (?, ?, ?, ?, ?, NULL)""",
                    (prior_interval_id, previous["version_id"], previous["valid_from"],
                     effective_time, recorded_at),
                )

            interval_id = hashlib.sha256(
                f"{version_id}:{effective_time}:{recorded_at}".encode("utf-8")
            ).hexdigest()[:32]
            connection.execute(
                """INSERT INTO vd_version_intervals
                   (interval_id, version_id, valid_from, valid_to,
                    recorded_from, recorded_to)
                   VALUES (?, ?, ?, NULL, ?, NULL)""",
                (interval_id, version_id, effective_time, recorded_at),
            )

            chunk_rows = _make_chunk_rows(doc_id, version_id, sections, spans)
            connection.executemany(
                """INSERT INTO vd_chunks
                   (chunk_id, version_id, doc_id, section_path, chunk_index,
                    char_start, char_end, text, chunk_hash, page_start, page_end)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                chunk_rows,
            )
            connection.executemany(
                """INSERT INTO vd_chunks_fts
                   (chunk_id, doc_id, version_id, section_path, text)
                   VALUES (?, ?, ?, ?, ?)""",
                [(r[0], r[2], r[1], r[3], r[7]) for r in chunk_rows],
            )

            deltas: list[DeltaUnit] = []
            if previous is not None:
                deltas = diff_documents(previous["raw_content"], content)
                old_chunks = connection.execute(
                    "SELECT * FROM vd_chunks WHERE version_id = ?",
                    (previous["version_id"],),
                ).fetchall()
                new_chunks = connection.execute(
                    "SELECT * FROM vd_chunks WHERE version_id = ?", (version_id,)
                ).fetchall()
                delta_rows = _make_delta_rows(
                    doc_id, previous["version_id"], version_id, effective_time,
                    deltas, old_chunks, new_chunks,
                )
                if delta_rows:
                    connection.executemany(
                        """INSERT INTO vd_delta_units
                           (delta_id, doc_id, from_version_id, to_version_id,
                            section_path, change_type, old_chunk_id, new_chunk_id,
                            old_text, new_text, diff_text, effective_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        delta_rows,
                    )
                    connection.executemany(
                        """INSERT INTO vd_deltas_fts
                           (delta_id, doc_id, from_version_id, to_version_id,
                            section_path, change_type, diff_text)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        [
                            (r[0], r[1], r[2], r[3], r[4], r[5], r[10])
                            for r in delta_rows
                        ],
                    )

            connection.commit()
            return {
                "doc_id": doc_id,
                "version_id": version_id,
                "version_seq": version_seq,
                "version_label": version_label,
                "changed": True,
                "delta_count": len(deltas),
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_version_as_of(
        self, canonical_uri: str, as_of: str, recorded_as_of: str | None = None
    ) -> dict[str, Any] | None:
        """Return the version valid at one time, as known at another time.

        as_of is valid time; recorded_as_of is transaction/system time.
        Omitting the latter asks for the latest recorded view.
        """
        valid_time = _normalize_timestamp(as_of, "as_of")
        recorded_value = (
            datetime.now(timezone.utc).isoformat()
            if recorded_as_of is None else recorded_as_of
        )
        recorded_time = _normalize_timestamp(recorded_value, "recorded_as_of")
        connection = self._connect()
        try:
            row = connection.execute(
                """SELECT v.*, d.canonical_uri, d.source_id, d.source_authority,
                          i.valid_from AS interval_valid_from,
                          i.valid_to AS interval_valid_to,
                          i.recorded_from, i.recorded_to
                   FROM vd_version_intervals AS i
                   JOIN vd_doc_versions AS v ON v.version_id = i.version_id
                   JOIN vd_documents AS d ON d.doc_id = v.doc_id
                   WHERE d.canonical_uri = ?
                     AND i.valid_from <= ?
                     AND (i.valid_to IS NULL OR ? < i.valid_to)
                     AND i.recorded_from <= ?
                     AND (i.recorded_to IS NULL OR ? < i.recorded_to)
                   ORDER BY i.valid_from DESC LIMIT 1""",
                (canonical_uri, valid_time, valid_time, recorded_time, recorded_time),
            ).fetchone()
            return dict(row) if row else None
        finally:
            connection.close()

    def search_chunks(
        self,
        query: str,
        *,
        canonical_uri: str | None = None,
        as_of: str | None = None,
        recorded_as_of: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Search verbatim chunks, optionally scoped to a bitemporal instant."""
        if limit <= 0:
            raise ValueError("limit must be greater than zero")
        terms = [token.replace('"', '""') for token in _TOKEN.findall(query)]
        if not terms:
            return []
        match_query = " OR ".join(f'"{term}"' for term in terms)
        sql = """SELECT c.chunk_id, c.doc_id, c.version_id, c.section_path,
                         c.chunk_index, c.char_start, c.char_end, c.text,
                         c.chunk_hash, c.page_start, c.page_end,
                         d.canonical_uri, f.rank
                  FROM vd_chunks_fts AS f
                  JOIN vd_chunks AS c ON c.chunk_id = f.chunk_id
                  JOIN vd_documents AS d ON d.doc_id = c.doc_id
                  WHERE vd_chunks_fts MATCH ?"""
        parameters: list[Any] = [match_query]
        if canonical_uri is not None:
            sql += " AND d.canonical_uri = ?"
            parameters.append(canonical_uri)
        if as_of is not None:
            valid_time = _normalize_timestamp(as_of, "as_of")
            recorded_value = (
                datetime.now(timezone.utc).isoformat()
                if recorded_as_of is None else recorded_as_of
            )
            recorded_time = _normalize_timestamp(recorded_value, "recorded_as_of")
            sql += """ AND EXISTS (
                SELECT 1 FROM vd_version_intervals AS i
                WHERE i.version_id = c.version_id
                  AND i.valid_from <= ?
                  AND (i.valid_to IS NULL OR ? < i.valid_to)
                  AND i.recorded_from <= ?
                  AND (i.recorded_to IS NULL OR ? < i.recorded_to)
            )"""
            parameters.extend([valid_time, valid_time, recorded_time, recorded_time])
        sql += " ORDER BY f.rank LIMIT ?"
        parameters.append(limit)
        connection = self._connect()
        try:
            rows = connection.execute(sql, parameters).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def list_versions(self, canonical_uri: str) -> list[dict[str, Any]]:
        connection = self._connect()
        try:
            rows = connection.execute(
                """SELECT v.* FROM vd_doc_versions AS v
                   JOIN vd_documents AS d ON d.doc_id = v.doc_id
                   WHERE d.canonical_uri = ? ORDER BY v.version_seq""",
                (canonical_uri,),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def get_chunks(self, version_id: str) -> list[dict[str, Any]]:
        connection = self._connect()
        try:
            rows = connection.execute(
                "SELECT * FROM vd_chunks WHERE version_id = ? ORDER BY chunk_index",
                (version_id,),
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def search_deltas(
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
        """Search materialized transitions, optionally bounded by bitemporal time.

        A transition is visible only after its effective valid-time and after
        its destination version was recorded. This prevents future changes
        from leaking into historical/as-known-at retrieval. When
        ``active_version_only`` is true, retain only transitions whose
        destination version is active at ``as_of`` and ``recorded_as_of``.
        """
        if limit <= 0:
            raise ValueError("limit must be greater than zero")
        if active_version_only and as_of is None:
            raise ValueError("active_version_only requires an as_of timestamp")
        terms = [token.replace('"', '""') for token in _TOKEN.findall(query)]
        if not terms:
            return []
        match_query = " OR ".join(f'"{term}"' for term in terms)
        sql = """SELECT f.delta_id, f.doc_id, f.from_version_id, f.to_version_id,
                         f.section_path, f.change_type, f.diff_text, delta.effective_at,
                         delta.old_text, delta.new_text
                  FROM vd_deltas_fts AS f
                  JOIN vd_delta_units AS delta ON delta.delta_id = f.delta_id
                  JOIN vd_documents AS d ON d.doc_id = f.doc_id
                  JOIN vd_doc_versions AS target_v
                    ON target_v.version_id = f.to_version_id
                  WHERE vd_deltas_fts MATCH ?"""
        parameters: list[Any] = [match_query]
        if doc_id is not None:
            sql += " AND f.doc_id = ?"
            parameters.append(doc_id)
        if canonical_uri is not None:
            sql += " AND d.canonical_uri = ?"
            parameters.append(canonical_uri)
        if as_of is not None:
            valid_time = _normalize_timestamp(as_of, "as_of")
            recorded_value = (
                datetime.now(timezone.utc).isoformat()
                if recorded_as_of is None else recorded_as_of
            )
            recorded_time = _normalize_timestamp(recorded_value, "recorded_as_of")
            sql += """ AND delta.effective_at <= ?
                       AND target_v.valid_from <= ?
                       AND target_v.recorded_at <= ?"""
            parameters.extend([valid_time, valid_time, recorded_time])
            if active_version_only:
                sql += """ AND EXISTS (
                           SELECT 1
                           FROM vd_version_intervals AS active_i
                           WHERE active_i.version_id = target_v.version_id
                             AND active_i.valid_from <= ?
                             AND (active_i.valid_to IS NULL OR ? < active_i.valid_to)
                             AND active_i.recorded_from <= ?
                             AND (active_i.recorded_to IS NULL OR ? < active_i.recorded_to)
                       )"""
                parameters.extend([valid_time, valid_time, recorded_time, recorded_time])
        elif recorded_as_of is not None:
            recorded_time = _normalize_timestamp(recorded_as_of, "recorded_as_of")
            sql += " AND target_v.recorded_at <= ?"
            parameters.append(recorded_time)
        sql += " ORDER BY f.rank LIMIT ?"
        parameters.append(limit)
        connection = self._connect()
        try:
            rows = connection.execute(sql, parameters).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()


def _normalize_timestamp(value: str, field: str) -> str:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include an explicit timezone")
    return parsed.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _add_column_if_missing(
    connection: sqlite3.Connection, table: str, column: str, definition: str
) -> None:
    # table/column/definition are internal constants, never user input.
    existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
    if column in existing:
        return
    try:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        connection.commit()
    except sqlite3.OperationalError as exc:
        # Another process may have added the column between our check and ALTER.
        if "duplicate column name" not in str(exc).lower():
            raise


def _make_chunk_rows(
    doc_id: str,
    version_id: str,
    sections: list[SectionBlock],
    page_spans: Sequence[PageSpan] = (),
) -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    for index, section in enumerate(sections):
        if not section.verbatim_text:
            continue
        chunk_hash = hashlib.sha256(section.verbatim_text.encode("utf-8")).hexdigest()
        chunk_id = hashlib.sha256(
            f"{version_id}:{index}:{chunk_hash}".encode("utf-8")
        ).hexdigest()[:32]
        page_start: int | None = None
        page_end: int | None = None
        if page_spans:
            # Trim whitespace so a chunk's trailing blank lines never claim a page.
            verbatim = section.verbatim_text
            content_start = section.verbatim_start + len(verbatim) - len(verbatim.lstrip())
            content_end = section.verbatim_start + len(verbatim.rstrip())
            page_start, page_end = page_range(page_spans, content_start, content_end)
        rows.append(
            (
                chunk_id, version_id, doc_id, section.section_path, index,
                section.verbatim_start, section.verbatim_end,
                section.verbatim_text, chunk_hash, page_start, page_end,
            )
        )
    return rows


def _make_delta_rows(
    doc_id: str,
    from_version_id: str,
    to_version_id: str,
    effective_at: str,
    deltas: list[DeltaUnit],
    old_chunks: list[sqlite3.Row],
    new_chunks: list[sqlite3.Row],
) -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    for index, delta in enumerate(deltas):
        old_chunk_id = _chunk_for_offset(old_chunks, delta.old_start, delta.section_path)
        new_chunk_id = _chunk_for_offset(new_chunks, delta.new_start, delta.section_path)
        identity = json.dumps(
            [doc_id, from_version_id, to_version_id, index, delta.change_type.value,
             delta.section_path, delta.old_start, delta.new_start,
             delta.old_text, delta.new_text],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        delta_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]
        rows.append(
            (
                delta_id, doc_id, from_version_id, to_version_id,
                delta.section_path, delta.change_type.value, old_chunk_id,
                new_chunk_id, delta.old_text, delta.new_text, delta.diff_text,
                effective_at,
            )
        )
    return rows


def _chunk_for_offset(
    chunks: list[sqlite3.Row], offset: int | None, section_path: str
) -> str | None:
    if offset is not None:
        for chunk in chunks:
            if chunk["char_start"] <= offset < chunk["char_end"]:
                return chunk["chunk_id"]
    return None
