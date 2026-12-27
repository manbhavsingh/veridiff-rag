"""Source-grounded temporal evidence reconstruction for VeriDiff-RAG V10.

This module separates three concepts that V9 conflated:
1. The change description (diff_text) — narrative of what changed.
2. The before-version state (old_text) — what was true before.
3. The after-version state (new_text) — what is true after.

Every state carries an explicit status: PRESENT, VERIFIED_ABSENT, or UNKNOWN.
An empty string never means verified absence; absence requires explicit
verification provenance. Unreconstructable states stay UNKNOWN.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Any, Literal, Sequence

StateStatus = Literal["PRESENT", "VERIFIED_ABSENT", "UNKNOWN"]
ChangeType = Literal["ADDED", "REMOVED", "MODIFIED", "UNCHANGED", "UNKNOWN"]


@dataclass(frozen=True)
class SourceProvenance:
    """Where a state's text came from."""

    doc_id: str
    version_id: str
    version_label: str
    section_path: str | None = None
    char_start: int | None = None
    char_end: int | None = None
    evidence_id: str = ""

    def describe(self) -> str:
        location = (
            f" chars {self.char_start}-{self.char_end}"
            if self.char_start is not None and self.char_end is not None
            else ""
        )
        section = f" section '{self.section_path}'" if self.section_path else ""
        return f"{self.doc_id}@{self.version_label}{section}{location}"


@dataclass(frozen=True)
class StateText:
    """One versioned state side with an explicit verification status."""

    status: StateStatus
    text: str | None = None
    provenance: SourceProvenance | None = None

    def render(self, version_label: str) -> str:
        label = f"({version_label})"
        if self.status == "PRESENT" and self.text:
            return f"[PRESENT] {label}: {self.text}"
        if self.status == "VERIFIED_ABSENT":
            who = f" (verified via {self.provenance.describe()})" if self.provenance else ""
            return f"[VERIFIED_ABSENT] {label}: verified absent{who}"
        return f"[UNKNOWN] {label}: not reconstructable from supplied evidence"


@dataclass(frozen=True)
class EvidenceTransition:
    """One retrieved evidence item with distinct state sides."""

    evidence_id: str
    doc_id: str
    from_version_label: str
    to_version_label: str
    change_type: ChangeType
    change_description: str | None = None
    before: StateText = field(default_factory=lambda: StateText("UNKNOWN"))
    after: StateText = field(default_factory=lambda: StateText("UNKNOWN"))
    retrieval_channel: str = ""


@dataclass(frozen=True)
class VerificationResult:
    """Explicit three-state verification result with provenance and reason."""

    status: StateStatus
    """One of PRESENT, VERIFIED_ABSENT, or UNKNOWN."""
    provenance: SourceProvenance | None = None
    """Where the verification outcome came from (document, version, section)."""
    reason: str | None = None
    """Human-readable reason, only set when status is UNKNOWN."""


class EvidenceValidationError(ValueError):
    """Raised when reconstructed evidence violates transition semantics."""


class AbsenceVerifier:
    """Interface for explicit absence verification.

    Implementations must compare against the full version snapshot (or its
    complete section set) within a defined scope. Failed retrieval and empty
    strings are not absence evidence.

    Returns a VerificationResult instead of a plain bool so that callers can
    distinguish VERIFIED_ABSENT from UNKNOWN and preserve provenance.
    """

    def is_verified_absent(
        self,
        doc_id: str,
        version_id: str,
        section_path: str | None,
        *,
        needle: str | None = None,
    ) -> VerificationResult:
        raise NotImplementedError


def _norm(text: str | None) -> str:
    return " ".join(text.casefold().split()) if text else ""


def _resolve_absence_result(
    absence_verifier: "AbsenceVerifier | None",
    doc_id: str,
    version_id: str,
    section_path: str | None,
    needle: str | None,
) -> VerificationResult | None:
    """Call verifier with needle, falling back for legacy 3-arg verifiers."""
    if absence_verifier is None:
        return None
    try:
        return absence_verifier.is_verified_absent(
            doc_id, version_id, section_path, needle=needle
        )
    except TypeError:
        return absence_verifier.is_verified_absent(doc_id, version_id, section_path)


