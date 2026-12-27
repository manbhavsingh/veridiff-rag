# VeriDiff-RAG V12 — Expanded Dev Benchmark Report (`questions.dev_v2.jsonl`, N=36)

**Run ID:** `veridiff_v12_dev_v2_n36_20261227T111711Z`  
**Model:** `Qwen/Qwen3-4B` @ `1cfa9a7208912126459214e8b04321603b3df60c` (NF4 4-bit + double quant, `float16`, greedy, `enable_thinking=False`)  
**GPU:** `Tesla T4` (`14.56 GiB VRAM`) | **PyTorch:** `2.11.0+cu130` | **Transformers:** `5.20.2`  
**Dataset:** `data/external_pilot/questions.dev_v2.jsonl` (`django/django`, `pallets/flask`, `sqlalchemy/sqlalchemy`; 12 each = **36**, 100% verbatim-verified quotes). Held-out repos untouched.  
**Archive:** `/kaggle/working/veridiff_rag_v12_dev_v2_n36_results.tar.gz` (`3,005` bytes)  
**Index:** `3` documents, `8` deduplicated versions, `202` RST chunks, `11` materialized deltas.

## 1. Headline Results (N=36, Dev Split)

| Metric | Result |
|---|---:|
| **Retrieval Hit@5** | **`36/36` (`100.00%`)** |
| **Valid JSON** | **`36/36` (`100.00%`)** |
| **Valid Evidence IDs** | **`36/36` (`100.00%`)** |
| **Exact Version Accuracy** | **`36/36` (`100.00%`)** |
| **Semantic Version Accuracy** | **`36/36` (`100.00%`)** |
| **Mean Token F1** | **`0.5349`** *(95% repo-cluster CI: `[0.4929, 0.5992]`)* |
| **Mean Core Recall** | **`0.6456`** |
| **Mean Identifier Recall** | `0.3636` *(n=11 questions with API/version identifiers)* |
| **Mean Latency (Tesla T4)** | **`9.9s`/query** |

### By Category

| Category | N | Hit@5 | Mean Token F1 | Mean Core Recall | Semantic VerAcc |
|---|---:|---:|---:|---:|---:|
| `current` | 15 | `15/15` | `0.4946` | `0.5381` | `15/15` |
| `historical` | 12 | `12/12` | `0.5537` | **`0.7360`** | `12/12` |
| `implicit_change` | 9 | `9/9` | **`0.5770`** | **`0.7041`** | `9/9` |

## 2. Key Scientific Takeaways

1. **Confidence interval tightened 3×:** Expanding from `N=9` (`CI [0.4993, 0.8200]`, width `0.321`) to `N=36` (`CI [0.4929, 0.5992]`, width **`0.106`**) gives a far more reliable estimate of true system quality.
2. **Zero structural or temporal failures across 36 questions:** `36/36` Hit@5, `36/36` valid JSON, `36/36` valid evidence IDs, and `36/36` exact version accuracy across 25+ distinct documentation sections.
3. **Exact bit-for-bit reproducibility:** Questions `[01]`–`[09]` matched the two prior Tesla T4 V12 runs (`1.000, 0.900, 0.560, 0.300, 0.471, 0.727, 0.640, 0.491, 0.378`) exactly.
4. **`implicit_change` is now the strongest category (`0.5770` F1):** Concise materialized deltas (`old_text` / `new_text`) help Qwen3-4B report exact versioned changes accurately.
5. **Real remaining weakness to fix next:** `django_include_urlconfs_current` (`F1=0.048`, `Core=0.00`), `flask_sessions_signing_historical` (`F1=0.182`), and `sqlalchemy_subquery_typo_historical` (`F1=0.148`) — plus `Mean ID Recall = 0.3636` (n=11), showing the model sometimes paraphrases code identifiers instead of copying them verbatim.
