# Semantic Wiki Actions v1 — Rejected

Date: 2026-07-14 MDT  
Manifest: `experiments/manifests/everyday-state-semantic-wiki-actions-v1.yaml`  
Decision: reject on the frozen development accuracy floor

| Arm | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged Thaddeus | 3/12 | 12/12 | 3,909 | 7,806.85 | 46 | 83,966 | 7,322 |
| Semantic targets | 6/12 | 12/12 | 3,147 | 5,695.25 | 37 | 58,506 | 7,113 |

The candidate produced three paired wins, zero paired losses, and nine
unchanged outcomes. It reduced p50 latency by 19.5%, p95 latency by 27.1%,
model calls by 19.6%, tokens by 30.3%, and observed peak VRAM by 2.9%.

Those resource improvements do not override the declared correctness gate.
The candidate scored 6/12 rather than the required 8/12, so no exact repeat or
validation-v2 run was authorized. The untouched validation-v2 holdout remains
unconsumed.

## Interpretation

The successful calls establish useful directional evidence: deterministic,
unique-only resolution of root names and page titles can remove real opaque-id
failures, and it can do so without adding a model round. The remaining failures
show that identifier binding is not the complete bottleneck. Some turns still
made no write, and one successful create action placed an instruction boundary
inside the requested Markdown body. A typed target surface therefore needs a
separate action-selection or content-contract mechanism before it could reach
the product reliability floor.

This result does not implicate LM Studio. Provider transport was stable, every
state observation was valid, and the candidate was faster and cheaper than the
unchanged arm on the same frozen provider and model. Changing inference runtime
would confound the mechanism without addressing the observed no-write and
content-boundary failures.

## Integrity and rollback

- Resolution used only current permitted Wiki state and exact case-insensitive
  names; zero or multiple matches failed closed.
- Candidate configuration changed only tool names. Prompts, setup state,
  observations, hidden expectations, and scoring were mechanically asserted
  unchanged.
- Product code contained no suite ids, fixture entities, expected state,
  scoring logic, or model identifiers.
- Candidate product commit `0dd6fdb82eb0954ae0b532ccb67ca231f22287d6`
  was not merged or pushed and its branch was deleted after rejection.
- Immutable local evidence remains under the three run paths and hashes listed
  in the manifest.
