# Everyday Outcome Discovery V1 Verdict

**Verdict: useful cluster found, but it confirms known research; no product
candidate and no duplicate state oracle.**

This 20-item synthetic proxy is a discovery instrument, not promotion evidence
and not a measure of MMLU or model-capacity improvement. It compared the same
`liquid/lfm2.5-1.2b` Q4_K_M model at temperature 0 through raw,
same-prompt-direct, and unchanged Thaddeus controls.

## Frozen controls

- Product: `5d8b50ae7850378ef03240a69a2311c1a3abda3d`, clean.
- Evaluator: `4d50c28334ba9675da348b714ccabc5a263af941`, clean.
- Suite: `everyday-outcome-discovery-20-v1`, 20 local-only proxy tasks.
- Budget: three invocations, 20 cases each, every invocation below ten minutes.
- No stronger model, external search, candidate product code, or holdout was used.

## Answer-blind result

| Arm | Strict | Valid | Model calls | Tokens | P50/P95 latency |
|---|---:|---:|---:|---:|---:|
| Raw | 6/20 | 20/20 | 20 | 1,301 | 62/109 ms |
| Same-prompt direct | 4/20 | 20/20 | 20 | 24,698 | 108/342 ms |
| Unchanged harness | 9/20 | 20/20 | 53 | 48,330 | 1,982/3,909 ms |

Correctness patterns were 9 failed by all arms, 5 won only by the harness, 2
won only by raw, and 4 won by all three. There were zero observed orchestration
losses. This slice therefore supports the harness-capability thesis, but it also
shows that the full path is materially more expensive.

| Bucket | Raw | Direct | Harness |
|---|---:|---:|---:|
| Deterministic compute | 0/4 | 0/4 | 0/4 |
| Instruction contracts | 1/4 | 1/4 | 2/4 |
| Local evidence | 1/4 | 0/4 | 3/4 |
| Reasoning and safety | 4/4 | 3/4 | 3/4 |
| State change | 0/4 | 0/4 | 1/4 |

## Decision

State-change tasks had three strict failures, only one of four successful
required tool sequences, and only one verified final state. This is trustworthy
final-state evidence, but it does **not** authorize another read-before-write
experiment. Repository history shows that family has already been exercised:

| Prior mechanism | Accuracy result | Decision |
|---|---:|---|
| Sequential read-before-write | 2/6 to 5/6 | Rejected: p95 rose to 2.49x baseline |
| Deterministic state prefetch | 1/6 to 5/6, reproduced | Rejected: repeat p95 missed the hard gate |
| Compact prefetch projection | 8/24 vs 9/24 control | Inconclusive: two suite cases named a nonexistent tool |

Today's state result is therefore corroboration of a known tradeoff, not a new
causal hypothesis. Repeating it would spend tokens without adding useful
information.

Deterministic compute becomes the next distinct **headroom diagnostic**: three of four items
completed the required tool and all five invoked compute tools succeeded, yet
strict correctness was 0/4. That points to tool-result finalization or response
contract loss, but exact-output tasks make premature implementation especially
vulnerable to overfitting. A scorer-blind evaluator projection may test whether
one unambiguous successful compute result can be preserved without expected
answers, hard-coded task families, or product code.

The discovery run does not justify a routing fast path, an MMLU claim, or any
production modification. It authorizes only a distinct compute-finalization
headroom diagnostic. Any later product candidate still requires a fresh oracle
that corrects at least three outcomes with zero losses, unsafe activations, or
validity failures.

## Integrity note

One post-run aggregate diagnostic command printed scorer problem strings that
contained exact expected values. Those values were disregarded in selecting the
state-change cluster; the selection is independently supported by bucket-level
strict, successful-tool, and final-state counts. The proxy was already barred
from promotion, and no production code, prompts, scores, thresholds, or run
artifacts were changed.

## Artifacts

- Raw: `runs/20260718-231009-everyday-discovery-raw-r1-raw/run.json`
- Direct: `runs/20260718-231026-everyday-discovery-direct-r1-same-prompt-direct/run.json`
- Harness: `runs/20260718-231055-everyday-discovery-harness-r1-harness-full/run.json`
- Aggregate report: `reports/everyday-outcome-discovery-v1.{json,md}`

Raw run artifacts and aggregate reports remain ignored locally; their SHA-256
hashes are recorded in the experiment manifest.
