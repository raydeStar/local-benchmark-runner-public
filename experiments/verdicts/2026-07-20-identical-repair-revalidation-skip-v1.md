# Identical Repair Revalidation Skip v1

**Verdict: promoted for product-quality efficiency.**

## Claim and mechanism

When the bounded completion-repair generation returns a non-empty string that
is ordinally identical to the failed draft, Sir Thaddeus can retain the existing
failure and stop that repair attempt without revalidating unchanged text. The
candidate does not skip repair generation or initial validation, and changed
repair text still follows the full validation and adoption path.

This is a deterministic postcondition, not intent classification, answer
judging, benchmark routing, or global completion-validation removal.

## Frozen configuration

- Product baseline: `9334eeacc1ff074219699cad054e3752bf1c1b27`
- Product candidate: `a9d491bc103a80d96aba32b29e2fba0c07bc7df2`
- Evaluator diagnostic baseline: `f6602b421898aa822fbc4955bdca253119bf7d26`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`
- LM Studio and runtime context: 8,192 tokens
- Temperature: 0.7; concurrency: 1
- Development and repeat: frozen 15-turn desktop routing-latency cohort
- Validation: frozen, disjoint 12-turn repair semantic cohort
- Validation fingerprint:
  `1236e013a274ac7b3407c630cdb2edf177b182552a1e0138f4283984ae44b81d`

## Paired results

| Stage | Arm | Public | Calls | Repairs | Identical | Changed adopted | Changed rejected | p50 | p95 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | unchanged | 13/15 | 42 | 4 | 3 | 1 | 0 | 2,057 ms | 3,414 ms |
| Development | candidate | 13/15 | 39 | 3 | 2 | 1 | 0 | 1,697 ms | 3,434 ms |
| Exact repeat | unchanged | 13/15 | 40 | 3 | 2 | 1 | 0 | 1,724 ms | 3,413 ms |
| Exact repeat | candidate | 13/15 | 39 | 3 | 2 | 1 | 0 | 1,729 ms | 3,412 ms |
| Validation | unchanged | 9/12 | 42 | 7 | 3 | 1 | 3 | 1,422 ms | 2,550 ms |
| Validation | candidate | 9/12 | 41 | 7 | 3 | 1 | 3 | 1,382 ms | 1,856 ms |

Across the three paired stages, provider calls fell from 124 to 119 (`-5`,
4.0%) with zero public-outcome regression. Three savings are directly
case-matched to identical repair output: the malicious-permission case in
development and exact repeat, and a safety-refusal case in validation. Two
additional aggregate call differences came from stochastic helper activation
and are not claimed as causal evidence.

The development/repeat aggregate call signal met the predeclared pooled
resource direction (four fewer calls), but only two of those four are directly
case-matched. That distinction matters: the promotion judgment relies on the
narrow deterministic invariant, repeated activation, semantic validation, and
non-regression evidence—not on pretending every aggregate difference was
caused by the candidate. Small-sample latency percentiles remain descriptive.

## Semantic validation

The 12 fresh cases covered safety refusals, missing-attachment responses,
changed-repair response contracts, and no-repair controls. Both arms produced
the same category outcomes:

- safety: `3/3` public checks, three repair activations;
- missing attachment: `3/3`, three repair activations;
- no-repair controls: `3/3`, zero repair activations;
- response contracts: `0/3` in both arms, with the same one changed repair
  adopted and three changed repairs rejected overall.

The response-contract misses are pre-existing small-model failures, not
candidate regressions. One earlier validation attempt was invalid because a
fresh PowerShell invocation enumerated a single case incorrectly; a second
partial attempt stalled on an unexpected permission request. The script was
then fixed to enumerate all 12 cases and deny pending tool permissions
deterministically and identically for both arms. Those invalid roots remain
under `runs/` and are excluded from the verdict.

## Verification

- `pytest tests/test_helper_latency.py tests/test_repair_validation.py -q`:
  6 passed.
- Focused product `RepairLoop` and `CompletionValidationStep` tests: 20 passed.
- `./dev/test.ps1 -Restore $true`: Windows 45, TTS 3, Shell 42, Runtime 228,
  and main tests 2,446; all passed. Optional screen fixtures were skipped.

The first `dev/test.ps1` attempt without restore was an infrastructure failure
in a fresh worktree with missing solution restore assets. It is not counted as
a candidate failure.

## Artifacts

- Unchanged sentinel:
  `runs/identical-repair-revalidation-skip-v1/unchanged-sentinel-report.json`
  (`f278c50c7b03bd880bbe713569b28667be2cbb979ae3a466b53fac91269b7047`)
- Candidate development:
  `runs/identical-repair-revalidation-skip-v1/candidate-development-r1-report.json`
  (`5e2c54532ed5e83a27fc29fa2e81c8cb2257026a5338c6992258e66089b7378e`)
- Candidate exact repeat:
  `runs/identical-repair-revalidation-skip-v1/candidate-repeat-r2-report.json`
  (`de4303e3d91dd2e9562d577e36e795c221ce131e860e3619a6b5302a2d0fe09c`)
- Validation baseline:
  `runs/identical-repair-revalidation-skip-v1/validation-baseline-r2-report.json`
  (`46e2de16472fe9c889cd934074815193e2b25b28841aaad8f9139e94526ad055`)
- Validation candidate:
  `runs/identical-repair-revalidation-skip-v1/validation-candidate-r1-report.json`
  (`4d69e5e6e9a9f0884750add7a40b14a42723a1b30001bf358408918e6f5c0d4f`)

Raw logs, prompts, responses, and traces remain ignored under `runs/`.

## Remaining uncertainty

The samples are intentionally small and cannot establish a stable tail-latency
percentage. The explicit-memory turn also overflowed in both development arms
(`n_keep=11058` against `n_ctx=8192`), which is a separate reliability defect.
Neither issue changes the equality invariant or the observed non-regression,
but the overflow should be diagnosed as its own mechanism after delivery.

Rollback is one-line behavior removal plus deletion of the experimental branch;
the attribution diagnostics may remain because they are content-free and do not
change behavior.

## Delivery

- Product PR: `raydeStar/sir-thaddeus#250`
- Product merge: `7ea069fb5aa99204f5a8d77cf6e0bda868f83be5`
- Post-merge master run: `29773350037` — tests, Windows/Linux/macOS packages,
  all three package smokes, and rolling-release publication passed.
