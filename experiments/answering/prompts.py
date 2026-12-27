"""Category-aware structured prompt builders for VeriDiff-RAG V10.

Implements three prompt templates per the design recommendation:
  - build_current_prompt()
  - build_historical_prompt()
  - build_implicit_prompt()

Each returns a plain-string prompt instructing the model to output exactly one
JSON object with keys: change, before, after, effective_version, evidence_ids.
Word limits and null semantics are category-aware.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Iterable

from experiments.answering.reconstruction import (
    EvidenceTransition,
    format_transitions_for_prompt,
)
from experiments.answering.structured import EvidenceState, format_temporal_evidence

_SPACE = re.compile(r"\s+")
_MAX_CHANGE_WORDS = 60
_MAX_STATE_WORDS = 80
_KEYS = {"change", "before", "after", "effective_version", "evidence_ids"}


def _render_evidence_packet(packet: tuple[EvidenceState | EvidenceTransition, ...]) -> str:
    if not packet:
        return "(no evidence)"
    if all(isinstance(item, EvidenceTransition) for item in packet):
        return format_transitions_for_prompt(packet)  # type: ignore[arg-type]
    if all(isinstance(item, EvidenceState) for item in packet):
        return format_temporal_evidence(packet)  # type: ignore[arg-type]
    blocks: list[str] = []
    for item in packet:
        if isinstance(item, EvidenceTransition):
            blocks.append(format_transitions_for_prompt([item]))
        else:
            blocks.append(format_temporal_evidence([item]))
    return "\n\n".join(blocks)


def _evidence_to_version(item: EvidenceState | EvidenceTransition) -> str:
    return item.to_version_label if isinstance(item, EvidenceTransition) else item.to_version


def _norm(text: str | None) -> str:
    return " ".join((text or "").casefold().split()) if text else ""


def _word_count(text: str | None) -> int:
    return len(_norm(text).split()) if text else 0


def _validate_change_words(change: str | None) -> str | None:
    """Return error string if change exceeds word limit, else None."""
    if change is None:
        return None
    if _word_count(change) > _MAX_CHANGE_WORDS:
        return f"change exceeds {_MAX_CHANGE_WORDS}-word limit ({_word_count(change)} words)"
    return None


def _validate_state_words(text: str | None, max_words: int, label: str) -> str | None:
    """Return error string if state text exceeds word limit, else None."""
    if text is None:
        return None
    if _word_count(text) > max_words:
        return f"{label} exceeds {max_words}-word limit ({_word_count(text)} words)"
    return None


def build_current_prompt(question: str, evidence: Iterable[EvidenceState]) -> str:
    """Prompt for current-state questions.

    For current questions: change and before are null; after states the current
    fact; effective_version is the target version label.
    """
    packet = tuple(evidence)
    lines = [
        "Answer from the evidence. Return ONE JSON object with keys:",
        "change, before, after, effective_version, evidence_ids.",
        "For current questions: change and before are null; after states the current",
        "fact; effective_version is the target version label.",
        "before and after must be concise source-grounded state descriptions, at most "
        "80 words each; never copy whole documents.",
        "",
        "QUESTION:",
        question,
        "",
        "VERSIONED EVIDENCE:",
    ]
    if packet:
        lines.append(_render_evidence_packet(packet))
    else:
        lines.append("(no evidence)")
    lines.append(
        "\nReturn JSON only. Do not include Markdown fences or text outside JSON."
    )
    return "\n".join(lines)


def build_historical_prompt(question: str, evidence: Iterable[EvidenceState]) -> str:
    """Prompt for historical-state questions.

    For historical questions: change and before are null; after states the fact
    at the requested historical time; effective_version is the version valid at
    that time.
    """
    packet = tuple(evidence)
    lines = [
        "Answer from the evidence. Return ONE JSON object with keys:",
        "change, before, after, effective_version, evidence_ids.",
        "For historical questions: change and before are null; after states the",
        "fact at the requested historical time; effective_version is the version",
        "valid at that time.",
        "before and after must be concise source-grounded state descriptions, at most "
        "80 words each; never copy whole documents.",
        "",
        "QUESTION:",
        question,
        "",
        "VERSIONED EVIDENCE:",
    ]
    if packet:
        lines.append(_render_evidence_packet(packet))
    else:
        lines.append("(no evidence)")
    lines.append(
        "\nReturn JSON only. Do not include Markdown fences or text outside JSON."
    )
    return "\n".join(lines)


def build_implicit_prompt(question: str, evidence: Iterable[EvidenceState]) -> str:
    """Prompt for implicit-change questions.

    For implicit-change questions: describe the change (max 60 words), cite
    before/after states with version labels (max 80 words each), effective_version
    is the destination version, and evidence_ids must cite only the supplied packet.
    """
    packet = tuple(evidence)
    lines = [
        "Answer from the evidence. Return ONE JSON object with keys:",
        "change, before, after, effective_version, evidence_ids.",
        "For implicit-change questions: describe the change (maximum 60 words),",
        "cite before and after states with version labels (maximum 80 words each),",
        "effective_version is the destination version, and evidence_ids must cite",
        "only the supplied evidence packet.",
        "before and after must be concise source-grounded state descriptions, at most "
        "80 words each; never copy whole documents.",
        "",
        "QUESTION:",
        question,
        "",
        "VERSIONED EVIDENCE:",
    ]
    if packet:
        lines.append(_render_evidence_packet(packet))
    else:
        lines.append("(no evidence)")
    lines.append(
        "\nReturn JSON only. Do not include Markdown fences or text outside JSON."
    )
    return "\n".join(lines)


# ── reusable validation helpers ────────────────────────────────────────────

def validate_prompt_output(
    raw: str,
    evidence: Iterable[EvidenceState],
    *,
    allow_abstention: bool = True,
) -> dict[str, object] | None:
    """Validate a raw model output against the prompt category and evidence.

    Returns the parsed JSON dict if valid, or None if invalid (including
    abstention when allow_abstention=True).
    """
    packet = tuple(evidence)
    by_id = {item.evidence_id: item for item in packet}

    # ── extract single JSON object ────────────────────────────────────────
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```\s*$", "", text)
    start = text.find("{")
    if start < 0:
        return None
    if text[:start].strip():
        return None
    depth = 0
    quoted = False
    escaped = False
    end = None
    for i in range(start, len(text)):
        ch = text[i]
        if quoted:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
            continue
        if ch == '"':
            quoted = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end is None:
        return None
    trailing = text[end:].strip()
    if trailing:
        return None
    try:
        value = json.loads(text[start:end])
    except json.JSONDecodeError:
        return None
    if not isinstance(value, dict):
        return None

    # ── required keys ────────────────────────────────────────────────────
    _KEYS = {"change", "before", "after", "effective_version", "evidence_ids"}
    if set(value) != _KEYS:
        return None

    change = value.get("change")
    before = value.get("before")
    after = value.get("after")
    version = value.get("effective_version")
    ids = value.get("evidence_ids")

    # ── types ────────────────────────────────────────────────────────────
    if not isinstance(change, str) or not change.strip():
        return None
    if not isinstance(before, (str, type(None))):
        return None
    if not isinstance(after, (str, type(None))):
        return None
    if not isinstance(version, (str, type(None))):
        return None
    if not isinstance(ids, list) or any(not isinstance(i, str) for i in ids):
        return None
    if len(ids) != len(set(ids)):
        return None  # duplicate IDs

    # ── abstention ────────────────────────────────────────────────────────
    is_abstention = change.strip() == "INSUFFICIENT_EVIDENCE"
    if is_abstention:
        if not (before is None and after is None and version is None and not ids):
            return None
        if allow_abstention:
            return None  # valid abstention — caller can decide
        # if abstentions not allowed, fall through to normal validation

    # ── evidence IDs must exist in the supplied packet ────────────────────
    if any(item not in by_id for item in ids):
        return None

    # ── category-aware transition validation ──────────────────────────────
    cited = [by_id[item] for item in ids]

    if is_abstention:
        return value  # valid abstention passed all checks

    if "ADDED" in {item.change_type for item in cited}:
        # ADDED: before must be null, after must be non-empty string
        if before is not None or not isinstance(after, str) or not after.strip():
            return None
    elif "REMOVED" in {item.change_type for item in cited}:
        # REMOVED: before must be non-empty string, after must be null
        if not isinstance(before, str) or not before.strip() or after is not None:
            return None
    elif "MODIFIED" in {item.change_type for item in cited}:
        # MODIFIED: both before and after must be non-empty distinct strings
        if not isinstance(before, str) or not before.strip():
            return None
        if not isinstance(after, str) or not after.strip():
            return None
        if _norm(before) == _norm(after):
            return None
    else:
        # UNCHANGED or UNKNOWN — both sides should be non-empty strings
        if not isinstance(before, str) or not before.strip():
            return None
        if not isinstance(after, str) or not after.strip():
            return None

    # ── word-limit checks ────────────────────────────────────────────────
    change_err = _validate_change_words(change)
    if change_err:
        return None

    before_err = _validate_state_words(before, _MAX_STATE_WORDS, "before")
    if before_err:
        return None

    after_err = _validate_state_words(after, _MAX_STATE_WORDS, "after")
    if after_err:
        return None

    # ── effective_version must be supported by cited evidence ───────────────
    if version is not None and version.strip():
        if not any(item.to_version == version for item in cited):
            return None

    return value


def validate_prompt_output_detailed(
    raw: str,
    evidence: Iterable[EvidenceState | EvidenceTransition],
    *,
    category: str | None = None,
) -> dict[str, object]:
    """Category-aware structured output validator with explicit status.

    Unlike `validate_prompt_output`, this function:
    - accepts both `EvidenceState` and `EvidenceTransition` packets;
    - distinguishes `valid_abstention` from invalid/truncated JSON;
    - allows `change=None` and `before=None` for `current`/`historical` questions;
    - returns a structured result dict with `valid`, `abstained`, `status`,
      `value`, and `errors`.
    """
    packet = tuple(evidence)
    by_id = {item.evidence_id: item for item in packet}

    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```\s*$", "", text)
    start = text.find("{")
    if start < 0:
        return {"valid": False, "abstained": False, "status": "no_json_object", "value": None, "errors": ["no_json_object"]}
    if text[:start].strip():
        return {"valid": False, "abstained": False, "status": "leading_content", "value": None, "errors": ["leading_content"]}
    depth = 0
    quoted = False
    escaped = False
    end = None
    for i in range(start, len(text)):
        ch = text[i]
        if quoted:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
            continue
        if ch == '"':
            quoted = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
            if depth < 0:
                return {"valid": False, "abstained": False, "status": "invalid_json", "value": None, "errors": ["invalid_json"]}
    if end is None:
        return {"valid": False, "abstained": False, "status": "truncated_json", "value": None, "errors": ["truncated_json"]}
    if text[end:].strip():
        return {"valid": False, "abstained": False, "status": "trailing_content", "value": None, "errors": ["trailing_content"]}
    try:
        value = json.loads(text[start:end])
    except json.JSONDecodeError:
        return {"valid": False, "abstained": False, "status": "invalid_json", "value": None, "errors": ["invalid_json"]}
    if not isinstance(value, dict):
        return {"valid": False, "abstained": False, "status": "wrong_type", "value": None, "errors": ["wrong_type"]}
    if set(value) != _KEYS:
        return {"valid": False, "abstained": False, "status": "wrong_keys", "value": None, "errors": ["wrong_keys"]}

    change = value.get("change")
    before = value.get("before")
    after = value.get("after")
    version = value.get("effective_version")
    ids = value.get("evidence_ids")

    if not isinstance(change, (str, type(None))):
        return {"valid": False, "abstained": False, "status": "invalid_change_type", "value": None, "errors": ["invalid_change_type"]}
    if not isinstance(before, (str, type(None))) or not isinstance(after, (str, type(None))):
        return {"valid": False, "abstained": False, "status": "invalid_state_type", "value": None, "errors": ["invalid_state_type"]}
    if not isinstance(version, (str, type(None))):
        return {"valid": False, "abstained": False, "status": "invalid_version_type", "value": None, "errors": ["invalid_version_type"]}
    if not isinstance(ids, list) or any(not isinstance(i, str) for i in ids):
        return {"valid": False, "abstained": False, "status": "invalid_evidence_ids", "value": None, "errors": ["invalid_evidence_ids"]}
    if len(ids) != len(set(ids)):
        return {"valid": False, "abstained": False, "status": "duplicate_evidence_ids", "value": None, "errors": ["duplicate_evidence_ids"]}

    if isinstance(change, str) and change.strip() == "INSUFFICIENT_EVIDENCE":
        if before is None and after is None and version is None and not ids:
            return {"valid": True, "abstained": True, "status": "valid_abstention", "value": value, "errors": []}
        return {"valid": False, "abstained": False, "status": "invalid_abstention_shape", "value": None, "errors": ["invalid_abstention_shape"]}

    if not ids:
        return {"valid": False, "abstained": False, "status": "missing_evidence_ids", "value": None, "errors": ["missing_evidence_ids"]}
    if any(i not in by_id for i in ids):
        return {"valid": False, "abstained": False, "status": "unknown_evidence_id", "value": None, "errors": ["unknown_evidence_id"]}
    cited = [by_id[i] for i in ids]

    errors: list[str] = []
    if category in {"current", "historical"}:
        if not isinstance(after, str) or not after.strip():
            errors.append("missing_after_state")
        if change is not None and not (isinstance(change, str) and change.strip()):
            errors.append("empty_change")
        if before is not None and not (isinstance(before, str) and before.strip()):
            errors.append("empty_before")
    else:
        if not isinstance(change, str) or not change.strip():
            errors.append("missing_change")
        kinds = {item.change_type for item in cited}
        if "ADDED" in kinds:
            if before is not None or not isinstance(after, str) or not after.strip():
                errors.append("invalid_added_shape")
        elif "REMOVED" in kinds:
            if not isinstance(before, str) or not before.strip() or after is not None:
                errors.append("invalid_removed_shape")
        elif "MODIFIED" in kinds:
            if not isinstance(before, str) or not before.strip() or not isinstance(after, str) or not after.strip():
                errors.append("invalid_modified_shape")
            elif _norm(before) == _norm(after):
                errors.append("identical_modified_states")
        else:
            if not isinstance(after, str) or not after.strip():
                errors.append("missing_after_state")

    for err in (
        _validate_change_words(change),
        _validate_state_words(before, _MAX_STATE_WORDS, "before"),
        _validate_state_words(after, _MAX_STATE_WORDS, "after"),
    ):
        if err:
            errors.append(err)

    if version is None or not version.strip():
        errors.append("missing_effective_version")
    elif not any(_evidence_to_version(item) == version for item in cited):
        errors.append("unsupported_effective_version")

    if errors:
        return {"valid": False, "abstained": False, "status": errors[0], "value": None, "errors": errors}
    return {"valid": True, "abstained": False, "status": "valid", "value": value, "errors": []}