def reconstruct_from_delta_hit(
    hit: dict[str, Any],
    *,
    evidence_id: str,
    absence_verifier: "AbsenceVerifier | None" = None,
) -> EvidenceTransition:
    """Build an EvidenceTransition from one materialized delta record.

    `hit` must carry old_text/new_text from vd_delta_units (V10 retrieval
    change). `absence_verifier` decides VERIFIED_ABSENT; without one (or when
    verification returns UNKNOWN) the absent side stays UNKNOWN.
    """
    change_type = hit.get("change_type", "UNKNOWN")
    doc_id = str(hit.get("doc_id") or hit.get("document_id") or "")
    from_label = str(hit.get("from_version_label") or "unknown")
    to_label = str(hit.get("to_version_label") or "unknown")
    old_text = hit.get("old_text")
    new_text = hit.get("new_text")
    diff_text = hit.get("diff_text") or hit.get("text") or ""
    from_version_id = str(hit.get("from_version_id") or "")
    to_version_id = str(hit.get("to_version_id") or "")
    section_path = hit.get("section_path")

    from_version_prov = SourceProvenance(
        doc_id=doc_id, version_id=from_version_id, version_label=from_label,
        section_path=section_path, evidence_id=evidence_id,
    )
    to_version_prov = SourceProvenance(
        doc_id=doc_id, version_id=to_version_id, version_label=to_label,
        section_path=section_path, evidence_id=evidence_id,
    )

    if change_type == "ADDED":
        after = (
            StateText("PRESENT", new_text, to_version_prov)
            if isinstance(new_text, str) and new_text.strip()
            else StateText("UNKNOWN", None, to_version_prov)
        )
        verifier_result = _resolve_absence_result(
            absence_verifier, doc_id, from_version_id, section_path,
            new_text if isinstance(new_text, str) and new_text.strip() else None,
        )
        if verifier_result is not None and verifier_result.status == "VERIFIED_ABSENT":
            prov = verifier_result.provenance or from_version_prov
            if not prov.version_label:
                prov = SourceProvenance(
                    doc_id=prov.doc_id or doc_id,
                    version_id=prov.version_id or from_version_id,
                    version_label=from_label,
                    section_path=prov.section_path or section_path,
                    char_start=prov.char_start,
                    char_end=prov.char_end,
                    evidence_id=prov.evidence_id or evidence_id,
                )
            before = StateText("VERIFIED_ABSENT", None, prov)
        else:
            before = StateText("UNKNOWN", None, from_version_prov)
    elif change_type == "REMOVED":
        before = (
            StateText("PRESENT", old_text, from_version_prov)
            if isinstance(old_text, str) and old_text.strip()
            else StateText("UNKNOWN", None, from_version_prov)
        )
        verifier_result = _resolve_absence_result(
            absence_verifier, doc_id, to_version_id, section_path,
            old_text if isinstance(old_text, str) and old_text.strip() else None,
        )
        if verifier_result is not None and verifier_result.status == "VERIFIED_ABSENT":
            prov = verifier_result.provenance or to_version_prov
            if not prov.version_label:
                prov = SourceProvenance(
                    doc_id=prov.doc_id or doc_id,
                    version_id=prov.version_id or to_version_id,
                    version_label=to_label,
                    section_path=prov.section_path or section_path,
                    char_start=prov.char_start,
                    char_end=prov.char_end,
                    evidence_id=prov.evidence_id or evidence_id,
                )
            after = StateText("VERIFIED_ABSENT", None, prov)
        else:
            after = StateText("UNKNOWN", None, to_version_prov)
    elif change_type == "MODIFIED":
        before = (
            StateText("PRESENT", old_text, from_version_prov)
            if isinstance(old_text, str) and old_text.strip()
            else StateText("UNKNOWN", None, from_version_prov)
        )
        after = (
            StateText("PRESENT", new_text, to_version_prov)
            if isinstance(new_text, str) and new_text.strip()
            else StateText("UNKNOWN", None, to_version_prov)
        )
    else:
        before = StateText("UNKNOWN", None, from_version_prov)
        after = StateText("UNKNOWN", None, to_version_prov)

    return EvidenceTransition(
        evidence_id=evidence_id,
        doc_id=doc_id,
        from_version_label=from_label,
        to_version_label=to_label,
        change_type=change_type,  # type: ignore[arg-type]
        change_description=diff_text if diff_text else None,
        before=before,
        after=after,
        retrieval_channel="materialized_deltas",
    )


