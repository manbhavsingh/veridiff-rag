# Project Status

**Project:** VeriDiff-RAG  
**Branch:** `feat/veridiff-rag-v10-evidence-reconstruction`  
**Current Milestone:** **V12 complete — Dev + Frozen Blind Held-Out executed on Kaggle Tesla T4**

## Implemented and Verified

- [x] Deterministic Markdown ATX (fenced-code-block aware) and reStructuredText heading parser with exact offsets (`backend/app/veridiff/sections.py`).
- [x] `.rst`, `.md`, `.txt`, and `.pdf` file parsing (`backend/app/ingestion/parser.py`).
- [x] Section-aligned Myers diff producing verbatim `ADDED`, `REMOVED`, and `MODIFIED` delta units (`backend/app/veridiff/diff.py`).
- [x] Immutable bitemporal SQLite + FTS5 store (`vd_*` tables) returning `old_text`, `new_text`, and `diff_text` (`backend/app/veridiff/store.py`).
- [x] B1/B2/B3 + RRF retrieval harness propagating full delta text and IDs (`experiments/smoke_test/baselines.py`).
- [x] 3-state `SnapshotAbsenceVerifier` (`PRESENT`, `VERIFIED_ABSENT`, `UNKNOWN`) with document scoping and provenance (`experiments/answering/reconstruction.py`).
- [x] Concise evidence renderer (`format_transitions_concise()`) and category-aware prompt/validation layer (`experiments/answering/prompts.py`).
- [x] Full local regression suite: **`169 passed`** (`tests/`).
- [x] Real Kaggle Tesla T4 executions archived under `results/`:
  - V10 E0–E5 (`results/kaggle_veridiff_v10_end_to_end_20261227T051002Z/`): dev F1 `0.0370 → 0.3150`.
  - V11 A0–A4 (`results/kaggle_veridiff_v11_rst_concise_chat/`): dev F1 `0.2515 → 0.4581`, JSON `9/9`, Strict `9/9`, `10.3s`/q.
  - V12 dev (`results/kaggle_veridiff_v12_dev_full_section/`): F1 **`0.6074`**, JSON **`9/9`**, Ev IDs **`9/9`**, VerAcc **`9/9`**, `9.9s`/q.
  - V12 blind held-out (`results/kaggle_veridiff_v12_held_out/`): Recall@5/Hit@5 **`1.0000` (`9/9`)**, JSON **`9/9`**, Ev IDs **`9/9`**, Semantic VerAcc **`9/9`** (exact string `6/9`), Token F1 **`0.2797`**.

## Known Limitations / Future Work

- Larger held-out benchmark (beyond N=9, 3 unseen repos) for tighter confidence intervals.
- Section-internal windowing or larger `max_chars` to avoid truncating long sections like Celery `Task retry options`.
- Prompting improvements for `implicit_change` specificity (naming exact APIs/rules rather than meta-summaries) — evaluate on a **new** split, never tuning against the frozen held-out set.
- Dense embeddings, reranking, cross-source NLI contradiction adjudication, and split-conformal calibration remain planned/unimplemented.
