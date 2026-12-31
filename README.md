# VeriDiff-RAG

**Verifiable Diff-Indexed Bitemporal Retrieval-Augmented Generation**

VeriDiff-RAG is a reproducible, deterministic-first retrieval and evaluation system for evolving, versioned documentation. It combines section-aligned structural diffs (Markdown ATX + reStructuredText headings, fenced-code-block aware), bitemporal SQLite/FTS5 version lineage, explicit 3-state evidence semantics (`PRESENT`, `VERIFIED_ABSENT`, `UNKNOWN`), and concise structured answering with version-aware citation checks.

## Verified Results (Real Kaggle Tesla T4 Executions)

All runs below are archived as executed notebooks with SHA-256 hashes under `results/`. Model: `Qwen/Qwen3-4B` @ `1cfa9a7208912126459214e8b04321603b3df60c` (NF4 4-bit + double quant, `float16`, greedy).

### Controlled Progression — Development Split (`django`, `flask`, `sqlalchemy`, N=9)

| Version | Key Engineering Change | Token F1 | Valid JSON | Valid Ev IDs | Version Acc | Mean Latency |
|---|---|---:|---:|---:|---:|---:|
| **V10 E0** | Baseline evidence + generic raw prompt | `0.0370` | `1/9` | `0/9` | `1/9` | `42.4s` |
| **V10 E2** | + Category-aware raw prompt | `0.3150` | `8/9` | `7/9` | `8/9` | `40.9s` |
| **V11 A1** | + RST section parser (`202` chunks) + concise V11 renderer | `0.3559` | `7/9` | `7/9` | `6/9` | `41.0s` |
| **V11 A2** | + Qwen3-4B chat template (`enable_thinking=False`) | `0.4169` | `9/9` | `9/9` | `8/9` | `13.0s` |
| **V11 A3** | + 1-sentence instruction + abstract JSON example | `0.4581` | `9/9` | `9/9` | `8/9` | `10.3s` |
| **V12** | **+ Full RST sections (`clip=4500`) + temporal alias fix** | **`0.6074`** | **`9/9`** | **`9/9`** | **`9/9`** | **`9.9s`** |

### Frozen Blind Held-Out Evaluation (`celery`, `pytest`, `numpy`, N=9 — Zero Tuning)

| Metric | Result |
|---|---:|
| **Retrieval Recall@5 / Hit@5** | **`1.0000` (`9/9`)** |
| **Valid JSON Rate** | **`9/9` (`100%`)** |
| **Valid Evidence IDs** | **`9/9` (`100%`)** |
| **Semantic Version Accuracy** | **`9/9` (`100%`)** *(exact string: `6/9` due to NumPy `v`-prefix)* |
| **Mean Token F1** | **`0.2797`** *(95% repo-cluster CI: `[0.1173, 0.4307]`)* |
| **Mean Latency (Tesla T4)** | `15.7s`/query |

*Interpretation:* On this **nine-question, three-repository held-out pilot**, retrieval recall/hit, JSON compliance, evidence-ID validity, and semantic version accuracy each scored `9/9`. These are descriptive pilot results, not proof of generalization. Evidence-ID validity shows that citations resolve to indexed evidence; it does not establish that each answer is supported by its citations. Held-out token F1 (`0.2797`) remains substantially below development (`0.6074`); documented causes include lexical penalties on short answers, underspecified change summaries (`0.1230` F1), one truncation-related miss and one incorrect NumPy method answer. Preserve this set as a frozen baseline rather than tuning against it. Full breakdown: [VERIDIFF_V12_FINAL_EVALUATION.md](VERIDIFF_V12_FINAL_EVALUATION.md).

*Historical note:* Older V9/draft V10 markdown reports without backing result archives are superseded by the executed Kaggle notebooks in `results/kaggle_veridiff_v10_end_to_end_20261227T051002Z/`, `results/kaggle_veridiff_v11_rst_concise_chat/`, `results/kaggle_veridiff_v12_dev_full_section/`, and `results/kaggle_veridiff_v12_held_out/`.

## Architecture

- `backend/app/veridiff/` — Canonical bitemporal core:
  - `sections.py` — Markdown ATX (fenced-code-block aware) and reStructuredText heading parser with exact character offsets.
  - `diff.py` — Section-aligned Myers diff producing `ADDED`, `REMOVED`, and `MODIFIED` delta units.
  - `store.py` — File-backed SQLite store (`vd_*` tables + FTS5 indexes) returning `old_text`, `new_text`, and `diff_text`.
  - `engine.py` — High-level `VeriDiffEngine` facade.
- `backend/app/{db,ingestion,retrieval}/` — Retained UAME v0.1 baseline (`SQLiteStore`, PDF/TXT/MD/RST `parse_document()`, `FTS5Retriever` for B1).
- `experiments/smoke_test/` — Zero-GPU B1/B2/B3 + RRF retrieval harness and metrics.
- `experiments/answering/` — 3-state `SnapshotAbsenceVerifier`, `reconstruct_from_delta_hit()`, `format_transitions_concise()`, category-aware prompts, and `validate_prompt_output_detailed()`.
- `data/external_pilot/` — Repository-disjoint 6-repo, 18-snapshot, 18-question benchmark (`dev`: Django, Flask, SQLAlchemy; `held_out`: Celery, pytest, NumPy).

## Run Tests Locally (CPU-Only)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest -q                                        # 169 passed in recorded run
python3 data/external_pilot/validate_external_pilot.py     # validates hashes, quotes, splits
```

## Key Reports

- [VERIDIFF_V12_FINAL_EVALUATION.md](VERIDIFF_V12_FINAL_EVALUATION.md) — Dev vs. blind held-out report
- [VERIDIFF_V11_ANALYSIS_REPORT.md](VERIDIFF_V11_ANALYSIS_REPORT.md) — V11 ablation & error analysis
- [VERIDIFF_V10_EXPERIMENT_REPORT.md](VERIDIFF_V10_EXPERIMENT_REPORT.md) — V10 E0–E5 ablation
- [VERIDIFF_V10_FIX_LOG.md](VERIDIFF_V10_FIX_LOG.md) — Exact code fixes
- [VERIDIFF_V10_REPRODUCIBILITY.md](VERIDIFF_V10_REPRODUCIBILITY.md) — Environment & SHA-256 provenance
- [ANTIGRAVITY_PROJECT_CONTEXT.md](ANTIGRAVITY_PROJECT_CONTEXT.md) — Persistent project context
