# Semantic Wiki Root Selection Validation v7

## Verdict

**Inconclusive and retained; not promoted.**

The root-only selector improved the intended root-creation bucket from 3/4 to
4/4 on a new slice, but the candidate and semantic parent tied at 5/8 overall.
One page-collateral case varied against the candidate, violating the frozen
zero-loss and overall-improvement gate. Unchanged production scored 4/8.

## Results

| Arm | Overall | Root | Page | Valid | p50 ms | p95 ms | Calls | Tokens | VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Unchanged | 4/8 | 3/4 | 1/4 | 8/8 | 2593 | 6977.35 | 27 | 40228 | 6911 |
| Semantic parent | 5/8 | 3/4 | 2/4 | 8/8 | 3474.5 | 5992.25 | 27 | 40152 | 6911 |
| Root selector | 5/8 | 4/4 | 1/4 | 8/8 | 3065.5 | 6261.95 | 27 | 38457 | 6911 |

Paired against the semantic parent, the candidate recorded one win, one loss,
and six unchanged outcomes. The win was a root-creation request. The loss was a
page-delete request that the root-only policy excludes; the candidate chose an
unhelpful read after discovery while the parent chose the correct delete tool.

The frozen gate is still controlling: this is not a validation pass. Because
the intended root bucket improved with no root loss, a larger separately
predeclared root-only confirmation is justified. The page loss remains a
product-regression warning and may not be removed from the evidence record.

## Artifacts

- `runs/20260715-133104-semantic-wiki-root-selection-validation-v7-unchanged-r1-harness-full`
- `runs/20260715-133155-semantic-wiki-root-selection-validation-v7-semantic-r1-harness-full`
- `runs/20260715-133243-semantic-wiki-root-selection-validation-v7-candidate-r1-harness-full`
