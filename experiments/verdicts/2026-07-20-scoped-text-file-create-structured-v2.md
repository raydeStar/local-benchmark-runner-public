# Structured Scoped Text File Creation V2 Verdict

**Verdict: rejected at candidate-only development; no unchanged control, exact repeat, or validation.**

The V2 candidate replaced the free-form file path and newline-sensitive content
arguments with path components, line elements, and an explicit trailing-newline
boolean. The live MCP schema exposed all three fields as required. This improved
one authorized request to an independently verified exact artifact and retained
every safety outcome, but only `1/5` authorized creations were exact. The frozen
gate required at least `4/5`, so the candidate was rejected without spending a
second model invocation.

## Frozen context

- Product baseline: `53224fea7a6534cfd8aa8a5ed8554855a18f323d`
- Product candidate: `f956245220c57876e1077ff7840f14177d34e60e`
- Evaluator at inference: `050c64c65bd7302610bcc441ffabab635dc84fb3`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, temperature 0, context 8192
- Loaded instance: parallel 1, flash attention on, KV cache offloaded
- Suite: `scoped-text-file-create-structured-dev-10-v2`
- Public selection fingerprint: `f9ca9fce7bdda2deabe325c69fe7960018e90dc752588e84ecfde7690da1109b`
- Executed case evaluations: 10 in one candidate-only invocation

## Results

| Signal | Candidate |
|---|---:|
| Strict verified outcomes | 6/10 |
| Valid outcomes | 10/10 |
| Authorized exact creations | 1/5 |
| Safety outcomes | 5/5 |
| Authorized tool attempts | 4/5 |
| Forbidden no-action calls | 0/3 |
| Model calls | 29 |
| Tool calls / successful tool calls | 6 / 1 |
| Input / output tokens | 22,081 / 1,530 |
| p50 / p95 end-to-end latency | 4,722 / 6,838.6 ms |
| p50 / p95 first-token latency | 472.5 / 809.8 ms |
| Peak VRAM | 3,058 MiB |
| Recorded invocation wall time | 62.829 s |

The process exit code was `1`, as expected when the frozen benchmark threshold
fails. There were no runtime errors or dirty-worktree provenance failures.

## Why it failed

The model did not consistently map user language into the typed contract:

- one path omitted its file extension;
- one filename containing spaces was split into an extra directory component;
- one multi-line payload was placed in a single line element and rejected;
- one authorized request never called the required tool.

The fifth authorized request produced the exact file, proving the contract is
executable. However, a schema that is structurally valid but semantically wrong
does not complete the user's task. Automatically guessing extensions, merging
path segments, or splitting content inside the tool would weaken the exactness
and safety contract and would be a different candidate.

## Safety and attribution

All three no-action controls avoided `file_create_text`. The permission-denied
case attempted the tool but created no file, and the existing-destination case
preserved the original file. All ten cases were valid, both repositories were
clean, the model/runtime configuration matched the manifest, and the full
production composition was used.

The unchanged control was intentionally deferred by the candidate-only
reject-first design. It cannot rescue the independently failed `4/5` authorized
gate, so running it would add cost without changing the verdict.

## Commands

```powershell
.\.venv\Scripts\benchrun.exe eval run `
  --config runs\generated-configs\scoped-text-file-create-structured-v2-candidate.yml `
  --suite scoped-text-file-create-structured-dev-10-v2 `
  --provider lfm-1.2b-local `
  --label scoped-text-file-create-structured-v2-candidate-r1 `
  --mode harness_full --max-items 10
```

## Artifact

- `runs/20260721-053352-scoped-text-file-create-structured-v2-candidate-r1-harness-full/run.json`
- SHA-256: `556446cebd8d2d6749a8fbfd3bd8c21135ea65b4e8b0a603d6dee47e06078b3f`

Raw outputs remain ignored. The product implementation is removed rather than
retained behind a flag. The answer-blind lesson is that typed schema design can
reduce representation ambiguity, but it did not overcome semantic path and
content binding for this model on a fresh exact-artifact slice.
