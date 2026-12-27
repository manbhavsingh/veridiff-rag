# VeriDiff-RAG V13 — Controlled Dev Ablation Report (Negative Result Kept Honestly)

**Run ID:** `veridiff_v13_dev_20261227T082023Z`  
**Archived Executed Notebook:** `results/kaggle_veridiff_v13_window_diff/kaggle_executed_notebook.ipynb`  
**Model:** `Qwen/Qwen3-4B` @ `1cfa9a7208912126459214e8b04321603b3df60c` (NF4 4-bit + double quant, `float16`, greedy, `enable_thinking=False`)  
**GPU:** `Tesla T4` (`14.56 GiB VRAM`) | **PyTorch:** `2.11.0+cu130` | **Transformers:** `5.20.2`  
**Split:** Development only (`django/django`, `pallets/flask`, `sqlalchemy/sqlalchemy`, N=9). Held-out untouched.

## 1. Controlled A/B Comparison (Exact Same Runtime)

| Arm | Token F1 | 95% Repo-Cluster CI | Core Recall | ID Recall | Valid JSON | Ev IDs | Exact Ver | Sem Ver | Mean Latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| **`V12_concise` (winner)** | **`0.6074`** | `[0.4993, 0.8200]` | **`0.7229`** | `0.5000` | **`9/9`** | **`9/9`** | **`9/9`** | **`9/9`** | **`9.8s`** |
| `V13_window_diff` | `0.5217` | `[0.4053, 0.7222]` | `0.6223` | `0.5000` | **`9/9`** | **`9/9`** | **`9/9`** | **`9/9`** | `11.4s` |

- **Exact reproducibility confirmed:** `V12_concise` reproduced `0.6074` to 4 decimal places across two independent Kaggle Tesla T4 executions (`veridiff_v12_dev_20261227T062047Z` and `veridiff_v13_dev_20261227T082023Z`).

## 2. Per-Question Delta (`V13_window_diff` vs `V12_concise`)

| Query ID | V12 F1 | V13 F1 | Δ F1 | V12 CoreRec | V13 CoreRec | Latency (V12 → V13) |
|---|---:|---:|---:|---:|---:|---|
| `django_url_dispatch_current` | `1.000` | `1.000` | `0.000` | `1.00` | `1.00` | `8.5s → 7.1s` |
| `django_url_dispatch_historical` | **`0.900`** | `0.278` | **`-0.622`** | `0.80` | `0.50` | `6.7s → 8.6s` |
| `django_url_dispatch_implicit` | `0.560` | **`0.889`** | **`+0.329`** | `0.75` | `0.88` | `8.6s → 8.0s` |
| `flask_quickstart_templates_current` | **`0.300`** | `0.200` | `-0.100` | `0.50` | `0.25` | `10.4s → 10.5s` |
| `flask_quickstart_templates_historical` | `0.471` | `0.471` | `0.000` | `0.67` | `0.67` | `9.7s → 9.8s` |
| `flask_quickstart_templates_implicit` | **`0.727`** | `0.545` | `-0.182` | `0.62` | `0.38` | `7.9s → 7.6s` |
| `sqlalchemy_select_attributes_current` | `0.640` | `0.640` | `0.000` | `0.86` | `0.86` | `11.8s → 12.0s` |
| `sqlalchemy_select_attributes_historical` | `0.491` | `0.491` | `0.000` | `0.85` | `0.85` | `12.3s → 12.3s` |
| `sqlalchemy_select_attributes_implicit` | **`0.378`** | `0.182` | `-0.196` | `0.46` | `0.23` | `12.7s → 26.8s` |

## 3. Engineering Decision (Evidence-Driven)

- **Reject** replacing `format_transitions_concise` globally with unified-diff hunks (`-0.0857` Token F1, `-0.1006` Core Recall, `+1.6s` slower latency).
- **Keep** `format_transitions_concise` with full sections up to **`4,500` chars** as the default production renderer.
- **Retain** `extract_relevant_window()` as a **conditional overflow fallback** *only* when a section exceeds `4,500` chars, so short/medium sections never lose context while giant sections (e.g., Celery retry options) never get blindly truncated.
- **Next real bottleneck:** Both arms got **`9/9` JSON, `9/9` EvIDs, `9/9` Version Acc** — the highest-leverage next milestone is expanding the human-verified benchmark beyond N=9 to 50–100 versioned questions across additional repositories.
