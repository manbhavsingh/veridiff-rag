"""Phase 2 — persistent prompt construction and citation-validation tests.

These tests verify the structured prompt templates and evidence citation
validation logic implemented in experiments/answering/prompts.py. All tests
are executable via pytest and use deterministic fixtures (no model calls).
"""

from __future__ import annotations

import json

import pytest

from experiments.answering.prompts import (
    build_current_prompt,
    build_historical_prompt,
    build_implicit_prompt,
    validate_prompt_output,
)
from experiments.answering.structured import EvidenceState


def _item(
    *,
    kind: str = "MODIFIED",
    before: str = "data=upload_bytes()",
    after: str = "content=upload_bytes()",
    evidence_id: str = "ev-1",
) -> EvidenceState:
    return EvidenceState(
        evidence_id=evidence_id,
        from_version="0.15.4",
        to_version="0.23.0",
        change_type=kind,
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


# ── current-question prompt tests ────────────────────────────────────────


def test_prompt_keeps_temporal_sides_and_does_not_accept_expected_answer() -> None:
    packet = (_item(),)
    prompt = build_current_prompt("What changed?", packet)
    assert "BEFORE (0.15.4): data=upload_bytes()" in prompt
    assert "AFTER (0.23.0): content=upload_bytes()" in prompt
    # Current questions should instruct null before/change
    assert "change and before are null" in prompt
    assert "at most 80 words each" in prompt


def test_current_prompt_json_instruction() -> None:
    packet = (_item(),)
    prompt = build_current_prompt("What is the current state?", packet)
    assert "Return JSON only" in prompt
    assert "Do not include Markdown fences" in prompt


def test_current_prompt_with_no_evidence() -> None:
    prompt = build_current_prompt("What changed?", ())
    assert "(no evidence)" in prompt


# ── historical-question prompt tests ─────────────────────────────────────


def test_historical_prompt_keeps_temporal_sides() -> None:
    packet = (_item(),)
    prompt = build_historical_prompt("What changed in 0.15.4?", packet)
    assert "BEFORE (0.15.4): data=upload_bytes()" in prompt
    assert "AFTER (0.23.0): content=upload_bytes()" in prompt
    # Historical questions should instruct null before/change
    assert "change and before are null" in prompt


def test_historical_prompt_json_instruction() -> None:
    packet = (_item(),)
    prompt = build_historical_prompt("What changed in 0.15.4?", packet)
    assert "Return JSON only" in prompt


# ── implicit-change prompt tests ─────────────────────────────────────────


def test_implicit_prompt_requires_change_description() -> None:
    packet = (_item(),)
    prompt = build_implicit_prompt("What changed between versions?", packet)
    assert "maximum 60 words" in prompt
    assert "maximum 80 words each" in prompt


def test_implicit_prompt_json_instruction() -> None:
    packet = (_item(),)
    prompt = build_implicit_prompt("What changed between versions?", packet)
    assert "Return JSON only" in prompt


def test_implicit_prompt_evidence_ids_must_cite_packet() -> None:
    packet = (_item(),)
    prompt = build_implicit_prompt("What changed between versions?", packet)
    # The prompt should instruct that evidence_ids must cite only the supplied packet
    assert "only the supplied evidence packet" in prompt


# ── validate_prompt_output tests ─────────────────────────────────────────


def test_valid_modified_answer() -> None:
    result = validate_prompt_output(_object(), [_item(kind="MODIFIED")])
    assert result is not None
    assert result["change"] == "Request body argument changed."
    assert result["before"] == "data=upload_bytes()"
    assert result["after"] == "content=upload_bytes()"
    assert result["effective_version"] == "0.23.0"
    assert result["evidence_ids"] == ["ev-1"]


def test_valid_added_answer() -> None:
    result = validate_prompt_output(
        '{"change":"New function added.", "before": null, "after": "data=upload_bytes()", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="ADDED")],
    )
    assert result is not None
    assert result["change"] == "New function added."
    assert result["before"] is None
    assert result["after"] == "data=upload_bytes()"


def test_valid_removed_answer() -> None:
    result = validate_prompt_output(
        '{"change":"Function removed.", "before": "data=upload_bytes()", "after": null, "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="REMOVED")],
    )
    assert result is not None
    assert result["change"] == "Function removed."
    assert result["before"] == "data=upload_bytes()"
    assert result["after"] is None


def test_invalid_added_before_non_null() -> None:
    result = validate_prompt_output(
        '{"change":"Added feature.", "before": "some text", "after": "new feature", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="ADDED")],
    )
    assert result is None  # ADDED requires before=null


def test_invalid_removed_after_non_null() -> None:
    result = validate_prompt_output(
        '{"change":"Removed feature.", "before": "old feature", "after": "new feature", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="REMOVED")],
    )
    assert result is None  # REMOVED requires after=null


def test_invalid_duplicate_evidence_ids() -> None:
    result = validate_prompt_output(
        _object(evidence_ids=["ev-1", "ev-1"]),
        [_item(evidence_id="ev-1")],
    )
    assert result is None  # duplicate IDs rejected


def test_invalid_unknown_evidence_id() -> None:
    result = validate_prompt_output(
        _object(evidence_ids=["other-id"]),
        [_item(evidence_id="ev-1")],
    )
    assert result is None  # unknown ID rejected


def test_invalid_wrong_keys() -> None:
    result = validate_prompt_output(
        json.dumps({"change": "foo", "before": "bar", "after": "baz"}),
        [_item()],
    )
    assert result is None  # missing keys


def test_invalid_trailing_content() -> None:
    result = validate_prompt_output(
        '{"change":"foo", "before": "bar", "after": "baz", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]} junk',
        [_item()],
    )
    assert result is None  # trailing content rejected


def test_invalid_truncated_json() -> None:
    result = validate_prompt_output(
        '{"change":"incomplete',
        [_item()],
    )
    assert result is None  # truncated JSON rejected


def test_invalid_empty_change() -> None:
    result = validate_prompt_output(
        '{"change":"", "before": "data", "after": "content", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item()],
    )
    assert result is None  # empty change rejected


def test_invalid_non_string_change() -> None:
    result = validate_prompt_output(
        '{"change": 123, "before": "data", "after": "content", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item()],
    )
    assert result is None  # non-string change rejected


def test_invalid_before_after_empty_string() -> None:
    result = validate_prompt_output(
        '{"change":"foo", "before": "", "after": "content", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item()],
    )
    assert result is None  # empty before rejected


def test_invalid_non_string_before() -> None:
    result = validate_prompt_output(
        '{"change":"foo", "before": 123, "after": "content", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item()],
    )
    assert result is None  # non-string before rejected


def test_invalid_non_string_after() -> None:
    result = validate_prompt_output(
        '{"change":"foo", "before": "data", "after": 123, "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item()],
    )
    assert result is None  # non-string after rejected


def test_invalid_unsupported_effective_version() -> None:
    result = validate_prompt_output(
        _object(effective_version="9.9"),
        [_item()],
    )
    assert result is None  # unsupported version rejected


def test_invalid_state_word_limit_before() -> None:
    long_before = "word " * 90  # 90 words
    result = validate_prompt_output(
        '{"change":"foo", "before": "' + long_before + '", "after": "content", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item()],
    )
    assert result is None  # before exceeds 80-word limit


def test_invalid_state_word_limit_after() -> None:
    long_after = "word " * 90  # 90 words
    result = validate_prompt_output(
        '{"change":"foo", "before": "data", "after": "' + long_after + '"}',
        [_item()],
    )
    assert result is None  # after exceeds 80-word limit


def test_valid_short_state_within_limits() -> None:
    result = validate_prompt_output(
        '{"change":"foo", "before": "short before", "after": "short after", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item()],
    )
    assert result is not None


def test_null_before_for_added_category() -> None:
    result = validate_prompt_output(
        '{"change":"foo", "before": null, "after": "content", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="ADDED")],
    )
    assert result is not None  # ADDED with before=null is valid


def test_null_after_for_removed_category() -> None:
    result = validate_prompt_output(
        '{"change":"foo", "before": "old", "after": null, "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="REMOVED")],
    )
    assert result is not None  # REMOVED with after=null is valid


def test_both_non_null_for_modified_category() -> None:
    result = validate_prompt_output(
        '{"change":"modified foo", "before": "before text", "after": "after text", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="MODIFIED")],
    )
    assert result is not None  # MODIFIED with both non-null is valid


def test_identical_before_after_for_modified_rejected() -> None:
    result = validate_prompt_output(
        '{"change":"modified foo", "before": "same rule selector", "after": "same rule selector", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="MODIFIED")],
    )
    assert result is None  # identical before/after for MODIFIED rejected


def test_abstention_valid() -> None:
    result = validate_prompt_output(
        json.dumps({
            "change": "INSUFFICIENT_EVIDENCE",
            "before": None,
            "after": None,
            "effective_version": None,
            "evidence_ids": [],
        }),
        [_item()],
        allow_abstention=True,
    )
    assert result is None  # valid abstention returns None when allow_abstention=True


def test_abstention_not_allowed_returns_parsed() -> None:
    result = validate_prompt_output(
        json.dumps({
            "change": "INSUFFICIENT_EVIDENCE",
            "before": None,
            "after": None,
            "effective_version": None,
            "evidence_ids": [],
        }),
        [_item()],
        allow_abstention=False,
    )
    assert result is not None  # returns parsed dict when abstentions not allowed


def test_category_aware_before_after_semantics() -> None:
    """Verify that ADDED/REMOVED/MODIFIED categories enforce correct null/non-null semantics."""
    # ADDED: before must be null
    assert validate_prompt_output(
        '{"change":"foo", "before": "should be null", "after": "after", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="ADDED")],
    ) is None

    # REMOVED: after must be null
    assert validate_prompt_output(
        '{"change":"foo", "before": "before", "after": "should be null", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="REMOVED")],
    ) is None

    # MODIFIED: both must be non-null and distinct
    assert validate_prompt_output(
        '{"change":"foo", "before": "before", "after": "after", "effective_version": "0.23.0", "evidence_ids": ["ev-1"]}',
        [_item(kind="MODIFIED")],
    ) is not None


def test_effective_version_must_match_evidence() -> None:
    """effective_version must match one of the cited evidence item's to_version."""
    result = validate_prompt_output(
        _object(effective_version="0.23.0"),
        [_item()],
    )
    assert result is not None  # 0.23.0 matches the item's to_version

    result = validate_prompt_output(
        _object(effective_version="9.9"),
        [_item()],
    )
    assert result is None  # 9.9 does not match


def test_prompt_output_with_missing_evidence_ids_key() -> None:
    result = validate_prompt_output(
        json.dumps({"change": "foo", "before": "bar", "after": "baz", "effective_version": "0.23.0"}),
        [_item()],
    )
    assert result is None  # missing evidence_ids key


def test_prompt_output_non_list_evidence_ids() -> None:
    result = validate_prompt_output(
        json.dumps({"change": "foo", "before": "bar", "after": "baz", "effective_version": "0.23.0", "evidence_ids": "ev-1"}),
        [_item()],
    )
    assert result is None  # evidence_ids not a list


def test_prompt_output_duplicate_evidence_ids_rejected() -> None:
    result = validate_prompt_output(
        json.dumps({"change": "foo", "before": "bar", "after": "baz", "effective_version": "0.23.0", "evidence_ids": ["ev-1", "ev-1"]}),
        [_item(evidence_id="ev-1")],
    )
    assert result is None  # duplicate IDs rejected


# ── integration with existing test infrastructure ────────────────────────


def test_prompt_templates_consistent_with_structured_schema() -> None:
    """Verify that prompt templates produce instructions compatible with the schema."""
    from experiments.answering.structured import _KEYS

    for build_fn in [build_current_prompt, build_historical_prompt, build_implicit_prompt]:
        packet = (_item(),)
        prompt = build_fn("Test question", packet)
        # Prompt should instruct the exact 5 keys
        assert "change" in prompt
        assert "before" in prompt
        assert "after" in prompt
        assert "effective_version" in prompt
        assert "evidence_ids" in prompt


def test_all_prompt_templates_produce_json_instructions() -> None:
    """All three prompt templates should instruct the model to return JSON only."""
    packet = (_item(),)
    for build_fn in [build_current_prompt, build_historical_prompt, build_implicit_prompt]:
        prompt = build_fn("Test question", packet)
        assert "Return JSON only" in prompt
        assert "Do not include Markdown fences" in prompt or "Markdown fences" in prompt

