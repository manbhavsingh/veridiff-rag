# VeriDiff-RAG V10 — Fix Log

Every file modified or added during the V10 correction and execution mission (no destructive git operations, no commits, no pushes).

## Modified Files

| File | Change |
|---|---|
| `backend/app/ingestion/parser.py` | Added `.rst` to `TEXT_EXTENSIONS` so external-pilot documentation snapshots parse cleanly. |
| `backend/app/veridiff/sections.py` | Masked ATX-like heading lines inside fenced code blocks (backticks and tildes). |
| `backend/app/veridiff/store.py` | Already had uncommitted `+2/-1` diff exposing `delta.old_text, delta.new_text` in `search_deltas()` — preserved and regression-tested. |
| `experiments/smoke_test/baselines.py` | Propagated `doc_id`, `version_id` on chunk hits and `delta_id`, `doc_id`, `from_version_id`, `to_version_id`, `old_text`, `new_text`, `diff_text`, `effective_at` on delta hits in `B2Adapter.search_b3()`. |
| `experiments/answering/reconstruction.py` | Fixed `SnapshotAbsenceVerifier` to accept `VeriDiffStore` instances or classes, enforce document scoping, accept a `needle` parameter for real `PRESENT`/`VERIFIED_ABSENT`/`UNKNOWN` verification, propagate verifier provenance, and added `format_transitions_for_prompt()`. |
| `experiments/answering/prompts.py` | Supported both `EvidenceState` and `EvidenceTransition` in prompt builders; added `validate_prompt_output_detailed()` with category-aware `change=None` support for `current`/`historical` and explicit `valid_abstention` status distinct from invalid JSON. |
| `tests/test_snapshot_absence_verifier.py` | Replaced hardcoded old worktree `cwd` paths with `Path(__file__).resolve().parent.parent`. |
| `tests/test_veridiff_store.py` | Added `test_delta_search_returns_old_and_new_text`. |
| `upload_v9_dataset.py` | Replaced hardcoded resumable upload URLs/tokens with environment variables. |
| `kaggle_upload.py` | Replaced hardcoded resumable upload URL/token with `KAGGLE_UPLOAD_URL` environment variable. |

## Added Files

| File | Purpose |
|---|---|
| `tests/test_v10_fixes.py` | 5 new regression tests covering fenced code blocks, 3-state `SnapshotAbsenceVerifier`, `ADDED`/`REMOVED`/`MODIFIED` reconstruction, `B2Adapter.search_b3()` propagation, and `prompts.py` + `validate_prompt_output_detailed()`. |
| `notebooks/build_v10_notebook.py` | Programmatic generator for a self-contained, JSON-valid, SHA-256-verified V10 notebook. |
| `notebooks/veridiff_rag_v10_end_to_end.ipynb` | Generated local self-contained notebook (27 embedded repo modules, 222,741 bytes, 11 cells). |
| `ANTIGRAVITY_PROJECT_CONTEXT.md` | Persistent project context created in audit phase. |
| `results/kaggle_veridiff_v10_end_to_end_20261227T051002Z/kaggle_executed_notebook.ipynb` | Executed Kaggle Tesla T4 notebook with all cell outputs. |
| `ANTIGRAVITY_V10_FINAL_AUDIT.md` | Final audit summary. |
| `VERIDIFF_V10_FIX_LOG.md` | This fix log. |
| `VERIDIFF_V10_EXPERIMENT_REPORT.md` | Controlled E0–E5 experiment results and scientific analysis. |
| `VERIDIFF_V10_REPRODUCIBILITY.md` | Exact reproduction metadata and run fingerprints. |
