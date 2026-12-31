# VeriDiff-RAG V12 — Final Dev vs. Frozen Held-Out Evaluation Report

**Held-out Run ID:** `veridiff_v12_held_out_20261227T063312Z`  
**Held-out Kaggle Notebook:** [manbhavsingh8860/veridiff-rag-v12-frozen-held-out-evaluation](https://www.kaggle.com/code/manbhavsingh8860/veridiff-rag-v12-frozen-held-out-evaluation) (`kernel_id: 155388412`, Version 1, Private)  
**Archived Executed Notebook:** `results/kaggle_veridiff_v12_held_out/kaggle_executed_notebook.ipynb` (SHA-256: `1ee8a6183ace7029c947342d2022dbef7219fc0e152f5413481a59a8929ac4bd`)  
**Dev Run ID:** `veridiff_v12_dev_20261227T062047Z`

## 1. Side-by-Side Comparison (Frozen V12 Config)

| Metric | Dev Split (`django`, `flask`, `sqlalchemy`, N=9) | Blind Held-Out (`celery`, `pytest`, `numpy`, N=9) |
|---|---:|---:|
| **Index Chunks / Deltas** | `202` / `11` | `357` / `113` |
| **Retrieval Recall@5** | `0.8889` (`8/9`) | **`1.0000` (`9/9`)** |
| **Retrieval Hit@5** | `0.8889` (`8/9`) | **`1.0000` (`9/9`)** |
| **Valid JSON Rate** | **`9/9` (`100%`)** | **`9/9` (`100%`)** |
| **Valid Evidence IDs** | **`9/9` (`100%`)** | **`9/9` (`100%`)** |
| **Exact-String Version Accuracy** | `9/9` (`100%`) | `6/9` (`66.7%`) *(NumPy `v`-prefix mismatch only)* |
| **Semantic Version Accuracy** | `9/9` (`100%`) | **`9/9` (`100%`)** |
| **Mean Token F1** | `0.6074` | `0.2797` *(95% repo-cluster CI: `[0.1173, 0.4307]`)* |
| **— `current` F1** | `0.6467` | `0.3847` |
| **— `historical` F1** | `0.6204` | `0.3314` |
| **— `implicit_change` F1** | `0.5552` | `0.1230` |
| **Mean Latency (Tesla T4)** | `9.9s`/query | `15.7s`/query |

## 2. Per-Question Held-Out Error Analysis

| Query ID | F1 | Ver (Gold) | Real Verdict |
|---|---:|---|---|
| `pytest_fixture_scopes_historical` | **`0.621`** | `7.0.0` (`7.0.0`) | **Correct.** |
| `pytest_fixture_scopes_current` | **`0.542`** | `8.3.0` (`8.3.0`) | **Correct.** |
| `numpy_quickstart_arrays_current` | **`0.483`** | `2.0.0` (`v2.0.0`) | **Factually correct** (minor `v`-prefix + lead-in phrasing penalty). |
| `celery_task_retry_options_historical` | `0.143` | `5.2.0` (`5.2.0`) | **Factually correct (`True`)** — penalized by F1 because gold was 1 word (`"True."`). |
| `celery_task_retry_options_implicit` | `0.080` | `5.3.0` (`5.3.0`) | **Too vague** (omitted exact symbol `Task.dont_autoretry_for`). |
| `pytest_fixture_scopes_implicit` | `0.129` | `7.4.0` (`7.4.0`) | **Too vague** (said note was added, omitted LIFO/right-most teardown rule). |
| `numpy_quickstart_arrays_implicit` | `0.160` | `2.0` (`v2.0.0`) | **Too vague** (said `row_stack` description removed, omitted `vstack` alias detail). |
| `celery_task_retry_options_current` | `0.129` | `5.4.0` (`5.4.0`) | **Miss** (model claimed not in evidence — large section truncated past `clip(4500)`). |
| `numpy_quickstart_arrays_historical` | `0.231` | `1.24.0` (`v1.24.0`) | **Miss** (wrong method `'empty'` instead of `rand`/`randn`). |

## 3. Held-Out Error Diagnosis and Limitations

- **Descriptive success on a small held-out pilot:** retrieval, JSON validity, evidence-ID validity, and semantic version accuracy were each `9/9` on three repository-disjoint held-out projects. This pilot cannot rule out overfitting or establish generalization; valid evidence IDs do not by themselves demonstrate citation entailment.
- **Why Token F1 dropped (`0.6074` → `0.2797`):**
  1. **Lexical F1 length mismatch** (e.g., `celery_historical` scored `0.143` despite answering `"True."` correctly).
  2. **Under-specific `implicit_change` summaries** (`0.1230`): Qwen summarized *that* something changed instead of naming the exact API/behavior that changed.
  3. **Truncation inside large sections:** `clip(4500)` missed `Task.dont_autoretry_for` in Celery's large retry section.
  4. **Exact string version formatting:** NumPy labels start with `v` (`v2.0.0`), Qwen emitted `2.0.0`/`2.0`.
- **Do NOT tune against this held-out set.** Keep these numbers as your honest, unedited blind held-out baseline.
