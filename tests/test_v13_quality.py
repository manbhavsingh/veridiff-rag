"""Unit tests for V13 query-aware windowing, focused diffs, and multi-metric evaluation."""

from __future__ import annotations

from experiments.answering.reconstruction import (
    EvidenceTransition,
    SourceProvenance,
    StateText,
    compute_focused_diff,
    extract_relevant_window,
    format_transitions_v13,
)
from experiments.evaluation.metrics import (
    check_temporal_leakage,
    core_recall,
    evaluate_predictions,
    identifier_recall,
    repo_cluster_bootstrap_ci,
    semantic_version_match,
    token_f1,
)


def test_extract_relevant_window_finds_late_directive() -> None:
    padding = "\n".join(f"Unrelated filler line {i} about generic configuration." for i in range(120))
    needle = ".. deprecated:: 5.1\n   Overriding existing converters with register_converter() is deprecated.\n"
    text = f"{padding}\n\n{needle}\n\n{padding[:200]}"
    win = extract_relevant_window(
        text,
        "What deprecation applies to overriding converters with register_converter()?",
        max_chars=450,
    )
    assert "deprecated" in win.lower()
    assert "register_converter" in win
    assert len(win) <= 500


def test_compute_focused_diff_surfaces_changed_symbol() -> None:
    old = "\n".join([f"Line {i} unchanged." for i in range(30)] + ["autoretry_for = ()", "Line 31 unchanged."])
    new = "\n".join(
        [f"Line {i} unchanged." for i in range(30)]
        + ["autoretry_for = ()", "dont_autoretry_for = ()", "Line 31 unchanged."]
    )
    diff = compute_focused_diff(old, new, context_lines=1, max_chars=800)
    assert "+dont_autoretry_for = ()" in diff
    assert "Line 5 unchanged." not in diff


def test_format_transitions_v13_uses_focused_diff() -> None:
    old = "\n".join([f"intro {i}" for i in range(25)] + ["render_template('a.html', name=name)"])
    new = "\n".join([f"intro {i}" for i in range(25)] + ["render_template('a.html', person=name)"])
    t = EvidenceTransition(
        evidence_id="e1",
        doc_id="flask_quickstart_templates",
        from_version_label="3.0.0",
        to_version_label="3.1.0",
        change_type="MODIFIED",
        before=StateText("PRESENT", old, SourceProvenance("d", "v1", "3.0.0", "Templates")),
        after=StateText("PRESENT", new, SourceProvenance("d", "v2", "3.1.0", "Templates")),
    )
    rendered = format_transitions_v13([t], query="template context keyword change")
    assert "Changed lines (diff):" in rendered
    assert "-render_template('a.html', name=name)" in rendered
    assert "+render_template('a.html', person=name)" in rendered


def test_multi_metric_evaluator() -> None:
    assert token_f1("True.", "True.") == 1.0
    assert core_recall("The default value documented is True.", "True.") == 1.0
    assert identifier_recall("Added Task.dont_autoretry_for in 5.3.0.", "Task.dont_autoretry_for was added.") == 1.0
    assert semantic_version_match("Version 2.0", "v2.0.0") is True
    assert semantic_version_match("v5.2", "5.2") is True
    assert semantic_version_match("4.2", "5.2") is False
    assert check_temporal_leakage("In Django 5.2 this was deprecated.", ["5.2"]) == ["5.2"]
    assert check_temporal_leakage("In Django 4.2 converters were registered normally.", ["5.0", "5.2"]) == []

    ci = repo_cluster_bootstrap_ci({"a": [0.2, 0.4], "b": [0.6, 0.8]}, n_draws=500, seed=42)
    assert 0.0 <= ci[0] <= ci[1] <= 1.0

    summary = evaluate_predictions([
        {
            "repo": "django",
            "pred_text": "register_converter() deprecation in 5.1",
            "gold_text": "Overriding converters with register_converter() is deprecated in 5.1.",
            "pred_version": "5.2",
            "gold_version": "5.2",
            "json_valid": True,
            "future_versions": [],
        },
        {
            "repo": "numpy",
            "pred_text": "Uses vstack instead of row_stack.",
            "gold_text": "row_stack was removed; use vstack.",
            "pred_version": "2.0.0",
            "gold_version": "v2.0.0",
            "json_valid": True,
            "future_versions": [],
        },
    ])
    assert summary["json_valid"] == "2/2"
    assert summary["exact_version_accuracy"] == "1/2"
    assert summary["semantic_version_accuracy"] == "2/2"
    assert summary["temporal_leakage_count"] == 0
    assert summary["mean_identifier_recall"] == 1.0
