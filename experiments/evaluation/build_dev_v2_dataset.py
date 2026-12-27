#!/usr/bin/env python3
"""Build and strictly verify data/external_pilot/questions.dev_v2.jsonl (N=36).

Additive expansion of the development split ONLY (django, flask, sqlalchemy).
- Keeps original questions.dev.jsonl (N=9) untouched for V10-V13 comparability.
- Never reads or references held-out repos (celery, pytest, numpy).
- Programmatically asserts every single gold quote exists verbatim in its
  exact snapshot file and that valid_from timestamps match manifest.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

MANIFEST_PATH = ROOT / "data" / "external_pilot" / "manifest.json"
ORIG_DEV_PATH = ROOT / "data" / "external_pilot" / "questions.dev.jsonl"
OUT_PATH = ROOT / "data" / "external_pilot" / "questions.dev_v2.jsonl"

ALLOWED_DEV_DOCS = {
    "django_url_dispatch",
    "flask_quickstart_templates",
    "sqlalchemy_select_attributes",
}


def _norm(s: str) -> str:
    return " ".join(s.casefold().split())


def _chunk_q(
    query_id: str,
    category: str,
    question: str,
    expected_answer: str,
    doc_id: str,
    version_label: str,
    section_path: str,
    quote: str,
    valid_from: str,
) -> dict[str, Any]:
    return {
        "query_id": query_id,
        "category": category,
        "question": question,
        "expected_answer": expected_answer,
        "document_id": doc_id,
        "target_version_label": version_label,
        "target_valid_time": valid_from,
        "status": "draft",
        "annotation_status": "verified_verbatim",
        "gold_evidence": [
            {
                "evidence_type": "chunk",
                "document_id": doc_id,
                "version_label": version_label,
                "section_path": section_path,
                "quote": quote,
            }
        ],
    }


def _delta_q(
    query_id: str,
    question: str,
    expected_answer: str,
    doc_id: str,
    from_ver: str,
    to_ver: str,
    change_type: str,
    old_quote: str,
    new_quote: str,
    valid_from: str,
) -> dict[str, Any]:
    return {
        "query_id": query_id,
        "category": "implicit_change",
        "question": question,
        "expected_answer": expected_answer,
        "document_id": doc_id,
        "target_version_label": to_ver,
        "target_valid_time": valid_from,
        "status": "draft",
        "annotation_status": "verified_verbatim",
        "gold_evidence": [
            {
                "evidence_type": "delta",
                "document_id": doc_id,
                "from_version_label": from_ver,
                "to_version_label": to_ver,
                "change_type": change_type,
                "old_quote": old_quote,
                "new_quote": new_quote,
            }
        ],
    }


def main() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    snaps: dict[tuple[str, str], str] = {}
    times: dict[tuple[str, str], str] = {}
    for d in manifest["documents"]:
        if d["doc_id"] not in ALLOWED_DEV_DOCS:
            continue
        assert d.get("split") == "development"
        for v in d["versions"]:
            key = (d["doc_id"], v["version_label"])
            snaps[key] = (ROOT / v["snapshot_path"]).read_text(encoding="utf-8-sig")
            times[key] = v["valid_from"]

    # Preserve all 9 original dev questions unchanged.
    orig = [json.loads(l) for l in ORIG_DEV_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(orig) == 9

    extra: list[dict[str, Any]] = [
        # --- DJANGO (9 additional -> 12 total) ---
        _chunk_q(
            "django_root_urlconf_setting_current", "current",
            "In Django 5.2, which setting ordinarily determines the root URLconf module?",
            "The ROOT_URLCONF setting ordinarily determines the root URLconf module, unless overridden by request.urlconf.",
            "django_url_dispatch", "5.2", "How Django processes a request",
            "Django determines the root URLconf module to use. Ordinarily,\n   this is the value of the :setting:`ROOT_URLCONF` setting",
            times[("django_url_dispatch", "5.2")],
        ),
        _chunk_q(
            "django_default_path_converter_current", "current",
            "In Django 5.2, what is the default path converter if none is specified in a URL expression?",
            "str is the default path converter and matches any non-empty string excluding '/'.",
            "django_url_dispatch", "5.2", "Path converters",
            "* ``str`` - Matches any non-empty string, excluding the path separator, ``'/'``.\n  This is the default if a converter isn't included in the expression.",
            times[("django_url_dispatch", "5.2")],
        ),
        _chunk_q(
            "django_int_converter_historical", "historical",
            "In Django 4.2, what does the int path converter match and return?",
            "It matches zero or any positive integer and returns an int.",
            "django_url_dispatch", "4.2", "Path converters",
            "* ``int`` - Matches zero or any positive integer. Returns an ``int``.",
            times[("django_url_dispatch", "4.2")],
        ),
        _chunk_q(
            "django_re_path_current", "current",
            "In Django 5.2, which function is used instead of path() to define URL patterns with regular expressions?",
            "Use django.urls.re_path instead of path.",
            "django_url_dispatch", "5.2", "Using regular expressions",
            ":func:`~django.urls.re_path` instead of :func:`~django.urls.path`.",
            times[("django_url_dispatch", "5.2")],
        ),
        _chunk_q(
            "django_named_regex_group_historical", "historical",
            "In Django 4.2, what is the Python regular expression syntax for a named group in URL patterns?",
            "The syntax is (?P<name>pattern).",
            "django_url_dispatch", "4.2", "Using regular expressions",
            "is ``(?P<name>pattern)``, where ``name`` is the name of the group and",
            times[("django_url_dispatch", "4.2")],
        ),
        _chunk_q(
            "django_urlconf_ignores_params_current", "current",
            "In Django 5.2, does the URLconf search against GET/POST parameters or the domain name?",
            "No, it searches only the requested URL string and does not include GET/POST parameters, the domain name, or the request method.",
            "django_url_dispatch", "5.2", "What the URLconf searches against",
            "This\ndoes not include GET or POST parameters, or the domain name.",
            times[("django_url_dispatch", "5.2")],
        ),
        _chunk_q(
            "django_error_handling_vars_historical", "historical",
            "In Django 4.2, how many variables specify the default error-handling views?",
            "Four variables specify the error-handling views.",
            "django_url_dispatch", "4.2", "Error handling",
            "The views to use for these cases are specified by four variables.",
            times[("django_url_dispatch", "4.2")],
        ),
        _chunk_q(
            "django_include_urlconfs_current", "current",
            "In Django 5.2, what happens when urlpatterns includes another URLconf module?",
            "It roots a set of URLs below other URLs using include().",
            "django_url_dispatch", "5.2", "Including other URLconfs",
            'At any point, your ``urlpatterns`` can "include" other URLconf modules. This\nessentially "roots" a set of URLs below other ones.',
            times[("django_url_dispatch", "5.2")],
        ),
        _chunk_q(
            "django_named_url_pattern_chars_historical", "historical",
            "In Django 5.0, must a named URL pattern string be a valid Python identifier?",
            "No, the URL name string can contain any characters and is not restricted to valid Python names.",
            "django_url_dispatch", "5.0", "Naming URL patterns",
            "The string used for the URL name can contain any\ncharacters you like. You are not restricted to valid Python names.",
            times[("django_url_dispatch", "5.0")],
        ),

        # --- FLASK (9 additional -> 12 total) ---
        _chunk_q(
            "flask_debug_mode_current", "current",
            "In Flask 3.1.0, what two features does enabling debug mode give the development server?",
            "It automatically reloads when code changes and shows an interactive debugger in the browser.",
            "flask_quickstart_templates", "3.1.0", "Debug Mode",
            "the server will automatically reload if\ncode changes, and will show an interactive debugger in the browser",
            times[("flask_quickstart_templates", "3.1.0")],
        ),
        _chunk_q(
            "flask_html_escaping_current", "current",
            "In Flask 3.1.0, is automatic HTML escaping enabled for template rendering?",
            "Yes, automatic escaping is enabled so HTML in template variables like person is escaped.",
            "flask_quickstart_templates", "3.1.0", "Rendering Templates",
            "Automatic escaping is enabled, so if ``person`` contains HTML it will be escaped",
            times[("flask_quickstart_templates", "3.1.0")],
        ),
        _chunk_q(
            "flask_html_escaping_historical", "historical",
            "In Flask 2.2.5, which variable name did the Rendering Templates docs use to explain automatic HTML escaping?",
            "It used the variable name ``name``.",
            "flask_quickstart_templates", "2.2.5", "Rendering Templates",
            "Automatic escaping is enabled, so if ``name`` contains HTML it will be escaped",
            times[("flask_quickstart_templates", "2.2.5")],
        ),
        _delta_q(
            "flask_escaping_var_rename_implicit",
            "Which variable name changed in Flask's automatic escaping sentence between 3.0.0 and 3.1.0?",
            "The variable name changed from name to person.",
            "flask_quickstart_templates", "3.0.0", "3.1.0", "MODIFIED",
            "Automatic escaping is enabled, so if ``name`` contains HTML it will be escaped",
            "Automatic escaping is enabled, so if ``person`` contains HTML it will be escaped",
            times[("flask_quickstart_templates", "3.1.0")],
        ),
        _delta_q(
            "flask_jinja_if_var_rename_implicit",
            "How did the Jinja conditional block in Flask's hello.html quickstart example change from 3.0.0 to 3.1.0?",
            "It changed from {% if name %} / {{ name }} to {% if person %} / {{ person }}.",
            "flask_quickstart_templates", "3.0.0", "3.1.0", "MODIFIED",
            "{% if name %}\n      <h1>Hello {{ name }}!</h1>",
            "{% if person %}\n      <h1>Hello {{ person }}!</h1>",
            times[("flask_quickstart_templates", "3.1.0")],
        ),
        _delta_q(
            "flask_typo_fix_implicit",
            "What wording typo in Flask's Rendering Templates introduction was fixed between 2.2.5 and 3.0.0?",
            "The phrase 'emails, any anything else.' was corrected to 'emails, and anything else.'.",
            "flask_quickstart_templates", "2.2.5", "3.0.0", "MODIFIED",
            "emails, any anything else.",
            "emails, and anything else.",
            times[("flask_quickstart_templates", "3.0.0")],
        ),
        _chunk_q(
            "flask_url_building_func_current", "current",
            "In Flask 3.1.0, which function builds URLs to a specific function name?",
            "Use the url_for() function to build URLs.",
            "flask_quickstart_templates", "3.1.0", "URL Building",
            "To build a URL to a specific function, use the :func:`~flask.url_for` function.",
            times[("flask_quickstart_templates", "3.1.0")],
        ),
        _chunk_q(
            "flask_http_methods_default_historical", "historical",
            "In Flask 2.2.5, which HTTP method does a route answer to by default?",
            "By default, a route only answers to GET requests.",
            "flask_quickstart_templates", "2.2.5", "HTTP Methods",
            "By default, a route only answers to ``GET`` requests.",
            times[("flask_quickstart_templates", "2.2.5")],
        ),
        _chunk_q(
            "flask_sessions_signing_historical", "historical",
            "In Flask 3.0.0, how are session cookies secured against tampering?",
            "Sessions are implemented on top of cookies and signed cryptographically using secret_key.",
            "flask_quickstart_templates", "3.0.0", "Sessions",
            "implemented on top of cookies for you and signs the cookies cryptographically.",
            times[("flask_quickstart_templates", "3.0.0")],
        ),

        # --- SQLALCHEMY (9 additional -> 12 total) ---
        _chunk_q(
            "sqlalchemy_bundle_current", "current",
            "In SQLAlchemy 2.0.40, what is the purpose of the ORM Bundle construct?",
            "Bundle is an extensible ORM-only construct that groups sets of column expressions in result rows.",
            "sqlalchemy_select_attributes", "2.0.40", "Grouping Selected Attributes with Bundles",
            "The :class:`_orm.Bundle` construct is an extensible ORM-only construct that\nallows sets of column expressions to be grouped in result rows::",
            times[("sqlalchemy_select_attributes", "2.0.40")],
        ),
        _chunk_q(
            "sqlalchemy_aliased_current", "current",
            "In SQLAlchemy 2.0.40, which construct creates a SQL alias of an ORM entity?",
            "Use the aliased construct against a mapped class.",
            "sqlalchemy_select_attributes", "2.0.40", "Selecting ORM Aliases",
            "to create a\nSQL alias of an ORM entity is achieved using the :func:`_orm.aliased`\nconstruct against a mapped class::",
            times[("sqlalchemy_select_attributes", "2.0.40")],
        ),
        _chunk_q(
            "sqlalchemy_subquery_typo_historical", "historical",
            "In SQLAlchemy 2.0.20, what class reference typo appeared in Selecting Entities from Subqueries?",
            "It misspelled _sql.Subquery as _sql.Subuqery.",
            "sqlalchemy_select_attributes", "2.0.20", "Selecting Entities from Subqueries",
            "can be used with any :class:`_sql.Subuqery` construct that comes from a",
            times[("sqlalchemy_select_attributes", "2.0.20")],
        ),
        _delta_q(
            "sqlalchemy_subquery_typo_fix_implicit",
            "What class name typo in Selecting Entities from Subqueries was corrected between SQLAlchemy 2.0.20 and 2.0.40?",
            "The typo :class:`_sql.Subuqery` was corrected to :class:`_sql.Subquery`.",
            "sqlalchemy_select_attributes", "2.0.20", "2.0.40", "MODIFIED",
            "can be used with any :class:`_sql.Subuqery` construct that comes from a",
            "can be used with any :class:`_sql.Subquery` construct that comes from a",
            times[("sqlalchemy_select_attributes", "2.0.40")],
        ),
        _delta_q(
            "sqlalchemy_join_subqueries_typo_implicit",
            "What spelling fix occurred in SQLAlchemy's Joining to Subqueries section between 2.0.20 and 2.0.40?",
            "The misspelling 'subuqeries' was corrected to 'subqueries'.",
            "sqlalchemy_select_attributes", "2.0.20", "2.0.40", "MODIFIED",
            "subuqeries.   When using the ORM, it is typical",
            "subqueries.   When using the ORM, it is typical",
            times[("sqlalchemy_select_attributes", "2.0.40")],
        ),
        _delta_q(
            "sqlalchemy_referred_towards_fix_implicit",
            "How was the wording 'referred towards' revised in SQLAlchemy's Relationship Instance Comparison Operators between 2.0.20 and 2.0.40?",
            "It was changed from 'referred towards' to 'referenced'.",
            "sqlalchemy_select_attributes", "2.0.20", "2.0.40", "MODIFIED",
            "which are referred towards by a given parent",
            "which are referenced by a given parent",
            times[("sqlalchemy_select_attributes", "2.0.40")],
        ),
        _chunk_q(
            "sqlalchemy_join_target_infer_current", "current",
            "In SQLAlchemy 2.0.40, how does Select.join() determine the ON clause when given a target entity?",
            "It attempts to infer the ON clause using the natural foreign key relationship between the two entities.",
            "sqlalchemy_select_attributes", "2.0.40", "Joins to a Target Entity",
            "will attempt to **infer** the ON clause for the JOIN, using the natural foreign\nkey relationship between two entities::",
            times[("sqlalchemy_select_attributes", "2.0.40")],
        ),
        _chunk_q(
            "sqlalchemy_join_from_historical", "historical",
            "In SQLAlchemy 2.0.0, which method sets the leftmost FROM clause in a join when Select's left side differs?",
            "Use the Select.join_from method.",
            "sqlalchemy_select_attributes", "2.0.0", "Setting the leftmost FROM clause in a join",
            "the :meth:`_sql.Select.join_from` method may be used::",
            times[("sqlalchemy_select_attributes", "2.0.0")],
        ),
        _chunk_q(
            "sqlalchemy_exists_construct_current", "current",
            "In SQLAlchemy 2.0.40, what SQL keyword does the Exists construct render?",
            "It renders the SQL EXISTS keyword in conjunction with a scalar subquery.",
            "sqlalchemy_select_attributes", "2.0.40", "EXISTS forms: has() / any()",
            "used to render the SQL EXISTS keyword in conjunction with a\nscalar subquery.",
            times[("sqlalchemy_select_attributes", "2.0.40")],
        ),
    ]

    all_rows = orig + extra
    seen_ids: set[str] = set()
    for r in all_rows:
        qid = r["query_id"]
        assert qid not in seen_ids, f"Duplicate query_id: {qid}"
        seen_ids.add(qid)
        assert r["document_id"] in ALLOWED_DEV_DOCS, f"Non-dev doc: {r['document_id']}"
        assert r["target_valid_time"] == times[(r["document_id"], r["target_version_label"])], (
            f"Timestamp mismatch for {qid}"
        )
        for ev in r["gold_evidence"]:
            if ev["evidence_type"] == "chunk":
                txt = snaps[(ev["document_id"], ev["version_label"])]
                assert _norm(ev["quote"]) in _norm(txt), (
                    f"CHUNK QUOTE NOT FOUND for {qid} in {ev['document_id']}@{ev['version_label']}"
                )
            else:
                otxt = snaps[(ev["document_id"], ev["from_version_label"])]
                ntxt = snaps[(ev["document_id"], ev["to_version_label"])]
                if ev["old_quote"]:
                    assert _norm(ev["old_quote"]) in _norm(otxt), (
                        f"OLD DELTA QUOTE NOT FOUND for {qid} in {ev['from_version_label']}"
                    )
                if ev["new_quote"]:
                    assert _norm(ev["new_quote"]) in _norm(ntxt), (
                        f"NEW DELTA QUOTE NOT FOUND for {qid} in {ev['to_version_label']}"
                    )

    OUT_PATH.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in all_rows) + "\n", encoding="utf-8")

    from collections import Counter
    print(f"VERIFIED & WROTE {OUT_PATH} ({len(all_rows)} questions)")
    print("  By repo:", dict(Counter(r["document_id"] for r in all_rows)))
    print("  By category:", dict(Counter(r["category"] for r in all_rows)))


if __name__ == "__main__":
    main()
