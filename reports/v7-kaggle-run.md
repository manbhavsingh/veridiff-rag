# V7 Kaggle run — temporal delta scope and extractive answer diagnostic

## Run metadata

- Notebook: [VeriDiff-RAG V7 Extractive Answer Diagnostic](https://www.kaggle.com/code/manbhavsingh8860/veridiff-rag-v7-extractive-answer-diagnostic)
- Kaggle version: 1; Save & Run All completed successfully.
- Kaggle status checked: 2026-12-24 12:13 UTC.
- Compute: Tesla T4, CUDA, 14.56 GiB VRAM; Python 3.13.16.
- Elapsed time in notebook output: approximately 2,036 seconds (34 minutes).
- Repository revision: `979485f0aacaa6f40900f32b66cc2fec80b5e4d4`.
- Test suite: 88 passed in 9.30 seconds on Kaggle.
- Machine-readable output and detailed CSVs are in the Kaggle notebook output archive, including `final_summary.json`, `baseline_comparison.csv`, `answer_generation_extractive_vs_qwen.csv`, and `resolved_dependencies.txt`.

## Research question

The prior V5.2 run had weak answer token F1 despite strong retrieval. V7 added a deterministic answer candidate that selected a query-relevant sentence from retrieved/adjudicated evidence without reading the expected answer. The existing frozen Qwen answerer remained unchanged. V7 also moved the active-version delta filter into repository code and added regression tests.

## Results

| Retrieval system | Recall@5 | Hit@5 | Strict version | Implicit-change hit | Stale rate |
|---|---:|---:|---:|---:|---:|
| B1 BM25 | 0.5333 | 0.5333 | 0.3500 | 0.0000 | 0.5706 |
| B2 version-scoped | 0.6667 | 0.6667 | 1.0000 | 0.0000 | 0.0000 |
| B3 BM25 + active deltas | 0.9222 | 0.9333 | 1.0000 | 0.8000 | 0.0000 |
| Full VeriDiff-RAG | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |

On the 30 draft questions, extractive mean token F1 was `0.18117`, compared with `0.45788` for Qwen. The extractive candidate beat Qwen on 6 questions, lost on 23, and tied on 1. By category, extractive vs Qwen mean F1 was 0.2269 vs 0.5021 for current questions, 0.1104 vs 0.5491 for historical questions, and 0.2062 vs 0.3224 for implicit-change questions.

## Decision and limits

Reject the extractive answer candidate. Keep Qwen as the answerer. The temporal delta filter is now a maintained code path and the regression suite passes; its retrieval results are consistent with the prior exploratory run. These metrics still use the same 30 draft questions, so they are not held-out benchmark evidence. The 12-case conflict stress test remains illustrative, and no formal conformal guarantee is established.

The run emitted a Transformers warning about loading the HHEM model architecture; it did not stop execution or fail the suite. It should be reviewed before treating verifier quality as benchmark-validated.

## Next research direction

Do not tune the extractor against these 30 questions. If answer quality is the goal, independently review the existing answer references and add a repository-disjoint evaluation set first. Then evaluate a predeclared structured delta answer format on implicit-change questions, where Qwen was weakest (mean token F1 0.3224), while retaining the Qwen output as the baseline. Keep retrieval results and answer-generation results separate.
