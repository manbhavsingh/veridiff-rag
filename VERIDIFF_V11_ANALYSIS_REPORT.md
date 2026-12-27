# VeriDiff-RAG V11 — Controlled Ablation & Error Analysis (Dev Split Only)

**Run ID:** `veridiff_v11_dev_20261227T055712Z`  
**Kaggle Notebook:** [manbhavsingh8860/veridiff-rag-v11-rst-concise-chat-ablation](https://www.kaggle.com/code/manbhavsingh8860/veridiff-rag-v11-rst-concise-chat-ablation) (`kernel_id: 155379833`, Version 1, Private)  
**Dataset:** `manbhavsingh8860/veridiff-rag-v9-development-inputs` (12 dev-only files: Django, Flask, SQLAlchemy; N=9)  
**Model:** `Qwen/Qwen3-4B` @ `1cfa9a7208912126459214e8b04321603b3df60c` (NF4 4-bit + DQ, `float16`)  
**GPU:** `Tesla T4` (`14.56 GiB VRAM`) | **Archive:** `/kaggle/working/veridiff_rag_v11_results.tar.gz` (`11,840` bytes)  
**Archived Executed Notebook:** `results/kaggle_veridiff_v11_rst_concise_chat/kaggle_executed_notebook.ipynb` (SHA-256: `0305582b2eba55abd040dd2e013238849677b48612a2121819cac304f48b2343`)

## 1. Consolidated Results (V10 → V11, Dev Split, N=9)

| Arm | Key Change | Token F1 | Δ vs V10 E2 | Valid JSON | Strict Valid | Version Acc | Mean Latency | 95% Repo-Cluster CI |
|---|---|---:|---:|---:|---:|---:|---:|---|
| *(V10 E0)* | Baseline ev + generic raw prompt | `0.0370` | `-0.2780` | `1/9` | `0/9` | `1/9` | `42.4s` | `[0.0000, 0.1111]` |
| *(V10 E2)* | Baseline ev + improved raw prompt | `0.3150` | `+0.0000` | `8/9` | `7/9` | `8/9` | `40.9s` | `[0.2726, 0.3959]` |
| **V11 A0** | RST sections (`202` chunks) + baseline ev (raw) | `0.2515` | `-0.0635` | `5/9` | `2/9` | `5/9` | `43.7s` | `[0.1458, 0.4112]` |
| **V11 A1** | RST + concise V11 `old_text`/`new_text` renderer (raw) | **`0.3559`** | **`+0.0409`** | `7/9` | `7/9` | `6/9` | `41.0s` | `[0.1441, 0.5127]` |
| **V11 A2** | A1 + Qwen3-4B chat template (`enable_thinking=False`) | **`0.4169`** | **`+0.1019`** | **`9/9`** | **`9/9`** | **`8/9`** | **`13.0s`** | `[0.4007, 0.4296]` |
| **V11 A3** | A2 + 1-sentence instruction + abstract JSON example | **`0.4581`** | **`+0.1431`** | **`9/9`** | **`9/9`** | **`8/9`** | **`10.3s`** | `[0.4488, 0.4654]` |
| **V11 A4** | A3 + bounded 1-shot validation repair | **`0.4581`** | **`+0.1431`** | **`9/9`** | **`9/9`** | **`8/9`** | **`10.3s`** | `[0.4488, 0.4654]` |

*Note: A4 triggered 0 repairs because A3 already achieved 9/9 strict validity.*

## 2. Per-Question Error Analysis (Best Arm: A3)

| Query ID | F1 | Version (Gold) | Diagnosis |
|---|---:|---|---|
| `django_url_dispatch_implicit` | **`0.727`** | `5.2` (`5.2`) | Correct! Concise 208-char delta pinpointed the 5.1 deprecation. |
| `flask_quickstart_templates_implicit` | **`0.727`** | `3.1.0` (`3.1.0`) | Correct! Concise 175-char delta captured `name` → `person`. |
| `sqlalchemy_select_attributes_current` | **`0.640`** | `2.0.40` (`2.0.40`) | Correct! Minor lexical penalty from reST `:class:` markup. |
| `sqlalchemy_select_attributes_historical` | `0.389` | `2.0.0` (`2.0.0`) | Correct semantically; slightly wordier than gold. |
| `sqlalchemy_select_attributes_implicit` | `0.367` | `2.0.20` (`2.0.20`) | Correct direction; wordiness lowers lexical F1. |
| `flask_quickstart_templates_historical` | `0.353` | `2.2.5` (`2.2.5`) | Correct (`name`); longer phrasing than gold. |
| `django_url_dispatch_historical` | `0.333` | `5.0` (`4.2`) | **Alias bug:** Django 4.2 & 5.0 have identical SHA-256; single deduped version was labeled `5.0` instead of returning the label active at `target_valid_time` (`4.2`). |
| `flask_quickstart_templates_current` | `0.300` | `3.1.0` (`3.1.0`) | **BUG (clip=1600):** Section is `2,745` chars; `clip(1600)` cut off `person=name` before the model could read it! |
| `django_url_dispatch_current` | `0.286` | `5.2` (`5.2`) | **BUG (clip=1600):** Section is `1,717` chars; `clip(1600)` cut off the final `117` chars containing `.. deprecated:: 5.1`! |

## 3. Resume Readiness Assessment

- **Defensible right now (dev-only):** Deterministic section-aligned diffing (`.md` + `.rst`), bitemporal SQLite/FTS5 lineage, 169 passing unit/regression tests, and a clean controlled ablation (`F1 0.0370 → 0.4581`, `JSON 1/9 → 9/9`, `Strict 0/9 → 9/9`, `4.2× faster` latency on Tesla T4).
- **NOT yet defensible:** Any held-out generalization claim. All V10/V11 numbers are on **N=9 development questions** across 3 repos.
- **To make it rock-solid for a resume:**
  1. Fix `clip(1600)` → `clip(4000)` (or full section text up to 4,000 chars) + temporal alias resolution (`4.2` vs `5.0`).
  2. Freeze config and run **ONE** blind held-out evaluation on Celery, pytest, and NumPy (9 questions) — no tuning afterward.