def reconstruct_from_chunk_hit(
    hit: dict[str, Any],
    *,
    evidence_id: str,
) -> EvidenceTransition:
    """Build an EvidenceTransition from one retrieved chunk.

    A chunk establishes one PRESENT state at its own identified version.
    The other side stays UNKNOWN — a retrieved chunk never implies absence.
    """
    doc_id = str(hit.get("document_id") or hit.get("doc_id") or "")
    version_label = str(hit.get("version_label") or "unknown")
    text = hit.get("text")
    section_path = hit.get("section_path")
    version_id = str(hit.get("version_id") or "")

    prov = SourceProvenance(
        doc_id=doc_id, version_id=version_id, version_label=version_label,
        section_path=section_path, evidence_id=evidence_id,
    )
    state = (
        StateText("PRESENT", text, prov)
        if isinstance(text, str) and text.strip()
        else StateText("UNKNOWN", None, prov)
    )
    return EvidenceTransition(
        evidence_id=evidence_id,
        doc_id=doc_id,
        from_version_label="n/a",
        to_version_label=version_label,
        change_type="UNCHANGED",
        change_description=None,
        before=StateText("UNKNOWN", None, prov),
        after=state,
        retrieval_channel="version_chunks",
    )


def validate_transitions(
    transitions: Sequence[EvidenceTransition],
) -> list[str]:
    """Validate reconstructed evidence; returns a list of error strings."""
    errors: list[str] = []
    seen_ids: set[str] = set()
    for item in transitions:
        if not item.evidence_id or item.evidence_id in seen_ids:
            errors.append(f"evidence_id must be non-empty and unique: '{item.evidence_id}'")
        seen_ids.add(item.evidence_id)

        if item.change_type == "MODIFIED":
            if item.before.status != "PRESENT" or item.after.status != "PRESENT":
                errors.append(
                    f"{item.evidence_id}: MODIFIED requires both sides PRESENT "
                    f"(got before={item.before.status}, after={item.after.status})"
                )
            elif _norm(item.before.text) == _norm(item.after.text):
                errors.append(
                    f"{item.evidence_id}: MODIFIED before/after are identical after normalization"
                )
        elif item.change_type == "ADDED":
            if item.before.status == "PRESENT":
                errors.append(f"{item.evidence_id}: ADDED cannot have a PRESENT before side")
            if item.after.status != "PRESENT":
                errors.append(f"{item.evidence_id}: ADDED requires a PRESENT after side")
        elif item.change_type == "REMOVED":
            if item.before.status != "PRESENT":
                errors.append(f"{item.evidence_id}: REMOVED requires a PRESENT before side")
            if item.after.status == "PRESENT":
                errors.append(f"{item.evidence_id}: REMOVED cannot have a PRESENT after side")
        elif item.change_type == "UNCHANGED":
            if item.after.status != "PRESENT" and item.before.status != "PRESENT":
                errors.append(
                    f"{item.evidence_id}: UNCHANGED requires at least one PRESENT side"
                )
        # UNKNOWN change_type carries no transition constraints.

        # UNKNOWN states must not carry text.
        for side_name, side in (("before", item.before), ("after", item.after)):
            if side.status == "UNKNOWN" and side.text:
                errors.append(
                    f"{item.evidence_id}: {side_name} UNKNOWN must not carry text"
                )
            if side.status == "VERIFIED_ABSENT" and side.text:
                errors.append(
                    f"{item.evidence_id}: {side_name} VERIFIED_ABSENT must not carry text"
                )
            if side.status == "PRESENT" and not (side.text and side.text.strip()):
                errors.append(
                    f"{item.evidence_id}: {side_name} PRESENT requires non-empty text"
                )
    return errors


