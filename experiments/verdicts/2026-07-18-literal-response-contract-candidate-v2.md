# Literal response-contract candidate v2

## Verdict

**Rejected before repeat; request-lead extraction alone did not activate.**

V2 tied unchanged at `9/16` with `16/16` valid outputs, zero paired wins, zero
paired losses, and zero activations. It missed the frozen `12/16` development
gate, so repeat and validation were not run.

| Measure | Unchanged | Candidate v2 |
|---|---:|---:|
| Strict | 9/16 | 9/16 |
| Model calls | 44 | 42 |
| Tokens | 67,704 | 67,295 |
| p50 / p95 latency | 797 / 8,903 ms | 1,508 / 8,908 ms |
| p95 first token | 2,529 ms | 2,879 ms |
| Peak VRAM | 3,551 MB | 3,462 MB |

The small call/token difference is not attributable to the candidate because
its activation event remained inactive.

## Attribution

The three public input artifacts each contain one supported safe literal
directive, a nonempty final response, and zero tool calls. Focused tests prove
that the request-lead extractor and grammar match those public shapes. Static
branch elimination therefore points to the remaining fail-closed outcome:
`already_exact`.

That distinction matters. The primary draft can already satisfy the user's
literal contract, but v2 defines activation only as changing the text. It then
allows the exact draft into completion validation, where the final response can
become a paraphrase and fail the contract. Request-lead extraction was correct
but insufficient.

## Disposition

- Delete the v2 product implementation and branch.
- Preserve the manifest and artifact hash; leave validation unconsumed.
- Permit one final v3 that changes only the state model: both `projected` and
  `already_exact` mean contract-satisfied and terminal before validation.
- Keep grammar, safety, tool evidence exclusion, output text, and all gates
  unchanged.
- Stop this mechanism family if v3 misses development.
