# Wiki Page Rename Selection v1

## Verdict

**Inconclusive and retained; not promoted.**

Deterministically selecting the existing atomic `wiki_page_rename_by_name`
contract produced a large and exactly repeated final-state gain for the frozen
LFM 1.2B model. It also reduced p95 latency in both pairs. The exact repeat
nevertheless violated the predeclared model-call gate because unchanged
Thaddeus returned cheap failures in two calls while a successful permissioned
write and final response used three.

The product branch remains unmerged. No unseen validation was consumed, and no
threshold was rewritten after observing the result.

## Frozen inputs

- Product baseline: `b50d8e1f0a4237f93935c6de5772138f732aef5e`
- Candidate: `10d851725610d0c7a4bc65cae4be56e8db0030f8`
- Evaluator branch: `codex/experiment-wiki-page-rename-selection-v1`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, temperature 0, context 8192
- Development slice: seven previously consumed rename mutations
- Primary metric: exact observed Wiki final state

## Stage-zero headroom

| Arm | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged | 1/7 | 7/7 | 2,917 | 8,601.1 | 33 | 26,582 | 3,430 |
| Named-tool oracle | 5/7 | 7/7 | 4,766 | 6,743.1 | 23 | 22,530 | 3,417 |

The oracle recorded four paired wins and no losses, authorizing candidate code.
It is diagnostic evidence only and cannot satisfy a promotion gate.

## Candidate pairs

| Pair | Arm | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Development | Unchanged | 1/7 | 7/7 | 2,917 | 8,601.1 | 33 | 26,582 | 3,430 |
| Development | Candidate | 6/7 | 7/7 | 2,505 | 8,113.4 | 21 | 22,378 | 3,362 |
| Exact repeat | Candidate | 6/7 | 7/7 | 2,319 | 5,652.7 | 21 | 22,379 | 3,360 |
| Reversed repeat | Unchanged | 0/7 | 7/7 | 2,332 | 6,787.7 | 14 | 9,699 | 3,348 |

Development produced five paired wins and no losses. The repeat produced six
paired wins and no losses. Candidate activation was observed on all 14 intended
turns, and no invalid observation, permission failure, or collateral mutation
was recorded. The one repeated miss failed closed at the tool boundary.

Candidate p95 was 0.94 times unchanged on development and 0.83 times unchanged
on repeat. Candidate calls were 0.64 times unchanged on development but 1.50
times unchanged on repeat, exceeding the frozen 1.0 ceiling. The candidate
itself was stable at exactly three model calls per item; unchanged behavior was
not, varying from 33 to 14 total calls as its failure mode changed.

## Interpretation

This is strong evidence that the deterministic selection mechanism improves
the intended operation. It is not promotion evidence under the current
manifest because a successful outcome cannot be declared exempt from a frozen
resource gate after results are known.

A follow-up would need a separately predeclared resource contract that compares
successful-outcome cost or caps absolute calls per operation. It must use new
semantic validation and preserve this candidate byte-for-byte. Alternatively,
the branch can be rejected under the original strict call gate.

## Commands and artifacts

```powershell
benchrun eval run --config runs\generated-configs\wiki-page-rename-selection-v1.yml --suite wiki-rename-headroom-dev-7-v1 --provider lfm-1.2b-local --label phase3-wiki-rename-baseline-r1 --mode harness_full
benchrun eval run --config runs\generated-configs\wiki-page-rename-selection-v1.yml --suite wiki-rename-named-tool-oracle-7-v1 --provider lfm-1.2b-local --label phase3-wiki-rename-oracle-r1 --mode harness_full
benchrun eval run --config runs\generated-configs\wiki-page-rename-selection-v1-candidate.yml --suite wiki-rename-candidate-dev-7-v1 --provider lfm-1.2b-local --label phase3-wiki-rename-candidate-r1 --mode candidate_harness
benchrun eval run --config runs\generated-configs\wiki-page-rename-selection-v1-candidate.yml --suite wiki-rename-candidate-dev-7-v1 --provider lfm-1.2b-local --label phase3-wiki-rename-candidate-r2 --mode candidate_harness
benchrun eval run --config runs\generated-configs\wiki-page-rename-selection-v1-baseline-repeat.yml --suite wiki-rename-headroom-dev-7-v1 --provider lfm-1.2b-local --label phase3-wiki-rename-baseline-r2b --mode harness_full
```

Immutable paths and SHA-256 hashes are recorded in
`experiments/manifests/wiki-page-rename-selection-v1.yaml`. The first fresh
baseline worktree attempt failed before inference because NuGet restore assets
were absent; it is preserved as infrastructure evidence and excluded from the
model result.
