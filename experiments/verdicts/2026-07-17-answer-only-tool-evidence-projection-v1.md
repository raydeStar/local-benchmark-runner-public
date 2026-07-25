# Answer-only successful-tool-evidence projection v1

**Verdict:** Promoted through product PR
[`#219`](https://github.com/raydeStar/sir-thaddeus/pull/219).

## Claim and scope

This is a harness-capability result, not an MMLU or model-capacity gain. The
candidate deterministically projects one unique verbatim scalar already present
in both the sanitized model draft and a successful local tool result when the
user explicitly requests an answer-only response. It generates no answer,
adds no routing or classifier call, and leaves the ordinary completion
validation and repair path unchanged whenever the proof is absent or ambiguous.

- Product baseline: `672707892c6f7c432bbf757b48e66978bb42d909`
- Product candidate: `7926437866cccb702e32abb3f77daa132fe3ec62`
- Evaluator execution SHA: `25a682b7e746c6ec0f0427e7ee3381669ffd117e`
- Model: `liquid/lfm2.5-1.2b@q4_k_m` (`Q4_K_M`)
- Context/output: `8192` / `512`, temperature `0`
- Network policy: local only

## Development and exact repeat

The frozen 12-item development slice had eight positive file/Wiki scalar
contracts and four negative controls.

| Run | Candidate | Unchanged control | Paired wins/losses | Activation |
| --- | ---: | ---: | ---: | --- |
| Development | `10/12` | `5/12` | `5/0` | five positives, zero negatives |
| Exact repeat | `10/12` | `5/12` | `5/0` | same five positives, zero negatives |

Both candidate runs preserved `12/12` validity. Applied cases used two provider
requests; comparable inactive tool cases used three because they continued
through the existing completion validator. Tool calls remained one per case.

## Disjoint validation

The validation slice was frozen after the exact repeat with eight new positive
semantic mutations and eight new negative response contracts. The unchanged
harness scored `8/16` twice. The valid candidate scored `12/16`, with four
paired wins, zero losses, `16/16` validity, four positive activations, and zero
negative activations.

The first candidate invocation produced the same four correct recoveries but
was invalidated because a positive activation varied from the baseline-derived
prediction. The evaluator was corrected generically: every positive activation
event must be observed, but its boolean state is descriptive; every negative
case still requires `inactive`. No product code, prompt, expected answer,
scorer, or promotion threshold changed. The corrected exact candidate then
passed the frozen validation gate.

## Resources

| Measure | Unchanged samples | Candidate samples | Interpretation |
| --- | --- | --- | --- |
| p95 latency | `3173`, `2757` ms | `3106`, `3177` ms | ranges overlap; no credible regression |
| total tokens | `41843`, `42194` | `42061`, `42502` | small overlapping run variance |
| tool calls | `16`, `16` | `16`, `16` | unchanged |
| peak VRAM | `3262`, `3353` MB | `3297`, `3551` MB | noisy system-level samples; no causal allocation path |

The mechanism itself allocates only bounded strings and regular-expression
matches on CPU. It cannot add a provider or tool call; on each successful
projection it returns before the completion-validator call. The single 3551 MB
peak was not reproduced in the first identical candidate validation sample,
while the unchanged repeat also rose by 91 MB. Treat peak VRAM as noisy but
continue monitoring it in protected CI/package smoke coverage.

## Integrity and regressions

- Production-integrity and tool-manifest preflights passed on every dry run.
- No suite identifier, expected answer, scorer, model ID, or threshold entered
  production code.
- Failed tools, no-tool requests, explanations, plural contracts, ambiguous
  shared spans, and multi-line full-content requests all fail closed.
- Product focused tests passed `16/16`; the complete isolated agent suite passed
  `2406/2406`.
- `dev/test.ps1 -SkipScreenObserveHarness` passed after the fresh worktree's
  solution assets were restored: `2719` tests across five projects, zero
  failures, plus clean build and policy guard.

## Exact commands

```powershell
.\.venv\Scripts\benchrun.exe eval run --config configs\answer-only-tool-evidence-projection-v1.yml --suite answer-only-tool-evidence-oracle-dev-12-v1 --provider lfm12-local --label answer-only-tool-evidence-projection-dev-r1c --mode candidate_harness
.\.venv\Scripts\benchrun.exe eval run --config configs\answer-only-tool-evidence-projection-v1.yml --suite answer-only-tool-evidence-oracle-dev-12-v1 --provider lfm12-local --label answer-only-tool-evidence-projection-repeat-r2 --mode candidate_harness
.\.venv\Scripts\benchrun.exe eval run --config configs\answer-only-tool-evidence-validation-baseline-v1.yml --suite answer-only-tool-evidence-validation-16-v1 --provider lfm12-local --label answer-only-tool-evidence-validation-baseline-r1 --mode harness_full
.\.venv\Scripts\benchrun.exe eval run --config configs\answer-only-tool-evidence-validation-candidate-v1.yml --suite answer-only-tool-evidence-validation-16-v1 --provider lfm12-local --label answer-only-tool-evidence-validation-candidate-valid-r2 --mode candidate_harness
```

## Immutable artifacts

- Development candidate: `runs/20260717-214331-answer-only-tool-evidence-projection-dev-r1c-candidate-harness/run.json` (`66f728abd7c8f40966e04e8ea9ba8012d44d7876d7f81d5a18dc1cc49a5a39d0`)
- Exact repeat: `runs/20260717-214436-answer-only-tool-evidence-projection-repeat-r2-candidate-harness/run.json` (`8dd151caeaf77c9ce0f5dddd4df84949cc33cac42e46275f04d83d419ce509a1`)
- Validation baseline: `runs/20260717-214900-answer-only-tool-evidence-validation-baseline-r1-harness-full/run.json` (`0b68b4453aeb7437a665071a58065ea06a7a1de5bc40f2289c392713b3459331`)
- Validation oracle: `runs/20260717-214941-answer-only-tool-evidence-validation-oracle-r1/run.json` (`fce05ffc4ae91499e61fdb44b89f8d086b78d07f284a8aeddccbc132b8e010f8`)
- Invalid diagnostics-policy run: `runs/20260717-215134-answer-only-tool-evidence-validation-candidate-r1-candidate-harness/run.json` (`c9d828844e838516b83d018245fae6f42011785345529367c0188d198defeaba`)
- Valid candidate validation: `runs/20260717-215435-answer-only-tool-evidence-validation-candidate-valid-r2-candidate-harness/run.json` (`af0e27515729c7c34b2e2d22d12726e8e99aa200852b5b39294925957dd61c8c`)
- Unchanged validation repeat: `runs/20260717-215610-answer-only-tool-evidence-validation-baseline-repeat-r2-harness-full/run.json` (`b04e950cf43bd27ba0d0e0c346380e977f77c9ae554579058a5488d5a4a2e0e9`)

## Remaining uncertainty and rollback

The validation sample is intentionally small and local-only. It establishes a
narrow safe response-contract improvement, not universal tool-grounding quality.
If product CI, package smoke tests, or post-merge monitoring reveal a false
projection, remove `EvidenceBackedAnswerOnlyProjection` and its call in
`CompletionValidationStep`; the ordinary validator/repair path then resumes
unchanged.

## Delivery

- Product merge: `f2d067af4059c65a1462fae24c1d0c70759f8bb9`
- Protected PR CI: passed
- Post-merge `master` test gate: passed
- Windows, Linux, and macOS package builds and smoke tests: passed
- Rolling release publication: passed
- Remote `dev` synchronized to the product merge
- Temporary product experiment branch and worktree removed
