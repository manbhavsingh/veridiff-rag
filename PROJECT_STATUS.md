# Project Status

**Project:** VeriDiff-RAG  
**Active baseline:** main  
**File ingestion:** merged in PR #4  
**Experiment branch:** feat/zero-gpu-smoke-test  
**Research phase:** zero-GPU experiment infrastructure; corpus curation pending

## Direction decision

The original Unified AI Memory Engine framing (RAG, CAG-style context reuse, and adaptive hybrid routing) has been retired as too broad for a focused research project. The useful UAME v0.1 ingestion and lexical retrieval implementation is retained as a baseline and parser/storage foundation. No wholesale deletion is warranted.

## Implemented on main

- [x] Deterministic Markdown ATX heading parser with hierarchical paths and source offsets.
- [x] Myers-based line diff producing verbatim ADDED, REMOVED, and MODIFIED delta units.
- [x] Section alignment by exact path followed by deterministic token-Jaccard matching.
- [x] Additive SQLite schema for document identity, immutable versions, chunks, and delta units.
- [x] Bitemporal valid-time and recorded/system-time interval history.
- [x] FTS5 indexes for versioned chunks and materialized deltas.
- [x] Ingestion, temporal version lookup, version-scoped chunk search, and delta search APIs.
- [x] Tests added for diffing, offsets, idempotency, version retention, temporal boundaries, historical knowledge reconstruction, and FTS5 search.
- [x] GitHub Actions branch filter includes veridiff-v1.

## Inherited baseline retained

- PDF, TXT, and Markdown parsing through the original ingestion path.
- Deterministic character chunking with offsets and PDF page metadata.
- SHA-256 content hashes and idempotent re-ingestion.
- SQLite persistence and FTS5/BM25 lexical retrieval.
- Existing Python 3.11 development and test setup.

The inherited document store replaces chunks when the same source changes; the VeriDiff store is the version-preserving path. The two are currently separate.

## Experiment implementation status

- [x] B1 flat legacy FTS5/BM25 adapter; every historical revision is indexed under a unique snapshot path.
- [x] B2 bitemporal chunk retrieval adapter.
- [x] B3 B2 plus time-filtered delta retrieval for implicit-change queries, fused with RRF.
- [x] Manifest/snapshot SHA-256 and source provenance validation.
- [x] Draft gold-question schema with exact source quote checks and a manually_verified execution gate.
- [x] Recall@5, Hit@5, strict version accuracy, interval-correct temporal accuracy, implicit-change evidence hit, stale-version rate, indexing time, database size, and query latency aggregation.
- [x] Run fingerprints, per-query JSONL checkpoints, resume, and error traces.
- [x] Synthetic unit/integration tests for all three baselines.
- The real ten-document corpus and manually verified thirty-query set are not yet present. Synthetic tests are not research results.

## Remaining zero-GPU research milestone

- [ ] Curate 10 public documentation pages with 3–4 real revisions each, preserving per-version license and source attribution.
- [ ] Create 30 original candidate questions and supporting quotations.
- [ ] Manually verify all 30 gold annotations.
- [ ] Run B1, B2, and B3 with the same query set and top-k=5.
- [ ] Analyze paired retrieval differences, version conflation, implicit-change hit rate, latency, and index size.
- [ ] Preserve raw JSONL traces and document a reproducible report.

## Not implemented yet

- Dense embeddings or vector retrieval in the VeriDiff store.
- Cross-encoder reranking.
- Cross-source contradiction adjudication / NLI.
- Answer generation.
- Claim-level citation verification and split-conformal calibration.
- Pointer repair and calibrated abstention.
- Retroactive correction workflow.

## Resource constraints

- Deterministic parsing, diffing, SQLite storage, and FTS5 retrieval run on CPU.
- Codespaces is the main development environment.
- Colab/Kaggle GPUs are reserved for later neural retrieval, reranking, NLI, and frozen-generator experiments.
- Do not require local LLM inference or paid APIs for the first milestone.
