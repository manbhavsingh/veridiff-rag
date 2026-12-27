# VeriDiff-RAG V10 — Experiment Report (Development Split Only)

**Run ID:** `veridiff_v10_e2e_dev_20261227T051002Z`  
**Kaggle Notebook:** [manbhavsingh8860/veridiff-rag-v10-end-to-end-ablation](https://www.kaggle.com/code/manbhavsingh8860/veridiff-rag-v10-end-to-end-ablation) (Kernel ID `155368603`, Version 1, Private)  
**Dataset:** `manbhavsingh8860/veridiff-rag-v9-development-inputs` (12 dev-only files: Django, Flask, SQLAlchemy; 9 questions)  
**Dataset Fingerprint:** `624ad0949f274c701b5e44f1c9fbaabf0dbc47974e7ac5faeec2abbe9c9468a6`  
**Model:** `Qwen/Qwen3-4B` @ `1cfa9a7208912126459214e8b04321603b3df60c` (NF4 4-bit + double quant, `torch.float16`)  
**GPU:** `Tesla T4` (14.56 GiB VRAM) | **PyTorch:** `2.11.0+cu130` | **Transformers:** `5.20.2`

## 1. Retrieval Results (Dev Split, N=9)

- **Index stats:** 3 logical documents, 8 immutable versions (Django 4.2/5.0 deduplicated by identical SHA-256), 8 chunks, 11 deltas.
- **Recall@5:** `0.8889` (8/9)
- **Hit@5:** `0.8889` (8/9)
- **Strict Version Accuracy (current/historical):** `1.0000` (6/6)
- **Implicit-change Evidence Hit:** `0.6667` (2/3)
- **Transition statuses verified (Cell 5):** `ADDED (VERIFIED_ABSENT -> PRESENT): 1`, `MODIFIED (PRESENT -> PRESENT): 5`, `UNCHANGED (UNKNOWN -> PRESENT): 24`
- **Max prompt length:** `7,622` chars (deterministic query-focused verbatim excerpt window applied equally to both arms to fit T4 VRAM without OOM).

## 2. Consolidated E0–E5 Comparison (Dev Split, N=9)

| Experiment | Evidence | Prompt | MaxTok | Token F1 | Δ vs E0 | JSON valid | Strict schema | Version acc | Ev IDs valid | Change F1 | Raw F1 | 95% Repo-Cluster CI |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **E0** | baseline | baseline | 384 | **0.0370** | +0.0000 | 1/9 | 0/9 | 1/9 | 0/9 | 0.0417 | 0.0499 | `[0.0000, 0.1111]` |
| **E1** | corrected | baseline | 384 | **0.0000** | -0.0370 | 2/9 | 0/9 | 2/9 | 0/9 | 0.0000 | 0.0528 | `[0.0000, 0.0000]` |
| **E2** | baseline | **improved** | 384 | **0.3150** | **+0.2780** | **8/9** | **7/9** | **8/9** | **7/9** | **0.1364** | 0.0677 | `[0.2726, 0.3959]` |
| **E3** | baseline | baseline | 512 | **0.0370** | +0.0000 | 1/9 | 0/9 | 1/9 | 0/9 | 0.0417 | 0.0380 | `[0.0000, 0.1111]` |
| **E4** | corrected | improved | 384 | **0.1522** | +0.1152 | 6/9 | 3/9 | 4/9 | 3/9 | 0.0580 | **0.0776** | `[0.0000, 0.3072]` |
| **E5** | baseline | **improved** | 384 | **0.3150** | **+0.2780** | **8/9** | **7/9** | **8/9** | **7/9** | **0.1364** | 0.0677 | `[0.2726, 0.3959]` |

*Note: E5 matched E2 under the predeclared selection rule and reused E2's verified outputs without duplicate generation.*

## 3. Key Scientific Findings

1. **Prompt constraints were the dominant bottleneck:** Adding category-specific null rules and concise 80-word state limits (**E2 vs E0**) raised primary token F1 from `0.0370` to **`0.3150`** (`+0.2780`), valid JSON from `1/9` to **`8/9`**, strict schema validity from `0/9` to **`7/9`**, and version accuracy from `1/9` to **`8/9`**.
2. **Increasing token budget alone had zero effect:** **E3** (`max_new_tokens=512`) hit `512/512` tokens on all 9 questions and reproduced **E0** exactly (`F1=0.0370`, `JSON=1/9`, `VerAcc=1/9`). The failure mode under the generic prompt was runaway verbosity/non-termination, not a slightly tight cap.
3. **Verbose transition tags hurt generation format compliance:** Under the improved prompt, the V10 structured evidence format (**E4**: `F1=0.1522`, `JSON=6/9`, `Strict=3/9`, `VerAcc=4/9`) underperformed the simpler evidence layout (**E2**: `F1=0.3150`, `JSON=8/9`, `Strict=7/9`, `VerAcc=8/9`). Likely cause: `UNCHANGED n/a -> {ver}` and `[PRESENT]`/`[VERIFIED_ABSENT]`/`[UNKNOWN]` bracket tags interfered with Qwen3-4B's raw completion JSON formatting and version copying.
4. **Historical V9/V10 claims could not be verified:** Prior reports claimed `0.421` (V9) and `0.432` (V10) without backing result archives; the old Kaggle V9 notebook (`id: 155106079`) was a Markdown-only placeholder. These E0–E5 figures are the first real, executed V10 GPU ablation measurements.

## 4. Limitations

- **Small sample (N=9, 3 repositories):** Directional only; no statistical significance or generalization claims can be made.
- **Lexical metric:** Token F1 measures `[a-z0-9_]+` multiset overlap, not factual entailment or temporal correctness.
- **Archive retrieval:** The executed notebook is archived locally; `/kaggle/working/veridiff_rag_v10_results.tar.gz` (285,466 bytes) resides in Kaggle session outputs and should be downloaded from the Kaggle notebook page for full per-question CSV/JSONL inspection.
- **Held-out split untouched:** Celery, pytest, and NumPy remain unopened pending one prompt/formatting refinement pass on dev (testing clean `old_text`/`new_text` without noisy `UNCHANGED n/a ->` tags).
