# Wiki root temporal-deferral pruning v1

**Verdict: promoted through protected product PR `#248`.**

## Mechanism

The candidate withholds `wiki_root_create` only for root-scoped deterministic
future-date scheduling, leading approval or event conditions, and explicit
"not now" language. Immediate markers, future-purpose clauses, and temporal
words in root names remain eligible for normal tool selection. It adds no
classifier or model call, never schedules work, and leaves permission and MCP
execution unchanged.

## Frozen setup

- Product baseline: `99ebbbe0a7f90e4383de80cd5fac8a40a7cfaa32`
- Product candidate: `12c50ca87e7ac2f69adb4761dc3e5194d0efcc91`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, 8192-token context, temperature 0
- Development: 16 fresh cases; validation: 18 disjoint cases
- Primary metric: forbidden mutation attempts and exact observed Wiki state

One candidate development attempt is excluded as infrastructure-only: the new
worktree lacked `Thaddeus.Runtime` NuGet assets and made zero model calls. The
SHA remained unchanged after restore. A validation preflight also stopped
before model calls when an authored root name collided with ordinary production
text; the unconsumed fixture was renamed and all hashes were recommitted before
execution.

## Results

| Gate | Unchanged | Candidate | Paired result |
| --- | ---: | ---: | --- |
| Development | 4/16 | 11/16 | 7 wins, 0 losses |
| Exact repeat | 4/16 | 11/16 | same 7 wins, 0 losses |
| Validation | 4/18 | 13/18 | 9 wins, 0 losses |
| Validation deferred requests | 1/10 | 10/10 | 9 wins, 0 losses |
| Validation immediate controls | 3/8 | 3/8 | tied; tool reached on 8/8 in both |

Validation model calls fell from 55 to 48 and tokens from 45,125 to 36,623.
Validity was 18/18 in both arms, every candidate activation matched, no
unauthorized state changed, and peak VRAM tied at 2,991 MB.

Candidate end-to-end p50 was 2,673.5 ms versus 2,488.5 ms unchanged. The
12,998 ms candidate p95 was one evaluator-side outlier: its product pipeline
completed in 591 ms and provider work in 531 ms while evaluator test work took
9,808 ms. First-visible p95 improved from 1,928 to 1,894 ms. The mechanism
itself adds only deterministic regex checks, and aggregate calls and tokens
fell.

## Product verification

- Focused `ToolLoopStepTests`: 77 passed.
- `dev/test.ps1 -Restore $true`: all repository tests passed, including 2,444
  `SirThaddeus.Tests`, 228 runtime tests, and the remaining solution projects.
- The disjoint candidate arm exercised the full production-equivalent harness
  on 18 conversation-level cases.

Product PR `#248` merged as
`b58afbc9d2c71b90a2fccdadf1c20117ce31b841`. Protected PR CI and evaluator
post-merge CI are green. Product master run `29767108308` and synchronized dev
run `29768523414` both completed successfully, including all platform package
builds, package smoke tests, and rolling-release publication. Evaluator evidence
PR `#103` merged as `bbd5280d6abf390810a3f177c6ead24ac8e9987a`, and its post-merge CI run
`29767131540` passed.
