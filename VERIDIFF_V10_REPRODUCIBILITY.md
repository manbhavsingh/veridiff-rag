# VeriDiff-RAG V10 — Reproducibility Record

- **Git branch:** `feat/veridiff-rag-v10-evidence-reconstruction`
- **HEAD commit:** `0ce5e5017c0e2374898347dc2ff89ec3231b6899` (plus uncommitted V10 fixes documented in `VERIDIFF_V10_FIX_LOG.md`)
- **Local tests:** Python 3.11.9, pytest 9.2.0 — `python3 -m pytest -q` → `168 passed in 10.34s`
- **Kaggle account:** `manbhavsingh8860` (`user_id: 27614406`)
- **Kaggle notebook:** https://www.kaggle.com/code/manbhavsingh8860/veridiff-rag-v10-end-to-end-ablation (`kernel_id: 155368603`, Version 1, private)
- **Attached dataset:** `manbhavsingh8860/veridiff-rag-v9-development-inputs` (id `14844096`, private, 12 dev-only files)
- **Dataset fingerprint:** `624ad0949f274c701b5e44f1c9fbaabf0dbc47974e7ac5faeec2abbe9c9468a6`
- **Model:** `Qwen/Qwen3-4B` @ `1cfa9a7208912126459214e8b04321603b3df60c`
- **Quantization:** NF4 4-bit + double quantization, `compute_dtype=torch.float16`
- **Decoding:** `do_sample=False`, `repetition_penalty=1.05`, `max_new_tokens=384` (512 for E3), `seed=20261224`
- **Kaggle runtime:** Python `3.13.16`, SQLite `3.45.1`, PyTorch `2.11.0+cu130`, Transformers `5.20.2`, `Tesla T4` (`14.56 GiB VRAM`)
- **Run ID:** `veridiff_v10_e2e_dev_20261227T051002Z`
- **Archived executed notebook:** `results/kaggle_veridiff_v10_end_to_end_20261227T051002Z/kaggle_executed_notebook.ipynb`
- **Kaggle output archive:** `/kaggle/working/veridiff_rag_v10_results.tar.gz` (`285,466` bytes)
