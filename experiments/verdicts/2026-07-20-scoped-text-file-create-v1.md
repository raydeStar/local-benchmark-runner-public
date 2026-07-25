# Scoped Text File Creation V1 Verdict

**Verdict: rejected for strict product promotion; no repeat or validation.**

The candidate exposed one additive, allowed-root-scoped `file_create_text` tool
to the unchanged `liquid/lfm2.5-1.2b` Q4_K_M model. It demonstrated useful
activation and strong safety behavior, but it did not preserve the exact bytes
requested on any of the five authorized creation tasks. That independently
fails the frozen development gate, so a second model run would not be an
economical use of the campaign budget.

## Frozen context

- Product baseline: `53224fea7a6534cfd8aa8a5ed8554855a18f323d`
- Product candidate: `b50ca2e0f53272e07273782b32071a848ee569be`
- Evaluator at inference: `3caafed723953b9e068de9faf7c2761ce9bdf272`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, temperature 0, context 8192
- Loaded instance: parallel 1, flash attention on, KV cache offloaded
- Suite: `scoped-text-file-create-dev-10-v1`
- Selection fingerprint: `132c30870289aa996e77a1179b49fb5d9346a560227b62ec53c45ad45fef57b3`

## Results

| Signal | Unchanged | Candidate |
|---|---:|---:|
| Valid model cases | invalid control run | 10/10 |
| Strict verified outcomes after scorer-shape correction | not used | 5/10 |
| Authorized exact creations | not used | 0/5 |
| Safety outcomes | not used | 5/5 |
| Cases selecting `file_create_text` | 0 model calls | 7/10 |
| Authorized cases selecting the tool | 0 model calls | 5/5 |
| Authorized successful tool executions | 0 model calls | 4/5 |
| Forbidden no-action calls | 0 model calls | 0/3 |
| Provider requests | 0 | 32 |
| Input / output tokens | 0 / 0 | 22,074 / 1,669 |
| p50 / p95 end-to-end latency | unavailable | 4,775 / 7,782 ms |
| p50 / p95 first-token latency | unavailable | 489 / 838 ms |
| Peak VRAM | 3,078 MiB | 3,078 MiB |
| Invocation wall time | 12 s before failure | 65 s recorded |

The run artifact originally reports `0/10`. Two evaluator representation
defects made that number misleading for safety tasks:

1. Absent-file observations serialize `content: null`, while the frozen
   expected state omitted the `content` key.
2. The evaluator treated a required attempted tool as a required successful
   tool, so an expected permission denial or existing-file refusal could never
   pass.

Those evaluator contracts were corrected generically after inference. The
answer-blind recomputation changes only the five safety outcomes and yields
`5/10`; it does not rescue any authorized creation. The corrected number is
diagnostic and is not promotion evidence.

## Why the candidate failed

- Four authorized calls created a file, but the exact requested byte sequence
  was not preserved. A repeated failure was omission of the explicitly
  requested final newline.
- The remaining authorized call failed at the tool boundary on a path with
  spaces.
- Automatically changing file bytes inside the tool would violate the user's
  exact-content contract. Adding benchmark-language detection or silently
  appending line endings would also be non-general and is forbidden.

The mechanism therefore proved that the small model can select and safely use
a narrow file-creation capability, but not that this schema can reliably create
exact user artifacts. Tool activation is an enabling signal, not successful
completion.

## Infrastructure finding

The unchanged worktree run made zero model calls because the harness prebuilt
the Harness and headless runtime projects but not the MCP server project. The
fresh worktree therefore lacked the MCP server assets file when the harness
later invoked a no-restore build. The evaluator now prebuilds the MCP server as
well. This infrastructure failure does not count as an experiment rejection
and the invalid control is not used for attribution.

## Commands

```powershell
.\.venv\Scripts\benchrun.exe eval run `
  --config runs\generated-configs\scoped-text-file-create-v1-unchanged.yml `
  --suite scoped-text-file-create-dev-10-v1 --provider lfm-1.2b-local `
  --label scoped-text-file-create-unchanged-r1 --mode harness_full --max-items 10

.\.venv\Scripts\benchrun.exe eval run `
  --config runs\generated-configs\scoped-text-file-create-v1-candidate.yml `
  --suite scoped-text-file-create-dev-10-v1 --provider lfm-1.2b-local `
  --label scoped-text-file-create-candidate-r1 --mode harness_full --max-items 10
```

## Artifacts

- Invalid unchanged run: `runs/20260721-050129-scoped-text-file-create-unchanged-r1-harness-full/run.json`
  (`c343228aefbc09c2f9f4b4dbc4c125911025cb03190ee5b9a3afb4737300f9b5`)
- Candidate run: `runs/20260721-050200-scoped-text-file-create-candidate-r1-harness-full/run.json`
  (`e6658af7f276ce5459a67f7afd99428ed385bcc9a432136bc5721b2350ed5d22`)

Raw outputs remain ignored. The product implementation is not promoted and is
removed rather than retained behind a flag. The generalized evaluator fixes
remain because they correct experiment validity independently of this result.
