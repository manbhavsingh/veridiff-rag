# V8 structured-delta answer experiment

## Purpose
Compare the frozen V7 Qwen3-4B free-form answer against the same model asked to return a structured temporal-change answer for implicit-change questions.

## Controlled variables
- Same V7 retrieval results and adjudicated evidence pool per question.
- Same Qwen3-4B revision: `1cfa9a7208912126459214e8b04321603b3df60c`.
- Greedy decoding, repetition penalty 1.05, and 384 new-token budget.
- No retrieval changes and no answer-reference access in the generation prompt.

## Output schema
```json
{
  "change": "concise description of the change",
  "before": "earlier behavior/value",
  "after": "later behavior/value",
  "effective_version": "destination version label or not established",
  "evidence_ids": ["exact supplied evidence ID"]
}
```

## Outputs
- `answer_reference_audit_review.csv`: question-level review sheet, including exact source-span substring checks and blank human-review fields.
- `repository_disjoint_annotation_template.csv`: blank schema for new questions from repositories outside the current source set.
- `structured_delta_vs_qwen_implicit_change.csv`: paired per-question results.
- `structured_delta_raw_outputs.jsonl`: raw model outputs and parse status.
- `structured_delta_summary.json`: aggregate metrics and limitations.
- `v8_run_summary.json`: experiment provenance and final status.

## Interpretation limits
The reference audit cell checks whether stored gold quotations occur in the named version snapshot. This is a source-span integrity check, not semantic human review. The answer comparison uses the same 30 draft questions as V7 and is therefore exploratory only. Token F1 is lexical overlap, not factual correctness. Effective-version and evidence-ID checks are exact-structure checks, not full claim-level entailment. No held-out or benchmark-validity claim is supported.

A true repository-disjoint evaluation requires new source repositories absent from the current corpus, source-version evidence, independently reviewed answer references, and a frozen split. The notebook creates an annotation template but does not fabricate that dataset.