def format_transitions_for_prompt(transitions: Sequence[EvidenceTransition]) -> str:
    """Render EvidenceTransition objects with explicit state statuses."""
    blocks: list[str] = []
    for item in transitions:
        lines = [
            f"[{item.evidence_id}] {item.change_type} "
            f"{item.from_version_label} -> {item.to_version_label}"
        ]
        if item.before.status == "PRESENT" or item.change_type != "UNCHANGED":
            lines.append(f"BEFORE {item.before.render(item.from_version_label)}")
        lines.append(f"AFTER {item.after.render(item.to_version_label)}")
        if item.change_description:
            lines.append(f"CHANGE_RECORD: {item.change_description}")
        if item.retrieval_channel:
            lines.append(f"SOURCE: {item.retrieval_channel}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "between", "by", "can", "compared",
    "did", "do", "does", "documentation", "docs", "for", "from", "how", "in", "is",
    "it", "of", "on", "or", "say", "says", "that", "the", "to", "what", "when",
    "which", "with", "version",
})
_DIRECTIVE_BONUS_RE = re.compile(
    r"(?:\.\.\s*(?:deprecated|versionadded|versionchanged|note|warning)::|\bdeprecated\b|\bremoved\b)",
    re.IGNORECASE,
)


def extract_relevant_window(
    text: str | None,
    query: str | None = None,
    *,
    max_chars: int = 2400,
) -> str:
    """Select the highest-scoring contiguous verbatim window when text exceeds max_chars.

    Replaces blind prefix truncation (`text[:max_chars]`), which caused late
    directives (e.g., Django 5.1 deprecation notes, Flask `person=name`, and
    Celery retry options) to be silently cut off. Never alters or invents text.
    """
    raw = str(text or "").strip()
    if len(raw) <= max_chars:
        return raw
    q_terms = {
        t for t in re.findall(r"[a-z0-9_]+", (query or "").casefold())
        if len(t) >= 2 and t not in _STOPWORDS
    }
    if not q_terms:
        return raw[:max_chars].rstrip() + " ..."

    lines = raw.splitlines(keepends=True)
    if len(lines) <= 1:
        # Single long line: center around best keyword match.
        low = raw.casefold()
        positions = [low.find(t) for t in q_terms if low.find(t) >= 0]
        if not positions:
            return raw[:max_chars].rstrip() + " ..."
        center = min(positions)
        start = max(0, center - max_chars // 3)
        end = min(len(raw), start + max_chars)
        start = max(0, end - max_chars)
        prefix = "... " if start > 0 else ""
        suffix = " ..." if end < len(raw) else ""
        return prefix + raw[start:end].strip() + suffix

    # Score each line by distinct matching query terms + directive bonus.
    line_scores: list[float] = []
    for line in lines:
        low = line.casefold()
        tokens = set(re.findall(r"[a-z0-9_]+", low))
        score = float(len(tokens & q_terms))
        if _DIRECTIVE_BONUS_RE.search(line):
            score += 0.75
        line_scores.append(score)

    best_score = -1.0
    best_span = (0, len(lines))
    for start in range(len(lines)):
        length = 0
        total = 0.0
        end = start
        while end < len(lines) and length + len(lines[end]) <= max_chars:
            length += len(lines[end])
            total += line_scores[end]
            end += 1
        if end == start:
            # Always advance by at least 1 line so super-long lines don't stall.
            end = start + 1
            total = line_scores[start]
        if total > best_score:
            best_score = total
            best_span = (start, end)

    s_idx, e_idx = best_span
    window = "".join(lines[s_idx:e_idx]).strip()
    if len(window) > max_chars:
        window = window[:max_chars].rstrip()
    prefix = "...\n" if s_idx > 0 else ""
    suffix = "\n..." if e_idx < len(lines) else ""
    return prefix + window + suffix


def compute_focused_diff(
    old_text: str | None,
    new_text: str | None,
    *,
    context_lines: int = 2,
    max_chars: int = 2000,
) -> str:
    """Return a concise unified diff highlighting exact changed lines.

    Keeps `-`/`+` deltas visible even when surrounding sections are large,
    preventing vague summaries like "a note was added" without naming the
    exact changed API symbol or behavior.
    """
    old_lines = (old_text or "").splitlines()
    new_lines = (new_text or "").splitlines()
    diff = list(
        difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile="before",
            tofile="after",
            n=context_lines,
            lineterm="",
        )
    )
    body = [ln for ln in diff if not ln.startswith(("--- ", "+++ "))]
    joined = "\n".join(body).strip()
    if not joined:
        return ""
    if len(joined) > max_chars:
        return joined[:max_chars].rstrip() + "\n..."
    return joined


