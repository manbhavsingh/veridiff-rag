# VeriDiff-RAG V10 — Final Audit Report

**Date:** 2026-12-27  
**Branch:** `feat/veridiff-rag-v10-evidence-reconstruction` | **HEAD:** `0ce5e50`  
**Run ID:** `veridiff_v10_e2e_dev_20261227T051002Z`

## 1. Summary

All core V10 defects discovered during the repository audit were fixed, regression-tested locally (`168 passed`), and validated end-to-end on a real **Kaggle Tesla T4 GPU** execution across controlled experiments **E0–E5** on the repository-disjoint development split (Django, Flask, SQLAlchemy; N=9). Held-out repositories (Celery, pytest, NumPy) and `questions.test.jsonl` were excluded throughout.

## 2. Original Defects Discovered

1. **Corrupted local V10 notebook:** `notebooks/veridiff_rag_v10_development.ipynb` was invalid JSON (`JSONDecodeError` at line 55, col 55).
2. **Broken Kaggle V10 notebook (`id: 155145224`):** Failed at Cell 2 with `ModuleNotFoundError: No module named 'experiments'` because repository modules were not bundled.
3. **Markdown/parser gaps:** `parse_markdown_sections()` did not mask ATX-like headings inside fenced code blocks; `parser.py` rejected `.rst` files even though all 18 external-pilot snapshots are `.rst`.
4. **Retrieval propagation gap:** `B2Adapter.search_b3()` did not forward `old_text`, `new_text`, `from_version_id`, `to_version_id`, or `doc_id`/`version_id` to downstream reconstruction.
5. **`SnapshotAbsenceVerifier` defects:** Wrong fallback import (`backend.app...`), crashed on `VeriDiffStore` instances (`StoreCls()._connect()`), accepted no search needle, and always returned `UNKNOWN`.
6. **Prompt/validator mismatch:** `prompts.py` ignored `EvidenceTransition`; `build_current_prompt()`/`build_historical_prompt()` instructed `change: null` while `validate_prompt_output()` rejected `change=None` and returned `None` for valid abstention.
7. **Unverified historical claims:** `reports/V9_KAGGLE_EXECUTION_REPORT.md` (claiming `0.421`) and `docs/research/veridiff-rag-v10-improvement/experiment_results.md` (claiming `0.432`) have no backing artifacts in `results/`. In fact, the Kaggle V9 notebook (`id: 155106079`) contained only a Markdown cell with zero code cells.
8. **Hardcoded upload tokens:** `upload_v9_dataset.py` and `kaggle_upload.py` contained hardcoded Google Cloud resumable upload URLs.
9. **Test portability & missing regression test:** `tests/test_snapshot_absence_verifier.py` hardcoded `cwd="/Users/shirishasingh/veridiff-rag-v7-primary"`; `test_delta_search_returns_old_and_new_text` cited in prior docs did not exist.

## 3. Verification Status

- Local test suite: **`168 passed in 10.34s`** (6 new regression tests added).
- Kaggle GPU run: **Completed** — all 10 cells executed cleanly on `NvidiaTeslaT4` (14.56 GiB VRAM).
- Result integrity: Archived executed notebook preserved in `results/kaggle_veridiff_v10_end_to_end_20261227T051002Z/kaggle_executed_notebook.ipynb`.
- **Note:** The raw `/kaggle/working/veridiff_rag_v10_results.tar.gz` (285,466 bytes) was produced inside Kaggle; download it from the Kaggle UI if you want the per-question CSVs and JSONL generations archived locally alongside the executed notebook.
