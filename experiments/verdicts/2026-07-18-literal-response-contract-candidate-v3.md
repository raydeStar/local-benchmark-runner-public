# Literal response-contract candidate v3

## Verdict

**Rejected before repeat; stop the mechanism family.**

V3 tied unchanged at `9/16` with `16/16` valid outputs, zero paired wins,
zero paired losses, and zero activations. It missed the frozen `12/16`
development gate, so the exact repeat and disjoint validation were not run.

| Measure | Unchanged | Candidate v3 |
|---|---:|---:|
| Strict | 9/16 | 9/16 |
| Model calls | 44 | 44 |
| Tokens | 67,704 | 67,408 |
| p50 / p95 latency | 797 / 8,903 ms | 1,448.5 / 7,002 ms |
| p95 first token | 2,529 ms | 1,936 ms |
| Peak VRAM | 3,551 MB | 3,551 MB |

The latency differences are run noise rather than candidate benefit because
the activation event remained inactive on every case.

## Attribution

V3 falsifies the v2 attribution that `already_exact` was the remaining inactive
path. Treating both `projected` and `already_exact` as contract-satisfied had no
observable effect. Existing telemetry records only active/inactive, so public
artifacts do not identify the exact fail-closed reason without another product
mutation. The three target final responses remained non-literal paraphrases.

The frozen stop rule takes precedence over further tuning: no validation data
was consumed, and no fourth candidate will be created in this mechanism family.

## Disposition

- Delete the v3 product implementation and branch.
- Preserve this manifest, verdict, and immutable run hash.
- Keep `literal-response-contract-validation-16-v1` unconsumed.
- Do not promote literal-response projection or completion-validation bypass.
- Improve future activation telemetry generically before any new deterministic
  contract experiment, but evaluate it as infrastructure rather than silently
  changing this rejected candidate.