def format_transitions_v13(
    transitions: Sequence[EvidenceTransition],
    query: str | None = None,
    *,
    max_chars_per_side: int = 2400,
) -> str:
    """Render EvidenceTransition objects with query-aware windowing & focused diffs.

    Combines V11's concise, validator-friendly layout with:
    1. Query-focused verbatim snippet windowing (fixes V12 Celery truncation).
    2. Focused unified diff hunks for MODIFIED transitions (surfaces exact
       changed symbols/API names without flooding context with unchanged lines).
    """
    blocks: list[str] = []
    for item in transitions:
        section = (
            (item.after.provenance.section_path if item.after.provenance else None)
            or (item.before.provenance.section_path if item.before.provenance else None)
            or ""
        )
        sec_suffix = f" | Section: {section}" if section else ""
        if item.change_type == "MODIFIED":
            lines = [
                f"{item.evidence_id} | MODIFIED ({item.from_version_label} -> {item.to_version_label}){sec_suffix}"
            ]
            focused = compute_focused_diff(
                item.before.text if item.before.status == "PRESENT" else "",
                item.after.text if item.after.status == "PRESENT" else "",
                context_lines=2,
                max_chars=max_chars_per_side,
            )
            if focused:
                lines.append(f"Changed lines (diff):\n{focused}")
            else:
                if item.before.status == "PRESENT" and item.before.text:
                    lines.append(f"Before ({item.from_version_label}):\n{extract_relevant_window(item.before.text, query, max_chars=max_chars_per_side // 2)}")
                if item.after.status == "PRESENT" and item.after.text:
                    lines.append(f"After ({item.to_version_label}):\n{extract_relevant_window(item.after.text, query, max_chars=max_chars_per_side // 2)}")
        elif item.change_type == "ADDED":
            lines = [
                f"{item.evidence_id} | ADDED ({item.from_version_label} -> {item.to_version_label}){sec_suffix}"
            ]
            lines.append(
                f"Before ({item.from_version_label}): "
                + ("absent (verified in snapshot)" if item.before.status == "VERIFIED_ABSENT" else "unknown")
            )
            if item.after.status == "PRESENT" and item.after.text:
                lines.append(f"After ({item.to_version_label}):\n{extract_relevant_window(item.after.text, query, max_chars=max_chars_per_side)}")
        elif item.change_type == "REMOVED":
            lines = [
                f"{item.evidence_id} | REMOVED ({item.from_version_label} -> {item.to_version_label}){sec_suffix}"
            ]
            if item.before.status == "PRESENT" and item.before.text:
                lines.append(f"Before ({item.from_version_label}):\n{extract_relevant_window(item.before.text, query, max_chars=max_chars_per_side)}")
            lines.append(
                f"After ({item.to_version_label}): "
                + ("absent (verified in snapshot)" if item.after.status == "VERIFIED_ABSENT" else "unknown")
            )
        else:
            lines = [f"{item.evidence_id} | Version {item.to_version_label}{sec_suffix}"]
            if item.after.status == "PRESENT" and item.after.text:
                lines.append(extract_relevant_window(item.after.text, query, max_chars=max_chars_per_side))
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def format_transitions_concise(transitions: Sequence[EvidenceTransition]) -> str:
    """Render EvidenceTransition objects cleanly without noisy bracket tags.

    Empirical finding (V10 Kaggle ablation E4 vs E2): redundant `[PRESENT]`,
    `UNCHANGED n/a ->`, and `SOURCE:` lines lowered Qwen3-4B JSON validity
    (8/9 -> 6/9) and version accuracy (8/9 -> 4/9). This concise format keeps
    strict before/after separation and explicit verified-absence wording while
    staying easy for small instruct models to parse and cite accurately.
    """
    blocks: list[str] = []
    for item in transitions:
        section = (
            (item.after.provenance.section_path if item.after.provenance else None)
            or (item.before.provenance.section_path if item.before.provenance else None)
            or ""
        )
        sec_suffix = f" | Section: {section}" if section else ""
        if item.change_type == "UNCHANGED":
            text = item.after.text if item.after.status == "PRESENT" and item.after.text else "(unavailable)"
            blocks.append(f"[{item.evidence_id}] Version {item.to_version_label}{sec_suffix}\nTEXT: {text}")
            continue

        def _fmt_side(state: StateText, label: str) -> str:
            if state.status == "PRESENT" and state.text:
                return state.text
            if state.status == "VERIFIED_ABSENT":
                return f"not present (verified in {label} snapshot)"
            return "unknown"

        blocks.append(
            f"[{item.evidence_id}] {item.change_type} ({item.from_version_label} -> {item.to_version_label}){sec_suffix}\n"
            f"BEFORE ({item.from_version_label}): {_fmt_side(item.before, item.from_version_label)}\n"
            f"AFTER ({item.to_version_label}): {_fmt_side(item.after, item.to_version_label)}"
        )
    return "\n\n".join(blocks)


