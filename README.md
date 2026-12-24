# VeriDiff-RAG

**Verifiable Diff-Indexed Bitemporal Retrieval-Augmented Generation**

VeriDiff-RAG is a research prototype for retrieval over evolving documents. It investigates whether deterministic, version-aware indexing can reduce stale-version retrieval and improve citation grounding without expensive LLM-driven indexing.

The repository began as Unified AI Memory Engine (UAME), a broad RAG/CAG-style memory prototype. That framing has been retired. The reusable document-ingestion and SQLite/FTS5 foundation is retained; the research contribution is now VeriDiff-RAG.

## Research question

Does combining deterministic structural diffs, bitemporal document lineage, lineage-first supersession, and version-aware citation verification improve retrieval and grounding on evolving, multi-source documents compared with flat hybrid RAG and version-scoped retrieval?

## Proposed contribution

1. **Deterministic change indexing:** section-aligned ADDED, REMOVED, and MODIFIED units are materialized from immutable document revisions without LLM calls.
2. **Bitemporal lineage:** the system distinguishes when a fact is valid in the source world from when the system recorded that fact.
3. **Lineage-first conflict handling:** older revisions of the same document are treated as temporal supersession; only contemporaneous, cross-source evidence should enter contradiction adjudication.
4. **Version-aware citation verification:** claims should be checked for both semantic support and temporal/version validity, with calibration on realistic stale-version hard negatives.

These are research objectives, not claims that all four components are complete.

## Current implementation

The default branch contains the deterministic VeriDiff core and versioned file-ingestion path:

- A deterministic Markdown ATX heading parser with section paths and source offsets.
- A line-level Myers diff engine with verbatim ADDED, REMOVED, and MODIFIED delta units.
- SQLite storage for document identities, immutable revisions, version-scoped chunks, and materialized deltas.
- Valid-time intervals plus recorded/system-time interval history.
- FTS5 indexes over versioned chunks and materialized changes.
- A file-ingestion API for PDF, TXT, and Markdown, including PDF page ranges on versioned chunks.
- A Python API for ingestion, as-of version lookup, temporal chunk search, and time-bounded change search.

The existing UAME v0.1 implementation is retained as a baseline and ingestion foundation:

- PDF, TXT, and Markdown parsing.
- Deterministic character chunking with source offsets and PDF page spans.
- SHA-256 content hashing and idempotent ingestion.
- SQLite persistence and FTS5/BM25 retrieval.
- CPU-only tests and a mock-friendly development setup.

The legacy ingestion store replaces current chunks on update; the new VeriDiff store preserves revisions. The two paths remain separate so the legacy implementation can serve as the flat lexical B1 baseline.

## Research smoke test

The first experiment is a zero-GPU test:

- 10 versioned documentation pages, with 3–4 revisions per page.
- 30 manually verified questions: 10 current-version, 10 historical-version, and 10 implicit-change questions.
- Compare the existing flat FTS5/BM25 baseline against bitemporal-scoped FTS5 plus materialized delta retrieval.
- Report Recall@5, temporal correctness, implicit-change accuracy, indexing time, database size, and query latency.

The repository now includes a CPU-only experiment harness under experiments/smoke_test with B1, B2, and B3 adapters, source/gold validation, retrieval metrics, and resumable JSONL traces. The official corpus and 30 manually reviewed questions are not yet populated. No result should be reported until the snapshots and gold evidence are reviewed and the run is reproducibly recorded.

## Architecture and constraints

- Python 3.11+ and SQLite; no external database server.
- Codespaces and CPU-only development are sufficient for the deterministic stages.
- Colab/Kaggle GPU sessions are reserved for later optional embedding, reranking, NLI, and frozen-generator experiments.
- No paid API is required for the deterministic ingestion, diffing, storage, or retrieval smoke test.
- The real ten-document smoke-test corpus and its thirty manually verified questions remain to be curated.

## Deliberately out of scope

The project is not pursuing generic conversational/persona memory, stable-context caching or CAG comparisons, adaptive RAG routing, LLM-built knowledge graphs, hosted vector databases, multimodal ColPali indexing, web-scraping agents, or a frontend dashboard in the initial research phase.

## Run tests

From the repository root:

    python -m pip install -e ".[dev]"
    python -m pytest -q

The current main branch includes the verified file-ingestion implementation. The zero-GPU experiment branch adds its own tests; check its GitHub Actions run before claiming that branch passes.

## Run the smoke-test harness

After populating and validating the official manifest and question file, run:

    python -m experiments.smoke_test validate
    python -m experiments.smoke_test ingest --run-id pilot-01
    python -m experiments.smoke_test run --baseline b1 --run-id pilot-01
    python -m experiments.smoke_test run --baseline b2 --run-id pilot-01
    python -m experiments.smoke_test run --baseline b3 --run-id pilot-01
    python -m experiments.smoke_test report --run-id pilot-01

The default corpus manifest is intentionally empty and the draft question file is empty. See experiments/smoke_test/README.md before collecting data. The official runner refuses non-manually-verified questions; --allow-draft is for exploratory development only.

## Research integrity

- Do not invent benchmark results, citations, or completion claims.
- Keep development, calibration, and held-out test documents disjoint.
- Record corpus versions, query IDs, model identifiers, thresholds, seeds, and run configurations.
- Treat temporal validity and semantic entailment as separate checks.
- Report failure cases and limitations, including parser and timestamp assumptions.

## Security

Never commit API keys, credentials, private documents, local SQLite databases, or sensitive experiment outputs. Use the environment template for local configuration.
