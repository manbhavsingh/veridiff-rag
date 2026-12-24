# VeriDiff-RAG Evaluation Protocol

## Stage 1: zero-GPU retrieval smoke test

### Corpus

Use 10 public versioned documentation pages with 3–4 revisions each. Record canonical source URI, repository/project, release or version label, valid-from timestamp, retrieval timestamp, content hash, and source attribution. Keep pages from the same repository within the same dataset partition.

### Questions

Prepare 30 manually verified questions:

- 10 current-version questions.
- 10 historical/as-of questions.
- 10 implicit-change questions requiring evidence from a transition between versions.

Each question must include the expected answer, target valid time or version, gold document/version identifiers, and gold evidence chunk or delta identifiers. Do not use an LLM judge as the sole source of gold labels.

### Baselines

- **B1 — Flat lexical baseline:** inherited UAME v0.1 FTS5/BM25 retrieval, without temporal filtering or materialized change retrieval. Each revision must be indexed under its own unique snapshot path because the legacy SQLiteStore replaces content when a source path is reused.
- **B2 — Bitemporal lexical retrieval:** VeriDiff version-scoped FTS5 retrieval with the question's valid-time and optional recorded/system-time filters.
- **B3 — B2 plus materialized deltas:** for implicit-change questions, retrieve both version-valid chunks and time-filtered transition records. For current and historical questions B3 returns B2's chunk results unchanged. For implicit-change questions, fuse chunk and delta ranks using reciprocal-rank fusion, RRF = 1 / (60 + rank). Never compare raw BM25 scores across separate FTS indexes.

All baselines use top-k=5 and the same normalized ASCII query token sequence with OR semantics. B1 uses overlapping character chunks; B2/B3 use heading-aware section chunks. This representation difference is recorded as a limitation and must not be hidden. The B3 delta search must filter effective_at by target valid-time and destination-version recorded_at by recorded_as_of (or the current retrieval time if omitted).

### Metrics and definitions

For a query with G gold evidence records and the top-five result set R:

- **Recall@5** = number of distinct gold evidence records matched in R divided by G.
- **Hit@5** = 1 if at least one gold evidence record is matched in R, otherwise 0.
- **Strict version accuracy** (current/historical only) = 1 if the top-ranked result is a chunk from the target logical document and target version, otherwise 0.
- **Interval-correct temporal accuracy** (current/historical only) = 1 if the top-ranked chunk is from the target document and its [valid_from, valid_to) interval contains the target valid-time, otherwise 0.
- **Implicit-change evidence hit** (implicit-change only) = 1 if at least one gold delta is in the top five, otherwise 0.
- **Stale-version retrieval rate** = stale chunk results divided by all retrieved chunk results in the top five. A result is stale if its version interval does not contain the query's target valid-time. This metric is null when no chunks were retrieved.
- **Indexing wall-clock time** is measured separately from query execution.
- **Query latency p50/p95** measures the retrieval call only; database opening and logical-ID map construction are excluded. Percentiles use linear interpolation.

The stage 1 system has no generator. Do not report generated-answer accuracy, citation-verification accuracy, or conformal coverage as if they were measured.

## Stage 2: conflict handling

Create a curated set of contemporaneous cross-source disagreements. Separate these from temporal supersession within one document lineage. Measure conflict-type macro F1, evidence coverage, and abstention quality.

## Stage 3: citation verification

Annotate claim/evidence pairs as supported, unsupported, or stale-version. Partition by repository/document into development, conformal calibration, and held-out test sets. Never place revisions of the same document lineage across calibration and test.

Report empirical unsupported/stale citation catch rate, false-flag rate on genuinely supported claims, pointer-repair success, and coverage by negative type. State the assumptions behind any conformal coverage claim, particularly exchangeability.

## Reproducibility controls

Record code commit, dataset snapshot/fingerprint, query IDs, expected evidence and exact quotations, configuration, tokenizer, chunking, top-k, RRF parameter, Python/SQLite versions, timestamps, and per-baseline index statistics. Retain raw per-query JSONL traces and errors. Checkpoint each completed query and resume only when the full configuration fingerprint matches. Use paired bootstrap confidence intervals after the full smoke test is complete. Report failures and missing data; never represent unavailable metrics as zero.
