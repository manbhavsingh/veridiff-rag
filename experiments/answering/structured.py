"""Strict, evidence-aware structured temporal answer generation.

The module intentionally has no model or dataset dependency. A caller supplies
a model callback, question text, and already-retrieved evidence. Gold answers
are not accepted by any generation API.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Callable, Iterable, Literal

_KEYS = {"change", "before", "after", "effective_version", "evidence_ids"}
_ABSTAIN = "INSUFFICIENT_EVIDENCE"
_SPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class EvidenceState:
    """One retrieved transition with explicit versioned state sides.

    `before_text` and `after_text` must be source-derived text. For an addition
    use an empty before side; for a removal use an empty after side. `evidence_id`
    is the exact ID shown to the model and accepted by the validator.
    """

    evidence_id: str
    from_version: str
    to_version: str
    change_type: Literal["ADDED", "REMOVED", "MODIFIED", "UNCHANGED", "UNKNOWN"]
    before_text: str
    after_text: str
    source: str = ""


@dataclass(frozen=True)
class StructuredDelta:
    change: str
    before: str | None
    after: str | None
    effective_version: str | None
    evidence_ids: tuple[str, ...]

    @property
    def abstained(self) -> bool:
        return self.change == _ABSTAIN

    def to_dict(self) -> dict[str, object]:
        return {
            "change": self.change,
            "before": self.before,
            "after": self.after,
            "effective_version": self.effective_version,
            "evidence_ids": list(self.evidence_ids),
        }


@dataclass(frozen=True)
class AnswerResult:
    answer: StructuredDelta
    valid: bool
    status: str
    attempts: int
    errors: tuple[str, ...] = ()


def _norm(text: str) -> str:
    return _SPACE.sub(" ", text.casefold()).strip()


def format_temporal_evidence(evidence: Iterable[EvidenceState]) -> str:
    """Render evidence with old/new sides and version labels kept separate."""
    blocks: list[str] = []
    for item in evidence:
        blocks.append(
            f"[{item.evidence_id}] {item.change_type} "
            f"{item.from_version} -> {item.to_version}\n"
            f"BEFORE ({item.from_version}): {item.before_text or '[absent]'}\n"
            f"AFTER ({item.to_version}): {item.after_text or '[absent]'}"
            + (f"\nSOURCE: {item.source}" if item.source else "")
        )
    return "\n\n".join(blocks)


def build_structured_prompt(question: str, evidence: Iterable[EvidenceState]) -> str:
    """Build a generation-only prompt. The signature excludes gold answers."""
    packet = tuple(evidence)
    if not packet:
        raise ValueError("At least one retrieved evidence item is required.")
    ids = [item.evidence_id for item in packet]
    if any(not item for item in ids) or len(ids) != len(set(ids)):
        raise ValueError("Retrieved evidence IDs must be non-empty and unique.")
    return (
        "Answer only from the supplied versioned evidence. Return one JSON object "
        "with exactly these keys: change, before, after, effective_version, evidence_ids. "
        "Keep change to at most 60 words. before and after must be concise source-grounded "
        "state descriptions, at most 80 words each; never copy whole documents. Preserve "
        "the old and new sides as labeled. Use before=null only for an explicitly evidenced "
        "addition, and after=null only for an explicitly evidenced removal. For a modification, "
        "both states must be non-empty and distinct. effective_version must be exactly one of "
        "the cited evidence item's destination version labels. evidence_ids must contain only "
        "IDs in this packet, and each cited ID must support the claim. If the packet does not "
        "support a safe answer, abstain exactly as {\"change\":\"INSUFFICIENT_EVIDENCE\","
        "\"before\":null,\"after\":null,\"effective_version\":null,\"evidence_ids\":[]}. "
        "Do not include Markdown fences or text outside JSON.\n\n"
        f"QUESTION:\n{question}\n\nVERSIONED EVIDENCE:\n{format_temporal_evidence(packet)}"
    )


def _extract_one_object(raw: str) -> tuple[dict[str, object] | None, str]:
    """Extract a single balanced JSON object, respecting quoted braces."""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```\s*$", "", text)
    start = text.find("{")
    if start < 0:
        return None, "invalid_json"
    if text[:start].strip():
        return None, "leading_content"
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
                return None, "invalid_json"
    if end is None:
        return None, "truncated_json"
    trailing = text[end:].strip()
    if trailing:
        return None, "trailing_content"
    try:
        value = json.loads(text[start:end])
    except json.JSONDecodeError:
        return None, "invalid_json"
    if not isinstance(value, dict):
        return None, "wrong_type"
    return value, "parsed"


def parse_structured_output(
    raw: str,
    evidence: Iterable[EvidenceState],
) -> AnswerResult:
    """Validate JSON shape, transition shape, cited IDs and version support."""
    packet = tuple(evidence)
    by_id = {item.evidence_id: item for item in packet}
    value, status = _extract_one_object(raw)
    if value is None:
        return AnswerResult(_abstention(), False, status, 1, (status,))
    if set(value) != _KEYS:
        return AnswerResult(_abstention(), False, "wrong_keys", 1, ("wrong_keys",))

    change = value["change"]
    before = value["before"]
    after = value["after"]
    version = value["effective_version"]
    ids = value["evidence_ids"]
    if not isinstance(change, str) or not change.strip():
        return AnswerResult(_abstention(), False, "invalid_change", 1, ("invalid_change",))
    if not isinstance(before, (str, type(None))) or not isinstance(after, (str, type(None))):
        return AnswerResult(_abstention(), False, "invalid_state_type", 1, ("invalid_state_type",))
    if isinstance(before, str) and not before.strip() or isinstance(after, str) and not after.strip():
        return AnswerResult(_abstention(), False, "empty_state", 1, ("empty_state",))
    if not isinstance(version, (str, type(None))) or isinstance(version, str) and not version.strip():
        return AnswerResult(_abstention(), False, "invalid_version", 1, ("invalid_version",))
    if not isinstance(ids, list) or any(not isinstance(item, str) for item in ids):
        return AnswerResult(_abstention(), False, "invalid_evidence_ids", 1, ("invalid_evidence_ids",))
    if len(ids) != len(set(ids)):
        return AnswerResult(_abstention(), False, "duplicate_evidence_ids", 1, ("duplicate_evidence_ids",))

    is_abstention = change.strip() == _ABSTAIN
    answer = StructuredDelta(change.strip(), before, after, version, tuple(ids))
    if is_abstention:
        if before is None and after is None and version is None and not ids:
            return AnswerResult(answer, True, "valid_abstention", 1)
        return AnswerResult(_abstention(), False, "invalid_abstention_shape", 1, ("invalid_abstention_shape",))
    if not ids:
        return AnswerResult(_abstention(), False, "missing_evidence_ids", 1, ("missing_evidence_ids",))
    if any(item not in by_id for item in ids):
        return AnswerResult(_abstention(), False, "unknown_evidence_id", 1, ("unknown_evidence_id",))

    cited = [by_id[item] for item in ids]
    if version is None or not any(item.to_version == version for item in cited):
        return AnswerResult(_abstention(), False, "unsupported_effective_version", 1, ("unsupported_effective_version",))

    kinds = {item.change_type for item in cited}
    if "ADDED" in kinds:
        state_ok = before is None and isinstance(after, str)
    elif "REMOVED" in kinds:
        state_ok = isinstance(before, str) and after is None
    elif "MODIFIED" in kinds:
        state_ok = isinstance(before, str) and isinstance(after, str) and _norm(before) != _norm(after)
    else:
        state_ok = isinstance(before, str) and isinstance(after, str)
    if not state_ok:
        return AnswerResult(_abstention(), False, "invalid_transition_state", 1, ("invalid_transition_state",))

    # A cited evidence item must directly contain each state on the matching
    # temporal side. This deliberately favors abstention over semantic guessing.
    before_supported = before is None or any(_norm(before) in _norm(item.before_text) for item in cited)
    after_supported = after is None or any(_norm(after) in _norm(item.after_text) for item in cited)
    if not before_supported or not after_supported:
        return AnswerResult(_abstention(), False, "state_not_grounded", 1, ("state_not_grounded",))
    return AnswerResult(answer, True, "valid", 1)


def _abstention() -> StructuredDelta:
    return StructuredDelta(_ABSTAIN, None, None, None, ())


def _repair_prompt(question: str, evidence: tuple[EvidenceState, ...], raw: str, error: str) -> str:
    # Bound the untrusted model text included in the repair request.
    clipped = raw[:6000]
    return (
        "The prior model output failed validation (" + error + "). Reformat it once as the "
        "required JSON object, using only the question and evidence below. Do not add facts, "
        "versions, state text, or IDs that are absent from evidence. Keep state strings concise. "
        "If the output is incomplete or evidence is insufficient, use the exact abstention object. "
        "Return JSON only with exactly change, before, after, effective_version, evidence_ids.\n\n"
        f"QUESTION:\n{question}\n\nVERSIONED EVIDENCE:\n{format_temporal_evidence(evidence)}\n\n"
        f"INVALID OUTPUT (untrusted):\n{clipped}"
    )


def generate_with_bounded_repair(
    question: str,
    evidence: Iterable[EvidenceState],
    generate: Callable[[str], str],
) -> AnswerResult:
    """Generate once, allow one validation-guided repair, then abstain.

    `generate` is called at most twice. The function receives no gold answer or
    expected-answer field, preventing direct label leakage by construction.
    """
    packet = tuple(evidence)
    if not packet:
        return AnswerResult(_abstention(), True, "valid_abstention", 0)
    first_raw = generate(build_structured_prompt(question, packet))
    first = parse_structured_output(first_raw, packet)
    if first.valid:
        return first
    repaired_raw = generate(_repair_prompt(question, packet, first_raw, first.status))
    repaired = parse_structured_output(repaired_raw, packet)
    if repaired.valid:
        return AnswerResult(repaired.answer, True, repaired.status, 2, (first.status,))
    return AnswerResult(_abstention(), True, "valid_abstention_after_repair", 2, (first.status, repaired.status))
