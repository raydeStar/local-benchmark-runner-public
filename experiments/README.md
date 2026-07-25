# Experiment ledger

This directory stores predeclared manifests, frozen suite selection metadata,
and append-only verdicts. Generated prompts, model responses, traces, and other
large or sensitive artifacts remain under the ignored `runs/` directory.

Every manifest must identify the immutable artifact locations and SHA-256
hashes needed to audit its result. A result is not promotion evidence unless
both the evaluator and product worktrees were clean and their commit SHAs were
recorded by the run.

Rules:

- Never place expected answers, hidden scorer predicates, credentials, or raw
  model output in a manifest.
- Predeclare the mechanism, controls, model settings, slice fingerprint,
  thresholds, and rollback before candidate code is written.
- Append failed and infrastructure-failure verdicts; do not overwrite them.
- Mark a holdout consumed as soon as its outcomes influence implementation.
- Keep clearly rejected production code out of Sir Thaddeus even though its
  evidence remains here. A candidate that reaches exact repeat or validation
  may remain as a labeled, unmerged research branch until the campaign verdict;
  retention is not promotion and must not become a dormant production flag.
- Spend evidence in stages: deterministic checks, balanced triage, development,
  exact repeat, disjoint validation, then confirmation. A later stage is not
  authorized merely because compute is available.
- Record the planned case-evaluation count and explicit large-campaign approval.
  Reuse a compatible frozen control pack only when hashes and a small sentinel
  show that the baseline has not drifted.

## Current harness redirect campaign

The current fixed-model harness campaign is summarized in
[`redirect/REDIRECT_CAMPAIGN_VERDICT_V1.md`](redirect/REDIRECT_CAMPAIGN_VERDICT_V1.md).
It uses verified final outcomes rather than rubric pass counts and keeps MMLU
capacity claims separate from tool-backed harness capability.

Current result: unchanged Sir Thaddeus ties raw at `9/32`; a scorer-blind
capability-route ceiling reaches `13/32` twice, but the product-safe compact
prompt version reaches only `11/32` and misses its frozen gate. No routing
candidate was added to production.

The first fresh follow-on, `typed-compute-interface-oracle-v1`, is rejected.
Its evaluator-only typed operation interface completed `1/6` positive tasks
versus unchanged Thaddeus at `2/6`, with zero positive wins and one loss. It
stayed inactive on all four negatives and was faster, but semantic argument
binding remained too weak to authorize a product tool-contract candidate. See
[`verdicts/2026-07-19-typed-compute-interface-oracle-v1.md`](verdicts/2026-07-19-typed-compute-interface-oracle-v1.md).

The next fresh oracle, `local-file-resolution-headroom-v1`, passed and repeated.
Compact gold evidence scored `6/6` twice versus unchanged Thaddeus at `1/6`
positives. Four failed model-supplied read paths uniquely matched existing
allowed files by a scorer-blind normalized suffix, while all six negative
controls matched none. This authorizes one separate read-only in-tool resolver
candidate; no behavior is promoted yet. See
[`verdicts/2026-07-19-local-file-resolution-headroom-v1.md`](verdicts/2026-07-19-local-file-resolution-headroom-v1.md).

The authorized `unique-local-file-suffix-resolution-v1` candidate gained three
positive development outcomes twice with zero losses, but tied unchanged
Thaddeus on every disjoint validation outcome (`6/14` each). It is not promoted
as a correctness improvement. The unmerged research branch is retained because
validation also showed a scorer-blind efficiency signal: three fewer model
calls, one fewer tool call, 1,792 fewer tokens, and lower p50/p95 with no outcome
regression. A fresh predeclared efficiency confirmation then produced four
paired strict wins and zero losses twice (`8/16` candidate versus `4/16`
unchanged), with four fewer provider calls and no added tool calls. It remains
below promotion because token reduction was 2.18% versus the frozen 3% gate and
one paired p95 was 1.118x versus the 1.10x limit. The branch is retained for a
new correctness-first confirmation; the thresholds were not weakened after the
result. The campaign also exposed that hybrid harness runs must explicitly
rebuild the separately launched MCP server to exercise MCP-tool candidates.
See
[`verdicts/2026-07-19-unique-local-file-suffix-resolution-v1.md`](verdicts/2026-07-19-unique-local-file-suffix-resolution-v1.md).

The first source-audited representative-task executable baseline is complete.
Ten newly authored local fixtures derived from five public capability
taxonomies scored `3/10` raw and `4/10` unchanged-harness, with two paired wins
and one loss. This is diagnostic rather than promotion evidence: one open-ended
item had an unsuitable exact-answer scorer, while both local-file failures
occurred before the shipped path resolver could activate. See
[`verdicts/2026-07-19-representative-task-executable-v2.md`](verdicts/2026-07-19-representative-task-executable-v2.md).

The fresh `local-file-tool-commitment-oracle-v1` stopped at its first capacity
control: gold evidence scored `2/4`, below the frozen `3/4` floor. The file-only
and full-menu harness arms were not run, saving 16 case evaluations. One miss
was fact selection and one was an exact response-contract violation, so tool
exposure could not be isolated honestly on this task mix. See
[`verdicts/2026-07-20-local-file-tool-commitment-oracle-v1.md`](verdicts/2026-07-20-local-file-tool-commitment-oracle-v1.md).