class SnapshotAbsenceVerifier(AbsenceVerifier):
    """Verifies absence against the raw snapshot stored in a VeriDiffStore.

    Accepts a VeriDiffStore instance (preferred) or class. Returns
    VerificationResult with explicit status (PRESENT, VERIFIED_ABSENT,
    UNKNOWN), provenance, and reason.

    Missing stores, missing versions, empty snapshots, mismatched documents,
    database errors, or missing search needles ALWAYS return UNKNOWN.
    """

    def __init__(self, store: Any = None) -> None:
        self._store = store

    def _open_connection(self):
        if self._store is None:
            return None
        if hasattr(self._store, "_connect"):
            return self._store._connect()
        if callable(self._store):
            return self._store()._connect()
        return None

    def is_verified_absent(
        self,
        doc_id: str,
        version_id: str,
        section_path: str | None,
        *,
        needle: str | None = None,
    ) -> VerificationResult:
        """Verify whether `needle` is absent from the named version snapshot."""
        if self._store is None:
            return VerificationResult(
                status="UNKNOWN",
                provenance=None,
                reason="AbsenceVerifier store not available",
            )
        if not version_id:
            return VerificationResult(
                status="UNKNOWN",
                provenance=None,
                reason="version_id is empty",
            )

        try:
            connection = self._open_connection()
            if connection is None:
                return VerificationResult(
                    status="UNKNOWN",
                    provenance=None,
                    reason="AbsenceVerifier store cannot open a database connection",
                )
            try:
                version_row = connection.execute(
                    "SELECT v.version_id, v.doc_id, v.version_label, v.raw_content, "
                    "       d.canonical_uri "
                    "FROM vd_doc_versions AS v "
                    "JOIN vd_documents AS d ON d.doc_id = v.doc_id "
                    "WHERE v.version_id = ?",
                    (version_id,),
                ).fetchone()
            finally:
                connection.close()

            if version_row is None:
                return VerificationResult(
                    status="UNKNOWN",
                    provenance=None,
                    reason=f"Version {version_id} not found in store",
                )

            if doc_id and doc_id not in (version_row["doc_id"], version_row["canonical_uri"]):
                return VerificationResult(
                    status="UNKNOWN",
                    provenance=None,
                    reason=(
                        f"Version {version_id} does not belong to document '{doc_id}'"
                    ),
                )

            raw_content = version_row["raw_content"]
            if not raw_content or not raw_content.strip():
                return VerificationResult(
                    status="UNKNOWN",
                    provenance=None,
                    reason="Version snapshot has no raw content",
                )

            provenance = SourceProvenance(
                doc_id=version_row["doc_id"],
                version_id=version_row["version_id"],
                version_label=version_row["version_label"] or "",
                section_path=section_path,
            )

            norm_needle = _norm(needle)
            if not norm_needle:
                if section_path is not None:
                    return VerificationResult(
                        status="UNKNOWN",
                        provenance=provenance,
                        reason=(
                            f"Section path '{section_path}' specified but absence "
                            f"cannot be confirmed without a search needle; version "
                            f"{version_row['version_id']} exists with content"
                        ),
                    )
                return VerificationResult(
                    status="UNKNOWN",
                    provenance=provenance,
                    reason=(
                        "Absence cannot be confirmed without a search needle; "
                        "version exists with content but absence not verified"
                    ),
                )

            norm_snapshot = _norm(raw_content)
            if norm_needle in norm_snapshot:
                return VerificationResult(
                    status="PRESENT",
                    provenance=provenance,
                    reason="Needle found in version snapshot",
                )
            return VerificationResult(
                status="VERIFIED_ABSENT",
                provenance=provenance,
                reason=None,
            )
        except Exception as exc:
            return VerificationResult(
                status="UNKNOWN",
                provenance=None,
                reason=f"Database error during absence verification: {exc}",
            )
