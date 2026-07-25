# Semantic Wiki Actions Validation v3 — Retained, Not Promoted

- Date: 2026-07-15 MDT
- Manifest: `experiments/manifests/everyday-state-semantic-wiki-actions-validation-v3.yaml`
- Decision: validation gate missed; retain as research evidence

| Arm | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged Thaddeus | 5/12 | 12/12 | 3,735 | 5,700.8 | 40 | 73,944 | 6,910 |
| Semantic targets | 6/12 | 12/12 | 3,833.5 | 6,172.3 | 34 | 56,952 | 6,912 |

The candidate produced three paired wins, two paired losses, and seven
unchanged outcomes. It reduced calls by 15.0% and tokens by 23.0%. Candidate
p50 latency increased 2.6%, p95 increased 8.3%, and peak VRAM was effectively
unchanged; all stayed within the frozen resource limits.

The accuracy gate failed: candidate correctness was 6/12 rather than 8/12, the
gain was +1/12 rather than +2/12, and net paired wins were one rather than two.
No exact validation repeat or production promotion is authorized.

## Cumulative evidence

Across two development pairs and one untouched validation pair:

- unchanged Thaddeus: 13/36 exact state;
- semantic targets: 20/36 exact state;
- paired outcomes: eleven wins, four losses, twenty-one unchanged;
- all 72 state observations were valid.

The mechanism therefore remains directionally useful but insufficiently
reliable as a production feature by itself. The consumed validation-v2 result
may inform the next mechanism, so validation-v2 is retired from promotion use
for that follow-on.

## Retention

Per the prospectively frozen retention rule, the candidate is not deleted
because it retained a net positive signal without critical, collateral,
integrity, or resource failure. Product branch
`codex/experiment-semantic-wiki-actions-replication-v2` remains local, unmerged,
and unpushed as a research foundation only.

The next experiment must be predeclared separately and must use a new unseen
validation slice before any promotion decision.