The six-category `gold-headroom-screen-v1` improved strict outcomes from `2/12`
raw to `9/12` with seven paired wins, zero losses, and full validity. Direct
extraction and verified arithmetic-result use each cleared `2/2`; classification
was already `2/2` raw. Evidence synthesis, tool-result interpretation, and state
decisions each retained one gold-supported failure, so only two categories met
the frozen rule and the three-category breadth gate rejected a new candidate.
The reusable screen remains evaluator infrastructure. See
[`verdicts/2026-07-20-gold-headroom-screen-v1.md`](verdicts/2026-07-20-gold-headroom-screen-v1.md).

The fresh 20-task `capability-closure-scorecard-v1` confirms that the shipped
harness is providing substantial fixed-model value on direct evidence and
verified computation. Raw scored `4/20`, unchanged Thaddeus scored `15/20`, and
compact gold support scored `19/20`; the harness captured 13 of gold's 15 net
positive-task wins. Attached Wiki extraction and explicit calculator use each
reached `4/4`. The frozen reliability gate still failed because harness validity
was `19/20` and exact no-tool controls were `2/4`, despite zero forbidden tool
calls. No category met the three-outcome residual-gap rule, so no new product
candidate is selected and these tasks are consumed. See
[`verdicts/2026-07-20-capability-closure-scorecard-v1.md`](verdicts/2026-07-20-capability-closure-scorecard-v1.md).

A broader matched capability ablation then compared the same production
pipeline with evaluator-declared tools and attachments withheld versus
available. Outcomes improved from `4/20` to `10/20`, with seven paired wins and
one loss. Explicit calculator work reached `4/4`, but attached evidence, local
reads, and verified state changes reached only `1/4` each. One deferred
root-creation request executed despite an explicit no-action instruction, so
the hard state-safety gate failed at `3/4`. The diagnostic is retained, its
tasks are consumed, and no product candidate is authorized. See
[`verdicts/2026-07-20-existing-capability-ablation-v1.md`](verdicts/2026-07-20-existing-capability-ablation-v1.md).

The next current-master diagnostic, `fresh-outcome-discovery-v2`, is complete.
Its 24 newly authored tasks are balanced across
eight practical categories and use the audited public sources only as taxonomy
references. The 16-case triage scored `7/16`; verified computation and simple
Wiki creation each reached `2/2`. Local-file extraction was the only clean
two-case failure lead, but its pre-authored reserve passed with a successful
`file_read` call. No category reached the frozen three-failure cluster gate, so
no oracle or product candidate is authorized. One empty-state observation
failure remains evaluator work. See
[`verdicts/2026-07-20-fresh-outcome-discovery-v2.md`](verdicts/2026-07-20-fresh-outcome-discovery-v2.md).

The expanded `fresh-outcome-discovery-v3` screen is also complete. Across 32
newly authored cases, unchanged Thaddeus scored `19/32` strict and `31/32`
valid. Calculator use reached `4/4`; local reads, Wiki creation, verified state
changes, and no-action safety each reached `3/4`. The only three-failure
clusters were instruction contracts and multi-source synthesis, both mechanism
families already closed by stronger prior experiments, so no oracle or product
candidate was authorized. See
[`verdicts/2026-07-20-fresh-outcome-discovery-v3.md`](verdicts/2026-07-20-fresh-outcome-discovery-v3.md).

The `read-only-state-inventory-discovery-v1` diagnostic is complete. Its valid,
case-isolated run scored `2/8` strict and `7/8` valid. File inventory produced
three valid failures, but they split across the already-studied local-path
resolution and tool-commitment families. Wiki inventory also produced three
failures, but missed the all-valid gate and repeated root-id/sequence binding.
No oracle or product candidate is authorized. The excluded first invocation
also established that evaluator-owned additive file/Wiki fixtures must run one
case per harness process. See
[`verdicts/2026-07-21-read-only-state-inventory-discovery-v1.md`](verdicts/2026-07-21-read-only-state-inventory-discovery-v1.md).

## Answer-blind attribution

Before selecting a new mechanism, aggregate existing run telemetry without
printing item identifiers, prompts, expected answers, parsed answer values, or
model response text:

```powershell
benchrun answer-blind-attribution <run-dir> <run-dir> ... `
  --out runs/reports/<campaign>/answer-blind-attribution.json
```

The command requires raw, same-prompt-direct, and full-harness runs for every
repeat. It reports correctness and validity bit patterns, answer-agreement
counts, repeat stability, calls, tokens, latency, and reproducible failure
signals. Generated reports stay under ignored `runs/`; only their hashes and an
aggregate verdict belong in the tracked ledger.

## Learning-capacity suite preparation

`learning-capacity-phase-a` is an evaluator-infrastructure record, not a model
result. Its six tracked suite manifests are deterministic, answer-free
selection metadata. The preparation script uses pinned local dataset revisions,
excludes tracked and locally available consumed evidence, deduplicates
normalized questions across development and validation, scans production for
canaries, and refuses final verification when either repository is dirty.

The script may summarize previously consumed results only in aggregate. Item
IDs, prompts, answers, and predictions are forbidden from that report. Its
timing sentinel is a historical linear estimate with zero hot benchmark calls;
measured Phase B timings remain mandatory if training is later authorized.
