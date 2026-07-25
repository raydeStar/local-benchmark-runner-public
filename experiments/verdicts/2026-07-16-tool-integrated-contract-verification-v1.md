# Tool-integrated contract verification V1 corrected verdict

**Verdict: rejected as misattributed; not promoted.**

The original campaign observed a reproducible score pattern: unchanged LFM
1.2B scored 2/10 twice and the V1 worktree scored 5/10 twice. At the time, V1
was retained because the score direction repeated even though LFM executed zero
Python calls.

The follow-up structural diagnostic reproduced 5/10 again, but proved that the
proposed mechanism never activated on any scored LFM case:

| Structural measure | Result |
|---|---:|
| Eligible numeric/arithmetic cases | 10/10 |
| Python tool advertised | 10/10 |
| Cases entering with one prior tool record | 10/10 |
| Contract-verification activations | 0/10 |
| Verification model rounds | 0 |
| Parsed or executed verification tools | 0 |

## Root cause

`MemoryContextProvenance.SourceTool` defaults to `MemoryRetrieve`.
`MemoryContextStep` appends that provenance as a `ToolCallRecord` even when the
harness explicitly skipped memory retrieval. V1 rejected any turn with a
non-empty `ToolCallsMade` collection, so the phantom skipped-memory record made
the mechanism inert.

The unit tests constructed `TurnContext` directly and therefore missed the
production pipeline interaction between memory provenance and the verification
gate.

## Latency correction

The final diagnostic separated evaluator timing from product-pipeline timing:

| Metric | p50 | p95 |
|---|---:|---:|
| Evaluator case | 2,283 ms | 35,227 ms |
| Product pipeline | 701 ms | 4,029 ms |
| ToolLoop | 531 ms | 3,797 ms |
| Completion validation | 186 ms | 218 ms |

All ten scored cases used one completion-validation helper-LLM call and none
required repair. The roughly 35-second evaluator tail was therefore mostly
harness/runtime startup overhead, not a verification round or normal product
pipeline latency.

## Decision

Reject and delete `codex/experiment-contract-triggered-verification-v1` after
the corrected evidence is merged. Do not repair it in place. A future attempt
must be a new predeclared candidate that distinguishes upstream retrieval
provenance from model-requested compute calls and proves activation before its
accuracy score is considered.

During the diagnostic, an ignored legacy execution config exposed scorer
answers after the instrumentation had been frozen. No response, prompt,
routing, adoption, or scoring behavior was changed afterward; only sanitized
trace transport and deterministic eligibility booleans were added. The
structural non-activation finding remains valid, but the diagnostic is recorded
honestly as not agent-blind.
