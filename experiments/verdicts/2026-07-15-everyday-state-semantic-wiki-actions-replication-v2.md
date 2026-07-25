# Semantic Wiki Actions Replication v2 — Promising but Inconclusive

- Date: 2026-07-15 MDT
- Manifest: `experiments/manifests/everyday-state-semantic-wiki-actions-replication-v2.yaml`
- Decision: directional replication succeeded; frozen zero-loss clause failed

| Arm | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Semantic targets | 8/12 | 12/12 | 3,054 | 6,851.6 | 46 | 82,761 | 7,028 |
| Reversed-order unchanged | 5/12 | 12/12 | 3,957.5 | 8,603 | 45 | 78,166 | 6,995 |

The candidate produced five paired wins, two paired losses, and five unchanged
outcomes. It beat unchanged by 3/12 and passed the declared validity and
resource gates. Candidate p50 latency was 22.8% lower and p95 latency was 20.4%
lower. Calls increased 2.2%, tokens increased 5.9%, and peak VRAM increased
0.5%, all within the frozen limits.

The strict replication gate nevertheless failed because it permitted no paired
losses. That failure remains recorded; the threshold was not changed after the
result.

## Combined development evidence

Across v1 and this byte-identical replication:

- unchanged Thaddeus: 8/24 exact state;
- semantic targets: 14/24 exact state;
- paired outcomes: eight wins, two losses, fourteen unchanged;
- every state observation was valid;
- both candidate runs had lower p50 and p95 latency than their paired controls.

This is repeatable directional evidence, but not yet holdout or promotion
evidence. The candidate remains outside production.

## Protocol update and next phase

After the result, the user clarified that candidates reaching replication with
a material signal should be retained for the next research phase rather than
deleted solely for missing a rigid absolute or zero-loss threshold. This
prospective retention change does not alter the v2 score or its failed gate.

The untouched validation-v2 suite may be used only after a new manifest freezes
a variance-aware gate that still requires a material net gain, bounded paired
losses, valid observations, no collateral or permission regressions, and the
existing resource limits.

Product branch `codex/experiment-semantic-wiki-actions-replication-v2` remains
local, unmerged, and unpushed while that decision is evaluated.
