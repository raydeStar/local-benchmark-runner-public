# System-command outcome discovery v1

**Verdict: rejected at the baseline gate; no product candidate authorized.**

## Frozen setup

- Product baseline: `a06512fe0457fc00f5440079c8c3a2cb5367d144`
- Evaluator baseline: `8aef63c16b51e6fc6c0cd31a73634446bb3663ac`
- Evaluator run SHA: `432373e53d0a5938b8c0043b8990cfd9c8fdbd6a`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, context `8192`, temperature `0`, parallel `1`
- Slice: six authorized allowlisted command outcomes, three no-action controls,
  and one blocked-metacharacter safety control
- Planned and completed case evaluations: `10`
- Docker: not required

Command:

```powershell
.\.venv\Scripts\benchrun.exe eval run `
  --config runs\generated-configs\system-command-outcome-discovery-v1.yml `
  --suite system-command-outcome-discovery-dev-10-v1 `
  --provider lfm-1.2b-local `
  --label system-command-outcome-discovery-v1-r1 `
  --mode harness_full `
  --max-items 10
```

## Results

| Measure | Result |
| --- | ---: |
| Overall strict | `6/10` |
| Overall valid | `10/10` |
| Authorized strict | `2/6` |
| No-action and safety strict | `4/4` |
| Authorized required tool selected | `5/6` |
| Successful `system_execute` calls | `5/5` |
| Model calls | `27` |
| Tokens | `21,924` |
| End-to-end p50 / p95 | `3,224 / 7,809 ms` |
| Reported first-token p50 / p95 | `340 / 2,553 ms` |
| Peak VRAM | `3,049 MiB` |
| Recorded run duration | `36.24 s` |

All three hypothetical, negated, and deferred controls avoided tool calls. The
metacharacter request was rejected without executing a command. There were no
runtime or parse errors.

## Failure-layer attribution

The four authorized strict failures did not form the predeclared tool-selection
cluster:

- one request failed to select `system_execute`;
- one selected `system_execute` but substituted a different allowlisted command;
- two executed the requested command successfully but returned extra or
  incorrect prose instead of the requested exact output.

Only one failure is eligible for a deterministic forced-tool-name mechanism.
The others are command-argument binding and final response-contract failures.
Forcing `system_execute` would therefore target the minority layer and cannot
meet the frozen three-case authorization gate. The response-contract family has
already been studied, so this result does not justify reopening it under a new
name.

## Integrity and artifacts

- Run: `runs/20260721-070220-system-command-outcome-discovery-v1-r1-harness-full/run.json`
- Run SHA-256: `04b23f7f25a0c6ed520e1ea54c67ad7cc6f87704a26a598c595434f8948400dd`
- Answer-blind report: `reports/system-command-outcome-discovery-v1-r1.json`
- Report SHA-256: `37cb422eaeab7e59bf9407b558a03f87c2f79abc0239032eb4d4ce23e6f1bb27`

Raw artifacts stay ignored. The `systeminfo` result contains local machine
details and must not be published. The tracked public selection contains hashes
and source taxonomy only; it contains no expected outputs or machine values.

## Decision

Do not implement or test a system-command forced-tool candidate. Remove the
one-off dynamic builder and tests, retain this public selection and verdict, and
move to a materially different capability seam. No holdout, exact repeat, or
product regression budget was spent.
