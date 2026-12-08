# A12 AI

**Status:** Accepted with validation conditions (D-S1-4, 2026-12-08). Optional AI with manual fallback, no write tools, approved; AI provider/model not finalised. Was: Proposed architecture baseline; implementation and validation tracked separately.

## Options considered

agentic LLM, vector RAG vs rules+SQL+optional LLM

## Proposed decision and rationale

I would start with deterministic capability matching, PostgreSQL full-text search and bounded authorized retrieval. A language model can optionally produce structured suggestions, with no tools that write or publish. Human acceptance is not publication. A vector index or agent framework is worth evaluating only when real retrieval or assistance tasks show a gap; the manual workflow is the baseline.

## Implementation reference

- [Updated architecture dossier](../BSO_Fellowship_Architecture_Updated.html#ai)
- [Technical specification](../ARCHITECTURE.md)
- [Module completion criteria](../../implementation/BSO_Module_Definition_of_Done.md)

## Research references

- [R15: W3C SOSA/SSN (2017 recommendation)](https://www.w3.org/TR/vocab-ssn-2017/)

## Validation and change control

Record current repository evidence, test results, unresolved collaborative decisions and any superseding ADR during implementation. Do not treat this record as proof of deployment or approval by participants.
