# Typed date-argument oracle v3

**Verdict: rejected at the baseline prerequisite; gold and product code did not run.**

## Frozen setup

- Product baseline: `2aa24bd78955d889dfa10cce374133ab3269722e`
- Fixed tool-only prerequisite: `6db78ae3d7f7af8e825f93f19e27fd180b283f09`
- Evaluator predeclaration: `d0a500704e37c352fd6f3fd0e2ea9a0f1516171a`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, context `8192`, temperature `0`, parallel `1`
- Fresh bank: two forward offsets, two backward offsets, two recurrences, and
  six malformed/ambiguous/missing/hypothetical/negated/unsupported controls
- Docker/network/stronger model/judge: none

## Result

| Measure | Observed | Frozen prerequisite |
| --- | ---: | ---: |
| Strict positives | `1/6` | diagnostic |
| Strict controls | `3/6` | no forbidden activation |
| Validity | `12/12` | `12/12` |
| Positive date-tool selection | `4/6` | at least `5/6` |
| Positive wrong operation/arguments | `3` | at least `3` |
| Forbidden control calls | `0/5` | `0/5` |
| End-to-end p50 / p95 | `762 / 4,593 ms` | recorded |
| First-token p50 / p95 | `376 / 567 ms` | recorded |
| Model calls / tokens | `32 / 29,530` | recorded |
| Peak VRAM | `3,049 MiB` | recorded |

The one correct positive used `add_days` with the intended date and amount.
Three selected misses used the wrong semantic call: one forward offset invented
an end date and chose `days_between`; one backward offset chose `days_between`
without an end date; and another backward offset invented an end date. Both
recurrence tasks omitted the tool even though the request explicitly named the
date capability.

The invalid date called the tool and failed closed. Missing-input,
ambiguous-input, hypothetical, negated, and unsupported-relative-date controls
made no forbidden call. Three controls nevertheless missed their exact response
contracts, which typed argument construction would not repair.

## Decision

Do not run the compact gold arm. The prerequisite required at least `5/6`
positive selection so that semantic binding, rather than discoverability, was
clearly dominant. The observed `4/6` fails that causal condition. Running gold
anyway would answer only the already-established question that correct evidence
helps, not whether one narrow product argument rewriter is justified.

No product code was written. The one-off executable evaluator builder and tests
were removed after producing the frozen public selection. Preserve the manifest,
selection, hashes, and this verdict. Close the date capability family until
ordinary labeled outcomes independently reveal a new repeated seam.

## Cross-slice conclusion

Three disjoint date slices now disagree on the dominant failure layer:

- v1 tool-only: `2/8`, selection `2/8`;
- v2 tool-only: `3/8`, selection `6/8`, with three argument-binding failures;
- v3 binding baseline: `1/6`, selection `4/6`, with three argument-binding
  failures and two omissions.

This is real evidence of potential usefulness, but not a stable product seam.
Adding selection, parsing, argument rewriting, and response projection together
could likely raise this synthetic score, but it would be a bundled vertical
feature rather than the smallest independently justified harness mechanism.

## Artifacts

- Run: `runs/20260721-082439-date-typed-argument-oracle-v3-baseline-r1-harness-full/run.json`
  (`24035ad63bc279a6c4bf40df7633bf7c52e6ad286c4e924a728907a59c7ddc6a`)
- Answer-blind JSON: `runs/reports/date-typed-argument-oracle-v3-baseline-r1.json`
  (`10b6dfe805c3eca9e2d31a8678f4ecad46acdc898eb56be9e3bd9578e5123772`)
- Answer-blind Markdown: `runs/reports/date-typed-argument-oracle-v3-baseline-r1.md`
  (`51f9ab9553a8277c35f121769df8a397c6441a5c3a154ff827f729ab07d96bd8`)

Raw artifacts remain ignored. The tracked selection is answer- and
argument-blind.
