# Zero-GPU hypothesis smoke test

This package implements the first retrieval-only experiment. It deliberately contains no embeddings, vector database, reranker, NLI, LLM generation, or paid API calls.

## Experimental design

The official corpus shape is ten logical documentation pages with three or four immutable revisions each (30–40 snapshots). The official query set is exactly thirty questions:

- 10 current-version questions.
- 10 historical/as-of questions.
- 10 implicit-change questions.

Every revision must have an immutable source URL, source revision, source license URL and attribution, a documented basis/evidence for its valid-from date, retrieval timestamp, local snapshot path, and SHA-256 digest. Dates must be timezone-aware. Do not use download time as valid-from time.

The repository currently includes schema templates and synthetic unit-test fixtures only. The official corpus and human-reviewed gold labels have not yet been populated. No benchmark result should be reported until the official data validates and all thirty question records have status manually_verified.

VersionQA-Software is a candidate source corpus. Its dataset card describes 882 document versions and points to per-file source/license provenance. It is mixed-license, so review and record each selected version's actual license separately. Do not import its question/answer set as this project's gold questions.

## Baselines

- **B1 — Flat FTS5/BM25:** legacy UAME SQLiteStore and FTS5Retriever. Every source revision is indexed as a distinct snapshot path because SQLiteStore replaces rows when a source_path is reused. B1 does not apply valid-time filtering and does not index deltas.
- **B2 — Bitemporal FTS5/BM25:** VeriDiff immutable versions and section chunks. Searches use the query's target valid-time and optional recorded/system-time.
- **B3 — B2 plus materialized deltas:** for implicit-change questions only, retrieve the B2 chunk channel plus the time-filtered delta channel and combine their ranks using reciprocal-rank fusion, RRF score = 1 / (60 + rank). For current and historical questions B3 returns B2's chunk results unchanged. Raw BM25 scores from different FTS indexes are never compared directly.

All baselines use the same ASCII query token sequence and fixed top-k=5. Chunk representation differs: B1 uses the legacy overlapping character chunker; B2/B3 use VeriDiff section chunks. This is recorded as a baseline limitation rather than silently normalized away.

## Metrics

For a query with G gold evidence records and R the top five retrieved records:

- **Recall@5** = number of distinct gold evidence records matched in R / G.
- **Hit@5** = 1 if at least one gold evidence record is matched in R, otherwise 0.
- **Strict version accuracy** (current/historical only) = 1 if the top-ranked result is a chunk from the target logical document and target version, otherwise 0.
- **Interval-correct temporal accuracy** (current/historical only) = 1 if the top-ranked chunk is from the target document and its [valid_from, valid_to) interval contains target_valid_time, otherwise 0.
- **Implicit-change evidence hit** (implicit-change only) = 1 if at least one gold delta is in the top five, otherwise 0.
- **Stale-version retrieval rate** = stale chunk results from the target logical document / all retrieved chunk results from that same document in the top five. A retrieved chunk is stale if its own version interval does not contain the query's target valid time. This is scoped to the target lineage because unrelated documents have independent validity timelines. It is null when no chunks from the target document were retrieved.
- **Indexing time** is measured independently of retrieval. **Query latency** measures the retrieval call only; opening the database and building logical-ID maps are outside the timer. p50 and p95 use linear interpolation.

This is a retrieval-only experiment. It does not report generated-answer accuracy, citation-verification accuracy, or conformal coverage.

## Files and run outputs

- data/smoke_test/corpus/manifest.json — official corpus manifest (currently empty/draft).
- data/smoke_test/questions.draft.jsonl — question annotations (currently empty).
- data/smoke_test/corpus/manifest.template.json — manifest shape.
- data/smoke_test/questions.template.jsonl — annotation examples.
- results/smoke_test/<run-id>/run_config.json — frozen config and dataset fingerprint.
- results/smoke_test/<run-id>/environment.json — Python/SQLite/platform/code commit.
- results/smoke_test/<run-id>/index_stats.json — document/version/chunk/delta counts, indexing seconds and database size.
- results/smoke_test/<run-id>/<b1|b2|b3>/per_query.jsonl — append-only, resumable raw records.
- results/smoke_test/<run-id>/<b1|b2|b3>/summary.json — aggregate metrics.
- results/smoke_test/<run-id>/comparison_report.json — cross-baseline summary.

Generated SQLite databases and experiment outputs are ignored by Git. Never overwrite a completed run; choose a new run ID for a fresh run. A checkpoint's configuration fingerprint must match exactly to resume.

## Commands

Run from the repository root. Global options must precede the subcommand.

Validate corpus/annotations (draft status is allowed for validation):

    python -m experiments.smoke_test validate

Validate that all thirty gold annotations are manually reviewed:

    python -m experiments.smoke_test validate --require-verified

Build fresh indexes once:

    python -m experiments.smoke_test ingest --run-id pilot-01

Run each baseline against the same run ID:

    python -m experiments.smoke_test run --baseline b1 --run-id pilot-01
    python -m experiments.smoke_test run --baseline b2 --run-id pilot-01
    python -m experiments.smoke_test run --baseline b3 --run-id pilot-01

Summarise results:

    python -m experiments.smoke_test report --run-id pilot-01

The default runner requires exactly ten documents, 30 questions (10 per category), valid snapshots, exact source quotations, and manually_verified status. For development only, use --allow-draft after the global options; such output is exploratory and must never be presented as the official smoke-test result. --top-k is fixed at five by the protocol.

## Current limitations

- The real ten-document corpus has not yet been selected/downloaded into this repository.
- The thirty gold questions have not yet been drafted or manually verified.
- The B1 chunker and B2/B3 section parser produce different chunk boundaries.
- recorded_as_of should be omitted for ordinary as-of validity tests unless the experiment explicitly tests what the system knew at that historical system-time. All versions are ingested during index construction, so an earlier recorded_as_of can correctly exclude versions not yet recorded at that point.
- PDF page metadata is not needed for this Markdown corpus experiment.
