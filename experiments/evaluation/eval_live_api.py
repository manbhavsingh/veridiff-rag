#!/usr/bin/env python3
"""Evaluate the expanded N=36 dev_v2 dataset against the live VeriDiff-RAG web API.

Uses the exact deterministic multi-metric evaluator in experiments/evaluation/metrics.py.
Saves full per-question results and summary JSON for complete reproducibility.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.evaluation.metrics import (
    core_recall,
    evaluate_predictions,
    identifier_recall,
    semantic_version_match,
    token_f1,
)

API_URL = "https://veridiff-rag.vercel.app/api/query"
QUESTIONS_PATH = ROOT / "data" / "external_pilot" / "questions.dev_v2.jsonl"
OUT_DIR = ROOT / "results" / "live_dev_v2_gemini"


def _post_query(body: dict[str, Any], retries: int = 2) -> dict[str, Any]:
    encoded = json.dumps(body).encode("utf-8")
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            API_URL,
            data=encoded,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception:
            if attempt == retries:
                raise
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError("Unreachable")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    questions = [
        json.loads(line)
        for line in QUESTIONS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    print(f"Evaluating N={len(questions)} dev_v2 questions against {API_URL}...", flush=True)

    eval_rows: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    by_cat: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for idx, q in enumerate(questions, start=1):
        body = {
            "question": q["question"],
            "category": q["category"],
            "doc_id": q["document_id"],
            "as_of": q["target_valid_time"],
            "top_k": 5,
            "use_llm": True,
        }
        resp: dict[str, Any] | None = None
        try:
            for retry in range(4):
                resp = _post_query(body)
                if resp.get("llm_status") == "gemini_http_error:429":
                    wait_s = 12.0 * (retry + 1)
                    print(f"    (429 rate limit on {q['query_id']}, backing off {wait_s:.0f}s...)", flush=True)
                    time.sleep(wait_s)
                    continue
                break
            assert resp is not None
        except Exception as exc:
            print(f"[{idx:02d}/{len(questions)}] {q['query_id']:42s} | ERROR: {exc}", flush=True)
            row = {
                "repo": q["document_id"],
                "pred_text": "",
                "gold_text": q["expected_answer"],
                "pred_version": "",
                "gold_version": q["target_version_label"],
                "json_valid": False,
                "future_versions": [],
            }
            eval_rows.append(row)
            details.append({"query_id": q["query_id"], "category": q["category"], "error": str(exc)})
            continue

        ans_obj = resp.get("answer") or {}
        cat = q["category"]
        pred_text = (
            (ans_obj.get("after") or ans_obj.get("change") or "")
            if cat in ("current", "historical")
            else (ans_obj.get("change") or ans_obj.get("after") or "")
        )
        pred_ver = str(ans_obj.get("effective_version") or "")
        json_valid = bool((resp.get("validation") or {}).get("valid"))
        f1 = token_f1(pred_text, q["expected_answer"])
        cr = core_recall(pred_text, q["expected_answer"])
        ir = identifier_recall(pred_text, q["expected_answer"])
        ver_sem = semantic_version_match(pred_ver, q["target_version_label"])

        row = {
            "repo": q["document_id"],
            "pred_text": pred_text,
            "gold_text": q["expected_answer"],
            "pred_version": pred_ver,
            "gold_version": q["target_version_label"],
            "json_valid": json_valid,
            "future_versions": [],
        }
        eval_rows.append(row)
        by_cat[cat].append(row)
        details.append({
            "query_id": q["query_id"],
            "document_id": q["document_id"],
            "category": cat,
            "llm_status": resp.get("llm_status"),
            "llm_model": resp.get("llm_model"),
            "retrieval_ms": resp.get("retrieval_ms"),
            "llm_ms": resp.get("llm_ms"),
            "f1": round(f1, 4),
            "core_recall": round(cr, 4),
            "id_recall": round(ir, 4) if ir is not None else None,
            "json_valid": json_valid,
            "pred_ver": pred_ver,
            "gold_ver": q["target_version_label"],
            "sem_ver_ok": ver_sem,
            "answer": pred_text,
            "expected": q["expected_answer"],
        })
        print(
            f"[{idx:02d}/{len(questions)}] {q['query_id']:42s} | F1={f1:.3f} | Core={cr:.2f} | "
            f"Ver={pred_ver or '-'} ({q['target_version_label']}) | {resp.get('llm_status')} | "
            f"{resp.get('retrieval_ms')}ms+{resp.get('llm_ms')}ms",
            flush=True,
        )
        time.sleep(4.5)

    summary = evaluate_predictions(eval_rows)
    cat_summary = {cat: evaluate_predictions(rows) for cat, rows in sorted(by_cat.items())}
    valid_ret = [d["retrieval_ms"] for d in details if d.get("retrieval_ms") is not None]
    valid_llm = [d["llm_ms"] for d in details if d.get("llm_ms") is not None]

    report = {
        "api_url": API_URL,
        "dataset": "questions.dev_v2.jsonl",
        "overall": summary,
        "by_category": cat_summary,
        "mean_retrieval_ms": round(sum(valid_ret) / len(valid_ret), 2) if valid_ret else None,
        "mean_llm_ms": round(sum(valid_llm) / len(valid_llm), 1) if valid_llm else None,
    }

    (OUT_DIR / "per_question.jsonl").write_text(
        "\n".join(json.dumps(d, ensure_ascii=False) for d in details) + "\n",
        encoding="utf-8",
    )
    (OUT_DIR / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("\n=== LIVE WEB APP N=36 DEV_V2 EVALUATION SUMMARY ===")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
