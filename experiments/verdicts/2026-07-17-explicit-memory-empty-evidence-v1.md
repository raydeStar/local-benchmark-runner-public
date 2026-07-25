# Explicit memory empty evidence v1

**Verdict: rejected after development; no repeat or validation consumed.**

## Mechanism

When production memory prefetch succeeds with zero relevant items on a
conservative explicit personal-recall request, inject one truthful negative-
evidence block through the existing remembered-context channel. Do not add a
model or MCP call, alter tool exposure, or represent failures as empty memory.

Product baseline: `45bb532f07c5dd08038ec172261ab37c9f35c9df`

Candidate: `d5c5c680ea94cf151aaffc3cecf6b8998dba364b`

Model: `liquid/lfm2.5-1.2b`, Q4_K_M, LM Studio held at 16,384 context,
temperature 0.7, one concurrent request. The exact original 8,192-token
provider configuration was restored.

## Development result

| Arm | Empty-memory checks | Non-stub checks | Calls | Permissions | p95 first visible | p95 end to end | Peak GPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged | 1/3 | 4/6 | 26 | 0 | 1,913 ms | 3,315 ms | 3,440 MiB |
| Candidate | 1/3 | 4/6 | 26 | 0 | 2,431 ms | 3,835 ms | 3,440 MiB |

The candidate activated on two of three intended turns and zero of three
negative controls. Static tests prove that successful stored content,
retrieval failure, writes, ordinary personal chat, and general-knowledge uses
of “remember” do not receive the empty-memory block.

The default-editor recall was suppressed by the existing memory-intent
classifier, so the candidate failed its required three-of-three activation
gate. More importantly, raw paired inspection showed no outcome win on the two
activated turns: both candidate answers were materially the same as their
unchanged counterparts. Provider calls, permission prompts, and actual MCP
tool behavior were identical. P95 latency was directionally slower but remained
inside the 1.25x hard gate.

The tracked lexical scorer undercounted truthful empty-memory wording such as
“isn't a stored fact” in both arms. This does not change the verdict: manual
paired inspection found no candidate advantage, and scoring was not relaxed
after seeing outputs.

## Interpretation and stop rule

Existing onboarding context already caused the small model to infer that the
isolated profile was empty. Repeating the same fact in a remembered-context
block was redundant. Do not tune the detector around the consumed third prompt
or weaken the gate.

This is the third consecutive valid rejection after the pre-permission no-op
candidate and read-only write-pruning candidate. Per the experiment contract,
pause autonomous behavioral experiments and recalibrate before selecting a new
mechanism.

No benchmark identifiers, expected answers, scorer imports, model-specific
branches, or stronger-model calls entered production code. The product branch
is deleted; ignored raw artifacts and this verdict remain in the evaluator.
