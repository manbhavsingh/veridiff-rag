# V8.2 paired structured answer run

## Run record

- Kaggle notebook: `manbhavsingh8860/veridiff-rag-v8-2-paired-qwen-delta-eval`
- Completed version: 5 (`SaveAndRunAll`, T4, internet enabled)
- Run ID: `kaggle_veridiff_v8_2_paired_frozen_qwen_20261224`
- Repository commit used inside Kaggle: `979485f0aacaa6f40900f32b66cc2fec80b5e4d4`
- Dataset input: Antigravity research corpus v1 (10 logical documents, 37 snapshots, 30 draft questions)
- Kaggle V7 notebook output was attached. The V8.2 code did not read the attached output archive; it regenerated its Qwen reference answers from the V7 answer contract in the same run. Interpret the paired baseline as run-local, not byte-for-byte historical V7 outputs.

## Experiment and result

The structured Qwen3-4B answer format was compared with the run-local Qwen answer on the 10 implicit-change questions, using the same adjudicated evidence pool, pinned model revision `1cfa9a7208912126459214e8b04321603b3df60c`, greedy decoding, repetition penalty 1.05, and 384-token output cap.

| Measure | Result |
|---|---:|
| Questions / repositories | 10 / 9 |
| Qwen direct-answer token F1 | 0.3338 |
| Structured `change` field token F1 | 0.3629 |
| Paired mean delta | +0.0291 |
| Repository-cluster bootstrap 95% interval | [-0.1151, 0.2461] |
| All-field projection token F1 (secondary) | 0.2214 |
| Valid JSON | 8/10 (0.80) |
| Strict schema and state-shape validity | 7/10 (0.70) |
| Valid evidence IDs | 8/10 (0.80) |
| Gold evidence citation hit | 8/10 (0.80) |
| Effective-version accuracy | 8/10 (0.80) |

The lexical score difference is small relative to its repository-level uncertainty interval, which includes zero. This is an exploratory diagnostic on the existing draft set, not held-out evidence and not a supported generalization claim.

## Per-question pattern

The structured answer field had higher token F1 on q06, q09, q12, q18, q24, and q30; lower F1 on q03, q15, and q27; and tied q21. Two structured generations (q03 and q27) failed JSON parsing, yielding empty scored fields and no citations. q18 cited gold evidence but failed state-shape validation: it asserted removal of `exclude_docs` rather than describing the narrower documented change to its drafts behavior. q15 repeated the same human-readable-name rule in both `before` and `after`, so its state pair did not explain a transition. These cases show why lexical F1 alone is not sufficient.

## Reference audit status

All 30 draft-question source-span substring checks matched (zero string mismatches). The run explicitly records that human review is incomplete. These checks do not establish semantic correctness, temporal correctness, or citation validity.

## Failure and fix history

- Version 3 completed the V7 portion and stopped at a final assertion whose expected status string did not match the recorded historical V7 extractor provenance. The guard was corrected.
- Version 4 passed that guard and stopped in the structured loop because two state-shape checks referenced undefined `structured` instead of the parsed object `parsed`. Both references were corrected.
- Version 5 completed the structured comparison and wrote the output archive.

## Artifacts

Kaggle output files are preserved under `results/kaggle_veridiff_v8_2_paired_frozen_qwen/`, including the raw generations, per-question CSV, both summaries, and source-review CSV/template.

The executed Kaggle version 5 notebook, including its cell outputs, is preserved separately at `results/kaggle_veridiff_v8_2_paired_frozen_qwen/kaggle_v5_executed_notebook.ipynb`. The notebook under `notebooks/` is the source used to submit that version; the executed copy is the run record. SHA-256 hashes and core configuration are recorded in `results/kaggle_veridiff_v8_2_paired_frozen_qwen/artifact_integrity.json`.
