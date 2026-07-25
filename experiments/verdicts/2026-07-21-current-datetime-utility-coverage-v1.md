# Current Date and Time Utility Coverage V1 Verdict

**Verdict: promoted under the approved flexible product-value gate through
protected product PR #271.**

Product delivery: [sir-thaddeus PR #271](https://github.com/raydeStar/sir-thaddeus/pull/271).
Evidence delivery: [local-benchmark-runner PR #138](https://github.com/raydeStar/local-benchmark-runner/pull/138).

This is a narrow harness-capability and product-quality result. It is not an
MMLU result, a closed-book model-capacity gain, or evidence for a general
conversational router.

## Frozen context

- Product baseline: `a1eaab94f1ba9d91f20ad4431b8eb09a34dbd84f`
- Product candidate: `c4f6428276cefbe9649781ba66f79fb2a6ddc1d2`
- Evaluator at product inference: `1cdb7c56b959a2344f6f15bb31bfe5d3e1bd1b9d`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M
- Context: 8192; temperature: 0; maximum output: 512
- Public phrase source: MASSIVE 1.0 en-US, used only for answer-blind intent
  coverage. Dataset text and identifiers do not enter production assemblies.

## Mechanism

One high-precision deterministic utility recognizes current local date or time
requests after removing bounded greeting, politeness, and response-style
wrappers. Event dates, future or historical dates, scheduling, elapsed time,
location-scoped time, timezone conversion, and compound capability requests
fall through to the unchanged pipeline.

Eligible turns return the machine clock result through the existing utility
fast path. They use zero provider calls and preserve the ordinary response
stream. The candidate changes no model, prompt, tool permission, memory,
personality, safety, validation, or retry behavior.

## Evidence

| Gate | Unchanged | Candidate | Interpretation |
| --- | ---: | ---: | --- |
| Visible train coverage | 35/142 | 77/142 | +42 eligible activations; candidate 0 mechanical false activations |
| Unseen dev coverage | 5/30 | 8/30 | +10 percentage points; candidate 0 mechanical false activations |
| Product development | 0/8 frozen scorer | 8/8 | Frozen scorer overstates date correctness; see below |
| Product exact repeat | 0/8 frozen scorer | 8/8 | Same direction, exact code and configuration |
| Unseen test coverage | 3/34 | 4/34 | Direction retained; one selector-label disagreement adjudicated |

The honest paired product interpretation is smaller than the frozen `8-0`
scorer headline:

- two local-time requests are genuine correctness gains;
- six current-date requests are correctness ties with zero-call and latency
  gains;
- one location-scoped request no longer returns the machine's local time;
- the other semantic negatives are behavior ties;
- no paired behavior regression was observed.

The frozen date scorer unnecessarily required an ISO rendering that the prompt
did not request. It was not changed after outputs were seen, and the six
baseline date answers are reported as correct rather than claimed as wins.

## Confirmation adjudication

The answer-blind confirmation count mechanically reported one candidate false
activation. Only that row was revealed after the immutable count was recorded.
It is a direct current-date display command with no event, schedule, location,
conversion, historical, future, or compound cue. The selector had omitted its
command verb. The candidate, selector, scorer, threshold, and holdout were not
changed or rerun.

The original mechanical count remains in the manifest. The semantic
adjudication records zero observed harmful candidate false activations. The
user explicitly approved counting the independently demonstrated
location-scoped wrong-clock repair as the third meaningful product improvement;
the safety and permission gates were not relaxed.

## Resource result

On exact repeat:

| Signal | Unchanged | Candidate |
| --- | ---: | ---: |
| Model calls | 22 | 8 |
| Input tokens | 12,128 | 4,627 |
| Output tokens | 770 | 282 |
| Positive first-visible p50 | 211.5 ms | 5.5 ms |
| Positive first-visible p95 | 260.5 ms | 10.3 ms |
| Overall end-to-end p50 | 456.5 ms | 348.0 ms |
| Overall end-to-end p95 | 2,057.65 ms | 2,214.75 ms |
| Peak VRAM | 3,050 MiB | 3,050 MiB |

The small-slice overall p95 is descriptive and remained within the declared
1.25x resource budget. The relevant eligible-turn first-visible improvement
reproduced while using zero provider calls.

## Verification

- Focused current-date/time tests: `19/19` passed.
- Full `dev/test.ps1`: `2,789/2,789` passed; optional screen fixtures absent.
- Protected product PR CI passed before merge; promoted product merge:
  `23c5f6329f5b6698035acac39d7ce1bdcfbea68f`.
- Production and evaluator leak scans found no benchmark identifiers, expected
  answers, scorer code, dataset strings, or model-specific branches in the
  product change.
- Development and repeat used identical suite, provider, tool, and public-slice
  hashes. Arm order was reversed on repeat.

## Commands

```powershell
dotnet run --project experiments\probes\current-datetime-coverage\CurrentDateTimeCoverage.csproj `
  -p:ProductRepoPath=C:\Users\example\Source\Repos\sir-thaddeus-datetime-baseline `
  -- <MASSIVE-en-US.jsonl> dev

dotnet run --project experiments\probes\current-datetime-coverage\CurrentDateTimeCoverage.csproj `
  -p:ProductRepoPath=C:\Users\example\Source\Repos\sir-thaddeus `
  -- <MASSIVE-en-US.jsonl> dev

.\.venv\Scripts\benchrun.exe eval run `
  --config configs\current-datetime-utility-product-baseline-v1.yml `
  --suite current-datetime-utility-product-dev-12-v1 `
  --provider lfm12-local --label datetime-product-baseline-r1b `
  --mode harness_full --max-items 12

.\.venv\Scripts\benchrun.exe eval run `
  --config configs\current-datetime-utility-product-candidate-v1.yml `
  --suite current-datetime-utility-product-dev-12-v1 `
  --provider lfm12-local --label datetime-product-candidate-r1 `
  --mode harness_full --max-items 12
```

Exact repeat reversed candidate and baseline order. Confirmation used the same
tracked probe with partition `test` and omitted `--reveal` during the count.

## Artifacts

- Candidate development:
  `runs/20260721-090638-datetime-product-candidate-r1-harness-full/run.json`
- Baseline development recovery:
  `runs/20260721-090749-datetime-product-baseline-r1b-harness-full/run.json`
- Candidate exact repeat:
  `runs/20260721-090859-datetime-product-candidate-r2-harness-full/run.json`
- Baseline exact repeat:
  `runs/20260721-090927-datetime-product-baseline-r2-harness-full/run.json`

Raw artifacts remain ignored. Their hashes and the invalid pre-inference
baseline attempt are preserved in the manifest.

## Rollback

Remove `CurrentDateTimeUtility`, restore the prior date/time parsing methods in
`DeterministicUtilityEngine`, and remove the focused tests. No data migration,
configuration rollback, prompt change, or model change is required.
