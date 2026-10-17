# VietLegal implementation plan — 2026-10-16

**Goal:** Execute the supplied six-week runbook against the two local datasets.
**Spec:** F:/DAP/VietLegal-Runbook-Trien-Khai-Theo-Ngay.md
**Architecture:** Add an isolated VietLegal runtime profile inside mscai, retaining its Next.js chat API contract. Original backend configuration stays usable. ETL produces canonical records plus preserved vectors; PostgreSQL is the deployment store, local parquet supports development before Docker is available.
**Stack:** Python 3.12, PyArrow, FastAPI, BM25, Qdrant, PostgreSQL, existing Next.js UI; optional local Transformers/Ollama.

## Constraints and decisions
- Runtime performs no external API calls. Model downloads and synthetic-data preparation are separate setup/offline operations.
- Phapdien joins on (subject_id, article_id), never article_id alone. Ambiguous vector matches are quarantined, never arbitrarily selected.
- Stable hashes incorporate provenance and content, retaining distinct legal sources with identical text.
- Keep original document-level vectors; do not attach them to newly split chunks.
- Dense gate requires checkpoint metadata and an empirical compatibility report, not just dimension equality.
- No invented model training, human review, legal validity, benchmark results or publication.
- Existing repository has extensive staged deletions before our work. Do not reset, stage or commit them. New profile provides isolation without rebuilding the user's checkout.
- Direct implementation was requested against the existing runbook. Execute locally without another design authorization cycle.

## Tasks
- [x] Profile all document/vector shards; inspect ten PDFs, record lessons and real schema/counts.
- [x] Write ETL regression tests: composite joins, conflict rejection, stable IDs, scope/empty rows, preserved float64 vectors. Execute real ETL; produce R0 and metadata report.
- [x] Test retrieval/audit: metadata filtering before top-k, empty matches, RRF dedup, fake/missing citations, split leakage. Implement BM25 and guarded dense/Qdrant, loader, evaluation commands.
- [x] Test API scope/no-evidence/local-model-unavailable/citation-blocked, SSE only releases audited results. Implement pipeline and mscai-compatible endpoints.
- [x] Provide model adapter boundaries and offline dataset/review/training workflow with explicit prerequisites. Training remains unexecuted.
- [x] Add local Docker configuration, setup commands and Next.js integration. Tests/build pass; actual Docker deployment remains blocked. See reports/RUNBOOK_STATUS.md for incomplete gates.

## Review focus
Ambiguous source keys; empty/non-finite vectors; unrelated queries receiving evidence; claim citations with no support; stale indexes or leakage between train/pilot/holdout.

## Execution ledger
Initial inspection: Docker daemon unavailable; nvidia-smi not on PATH; no supplied model checkpoints. Python dependencies installing into F:/DAP/.venv-vietlegal. Source datasets remain read-only.

Ruling: Use topics 12/34 rather than 13/14: actual ontology contradicts runbook numbering. Regression test demonstrated the wrong filter and was then fixed.
Ruling: Quarantine 37 ambiguous vector matches rather than guess from character counts; provenance is incomplete.
Ruling: Keep 9 dataset-labeled precedent rows but mark legal labels unverified (8 unique numbers).
Ruling: Baseline is explicitly extractive BM25 until trained local weights and dense compatibility are available.
Ruling: Qdrant local SQLite WAL used for new data/qdrant-v2 build; original incomplete data/qdrant is not used. Complete v2 index verified.
Ruling: Docker Desktop failed on Inference manager; user informed, no restart/reset, direct Python/Node runtime used.
Verification: 34 tests pass; Next.js production build passes; 20 Python modules parse. Independent reviewer unavailable due usage limit.
