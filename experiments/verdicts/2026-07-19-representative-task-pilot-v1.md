# Representative task pilot v1

## Verdict

**Accepted for owner review as a design-only evaluation portfolio.** No model
was trained or called, no benchmark was run, and no Sir Thaddeus production
behavior changed.

## Composition

The portfolio contains fifteen newly authored local-replayable task designs,
balanced three per source family:

- deterministic instruction constraints inspired by IFEval;
- tool relevance and execution inspired by BFCL;
- local evidence and synthesis inspired by GAIA;
- policy-bound state handling inspired by tau-bench;
- local workflows derived from Sir Thaddeus product objectives.

It includes relevant-tool, irrelevant-tool, unavailable-tool, evidence,
calculation, state-change, ambiguity, missing-state, and permission cases. The
public benchmarks contribute capability archetypes only. No prompt, answer,
gated item, or public conversation record was copied.

## Integrity boundary

This is not training data. Any future adaptation corpus must be independently
licensed, provenance-tracked, deduplicated, and scanned for overlap against all
development and holdout tasks. Real-user and temporal tasks remain unallocated
for later validation.

The fifteen visible tasks are diagnostic and reject-only until their fixtures,
strict scorers, tool contracts, and expected final states receive a separate
review and frozen execution manifest.

## Evidence

- Evaluator baseline: `5bf0592922f7159b6028dfd3c3664f10491a4e1d`
- Product baseline: `e5ffb45e3e9a142531c3e3a73b37c7c1d1866fc3`
- Deterministic validation:
  `.\.venv\Scripts\python.exe -m pytest tests/test_representative_portfolio.py -q`
  - `3 passed`
- Full evaluator suite: `405 passed, 1 intentionally gated integration smoke skipped`
- Model calls: `0`
- Case evaluations: `0`
- Product changes: `0`

## Next decision

The owner should review whether these fifteen tasks resemble the intended
day-to-day assistant population. If accepted, the next revision converts them
into executable local fixtures and independent scorers. It should still run as
a small diagnostic pilot before any larger cohort is assembled.
