# Tool-integrated draft verification V2 verdict

**Verdict: rejected (no-op).**

V2 broadened the answer-blind detector for a draft's final line, but the
candidate made zero tool calls on ten valid LFM 1.2B cases. It therefore failed
the predeclared activation minimum of 6/10 and cannot receive causal credit for
its aggregate score.

## Frozen comparison

| Arm | Strict | Valid | Calls | Tool calls | Tokens | p50 | p95 | Peak memory |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw LFM | 0/10 | 10/10 | 10 | 0 | 1,064 | 77.5 ms | 346 ms | 2,784 MB |
| Unchanged Thaddeus | 6/10 | 10/10 | 20 | 0 | 13,739 | 652 ms | 4,304 ms | 2,793 MB |
| V2 candidate | 6/10 | 10/10 | 20 | 0 | 18,276 | 1,283.5 ms | 15,742 ms | 2,789 MB |

Paired against unchanged Thaddeus, V2 had two wins, two losses, and six
unchanged items. With zero mechanism activations, those changes are ordinary
provider/output variance, not evidence for draft verification.

## Attribution and integrity notes

- Product baseline: `8fc24ea6c3a9aae628368d9868a95eb398d98e21`.
- Product candidate: `cf9bdcb5bb6397313dfead83d67a045d6d514b5b`.
- The harness launcher built the candidate worktree before execution, and the
  run provenance recorded the candidate SHA. This rules out a stale product
  binary as the cause of zero activation.
- The benchmark command executed evaluator code at
  `bb3e8186464a3b18809511b910adbd6bd076fe7e`; the experiment branch only built
  the frozen suite and ledger around that executor. Controls and candidate used
  the same executor.
- During provenance inspection, one expected answer stored in the evaluator's
  run JSON became visible. The entire development slice is now marked consumed
  and must not be used to tune or validate another candidate.
- No holdout was touched, no stronger model was called, and no benchmark-aware
  production condition was introduced.

## Decision

Do not repeat V2 and do not run the Qwen transfer control. Preserve these
artifacts as negative evidence and remove the rejected product branches after
the ledger is pushed. A future attempt must use a new answer-hidden slice and a
materially different activation seam; broadening this same draft-text detector
again would be tuning against consumed development behavior.
