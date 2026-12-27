from __future__ import annotations

import json

from experiments.answering.structured import (
    EvidenceState,
    build_structured_prompt,
    generate_with_bounded_repair,
    parse_structured_output,
)


def _item(
    *,
    kind: str = "MODIFIED",
    before: str = "data=upload_bytes()",
    after: str = "content=upload_bytes()",
) -> EvidenceState:
    return EvidenceState(
        evidence_id="ev-1",
        from_version="0.15.4",
        to_version="0.23.0",
        change_type=kind,  # type: ignore[arg-type]
        before_text=before,
        after_text=after,
        source="docs/async.md",
    )


def _object(**overrides: object) -> str:
    value: dict[str, object] = {
        "change": "Request body argument changed.",
        "before": "data=upload_bytes()",
        "after": "content=upload_bytes()",
        "effective_version": "0.23.0",
        "evidence_ids": ["ev-1"],
    }
    value.update(overrides)
    return json.dumps(value)


def test_prompt_keeps_temporal_sides_and_does_not_accept_expected_answer() -> None:
    prompt = build_structured_prompt("What changed?", [_item()])
    assert "BEFORE (0.15.4): data=upload_bytes()" in prompt
    assert "AFTER (0.23.0): content=upload_bytes()" in prompt
    assert "expected_answer" not in prompt
    assert "at most 80 words each" in prompt


def test_valid_answer_requires_supported_states_version_and_evidence_id() -> None:
    result = parse_structured_output(_object(), [_item()])
    assert result.valid
    assert result.status == "valid"
    assert result.answer.effective_version == "0.23.0"


def test_truncated_json_is_not_salvaged_as_a_complete_answer() -> None:
    result = parse_structured_output('{"change":"incomplete"', [_item()])
    assert not result.valid
    assert result.status == "truncated_json"
    assert result.answer.abstained


def test_repair_is_limited_to_one_retry_and_cannot_return_unsupported_id() -> None:
    calls: list[str] = []

    def generate(prompt: str) -> str:
        calls.append(prompt)
        if len(calls) == 1:
            return '{"change":"truncated"'
        return _object(evidence_ids=["invented-id"])

    result = generate_with_bounded_repair("What changed?", [_item()], generate)
    assert len(calls) == 2
    assert result.valid
    assert result.status == "valid_abstention_after_repair"
    assert result.answer.abstained
    assert "expected_answer" not in calls[0]
    assert "expected_answer" not in calls[1]


def test_repair_can_reformat_once_when_result_is_grounded() -> None:
    calls = 0

    def generate(_: str) -> str:
        nonlocal calls
        calls += 1
        return '{"change":"truncated"' if calls == 1 else _object()

    result = generate_with_bounded_repair("What changed?", [_item()], generate)
    assert calls == 2
    assert result.valid
    assert result.status == "valid"
    assert result.attempts == 2
    assert result.answer.after == "content=upload_bytes()"


def test_wrong_transition_shape_is_rejected_as_in_q18_removal_failure() -> None:
    removed = _item(kind="REMOVED", before="exclude_docs", after="")
    result = parse_structured_output(
        _object(before="exclude_docs", after="draft_docs", effective_version="0.23.0"),
        [removed],
    )
    assert not result.valid
    assert result.status == "invalid_transition_state"
    assert result.answer.abstained


def test_duplicate_before_after_for_modified_delta_is_rejected_as_in_q15() -> None:
    result = parse_structured_output(
        _object(before="same rule selector", after="same rule selector"),
        [_item(before="same rule selector", after="same rule selector")],
    )
    assert not result.valid
    assert result.status == "invalid_transition_state"


def test_unknown_version_and_duplicate_or_unknown_ids_are_rejected() -> None:
    assert parse_structured_output(_object(effective_version="9.9"), [_item()]).status == "unsupported_effective_version"
    assert parse_structured_output(_object(evidence_ids=["ev-1", "ev-1"]), [_item()]).status == "duplicate_evidence_ids"
    assert parse_structured_output(_object(evidence_ids=["other"]), [_item()]).status == "unknown_evidence_id"


def test_abstention_has_exact_schema_and_needs_no_citation() -> None:
    raw = json.dumps({
        "change": "INSUFFICIENT_EVIDENCE",
        "before": None,
        "after": None,
        "effective_version": None,
        "evidence_ids": [],
    })
    result = parse_structured_output(raw, [_item()])
    assert result.valid
    assert result.status == "valid_abstention"
    assert result.answer.abstained

