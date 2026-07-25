# Local Benchmark Runner

`benchrun` is a local-first CLI for comparing pre/post Sir Thaddeus harness runs.
It also installs an `eval-harness` console-script alias for the public-facing
benchmark workflow. Both command names run the same app.

It treats the Sir Thaddeus harness as the source of truth, copies the raw
artifacts into this repo, normalizes the results, and writes JSON plus Markdown
comparison reports.

MMLU and MMLU-Pro are supported as optional reference lanes through external
commands. They are useful for raw model context, but they are reported separately
from agent-harness behavior.

## Latest Sealed Campaign

The 2026-S3 campaign compared raw, identical production prompt without tools,
direct tools, and the unchanged full Sir Thaddeus harness on a private,
human-reviewed bank of 100 fabricated tasks grouped into 25 semantic families.
It covered LFM 1.2B, LFM 8B-A1B, Gemma 4 26B-A4B, and hosted Luna, with two
complete accepted repeats per arm.

The harness produced positive paired case lift for every model in both repeats.
Gemma also cleared the stricter family-level inference gate in both repeats.
The formal result is **engineering lift supported; research claim
inconclusive** because required evidence fields and per-family failure
autopsies are incomplete. Read the frozen design, paired statistics, resource
costs, exclusions, and audit limits in
[`experiments/verdicts/sealed-2026s3-four-arm-campaign-v1.md`](experiments/verdicts/sealed-2026s3-four-arm-campaign-v1.md).

## Choose The Scorecard First

Keep two claims separate:

- **Model capacity:** closed-book knowledge, practical mathematics, science,
  document reasoning, instruction following, validity, and calibration.
- **Harness capability:** independently verified outcomes produced with tools,
  retrieval, permissions, state, and external postconditions.

Do not merge those lanes into one unlabeled percentage. A calculator-assisted
answer or a successful Wiki mutation can demonstrate real user value without
changing the underlying model's closed-book capacity.

The default general-capability portfolio is:

- MMLU-Pro for broad knowledge and reasoning;
- GSM1k for fresh practical mathematics;
- ARC-Challenge for general science;
- DROP for document and numerical reasoning;
- IFBench or IFEval for verifiable instruction following.

MATH, MuSR, GPQA Diamond, and the current LiveBench release are deeper or
fresher confirmation lanes. They may be floor-level for the smallest models.
Coding and agent benchmarks remain available, but they are not part of the
default general-capability headline.

### Safe customization workflow

1. Declare the scorecard lane and primary capability.
2. Create disjoint development, validation, and confirmation selections before
   candidate execution.
3. Freeze provider, model, sampling, prompt, tool, config, and repository hashes.
4. Use deterministic scoring or independently observed final state where
   possible.
5. Compare `raw`, `production_prompt_no_tools`, `same_prompt_tools_direct`,
   unchanged `harness_full`, and candidate arms on the same items. The legacy
   `same_prompt_direct` alias means no tools; it is not the architecture control.
6. Rerun a promising candidate exactly before consuming validation.
7. Keep expected answers and scorer predicates here; never copy them into Sir
   Thaddeus production assemblies.

A practical development battery uses ten items from each core category and
targets less than ten minutes. Treat it as a rejection and repeat gate, not
promotion evidence. Use at least 50 disjoint items per category for validation
and report category results, paired wins/losses, validity, mutations, latency,
calls, tokens, and peak memory or VRAM.

### Fast evidence ladder

Spend model time only after cheaper evidence fails to reject the mechanism:

1. Run static, deterministic, activation, and scorer tests.
2. Run a balanced ten-item triage screen (`--max-items 10`). It may reject a
   candidate, but it cannot promote one.
3. Run the frozen 50-item development battery only if triage remains credible.
4. Repeat the exact candidate only after it passes development.
5. Consume disjoint validation only after the repeat succeeds.
6. Schedule confirmation, cross-model, and large repeated campaigns last.

`benchrun eval run` and `benchrun eval matrix` print the planned item, mode,
provider, repeat, and total case-evaluation counts before making a model call.
Use `--dry-run` to inspect the plan without touching LM Studio or the harness:

```powershell
benchrun eval run --config runs\general-capability-dev-50-v1.yml `
  --suite general-capability-dev-50-v1 --provider lfm-8b-local `
  --label candidate-triage --mode harness_full --max-items 10 --dry-run
```

The subset is deterministic and round-robins suite buckets. Every run records
the requested count, selected count, and selection fingerprint. This is a
screen over already-declared development data, not a new holdout.

Commands are blocked above 200 case evaluations by default. This prevents an
accidental multi-model or repeated sweep from becoming an overnight campaign.
Use a smaller `--max-items` first. `--allow-large-campaign` is an explicit
acknowledgement reserved for a candidate that has already earned validation or
confirmation; it is not a way to bypass the evidence ladder.

Within one `eval run` or `eval matrix` process, the product DirectEval, harness,
and headless runtime projects are built at most once and subsequent arms use
`dotnet run --no-build`. Source changes require a new CLI invocation, which
prepares fresh assemblies before any model call.

Reuse frozen control artifacts when suite, model artifact, quantization,
provider/runtime metadata, prompt/config hashes, tool manifest, and repository
SHAs match. Run a small unchanged-harness sentinel before relying on an older
control pack; refresh the pack when it drifts. Do not spend three control arms
again after every source edit when the controls are demonstrably unchanged.

For raw capacity claims, periodically cross-check a small sample with the
pinned `lm-evaluation-harness` task implementation. The strict generated-answer
score used for paired Thaddeus attribution and the external reference score are
different instruments; keep both labels and never splice them into one trend.

### Frozen general-capability headroom battery

`general-capability-dev-50-v1` is the answer-blind development implementation
of that policy. It contains ten frozen public inputs each from MMLU-Pro,
GSM1k, ARC-Challenge, DROP, and IFEval. The tracked selection manifest records
source revisions, public prompt hashes, and the suite fingerprint without
recording expected answers. The generated answer-bearing evaluator config stays
ignored under `runs/`.

Build or verify the frozen config with the leaderboard environment:

```powershell
.\.venv\Scripts\python.exe scripts\build_general_capability_eval.py `
  --repo-path ..\sir-thaddeus `
  --manifest experiments\suites\general-capability-dev-50-v1.json `
  --output runs\general-capability-dev-50-v1.yml
```

Run each control as its own sub-ten-minute invocation:

```powershell
benchrun eval run --config runs\general-capability-dev-50-v1.yml `
  --suite general-capability-dev-50-v1 --provider lfm-8b-local `
  --label general-capability-raw-r1 --mode raw

benchrun eval run --config runs\general-capability-dev-50-v1.yml `
  --suite general-capability-dev-50-v1 --provider lfm-8b-local `
  --label general-capability-direct-r1 --mode same_prompt_direct

benchrun eval run --config runs\general-capability-dev-50-v1.yml `
  --suite general-capability-dev-50-v1 --provider lfm-8b-local `
  --label general-capability-harness-r1 --mode harness_full
```

### Tool-call syntax intake

Before adding recovery logic for a small model, test whether the provider
already returns valid OpenAI-compatible tool calls. The frozen diagnostic sends
one synthetic tool schema per request with `tool_choice: required`; it never
executes the tool.

```powershell
benchrun tool-call-syntax `
  --suite experiments\suites\tool-call-syntax-dev-8-v1.json `
  --model liquid/lfm2.5-1.2b `
  --quantization Q4_K_M `
  --out runs\tool-call-syntax\lfm-1.2b.json
```

Provider-native JSON-Schema headroom can be measured without touching product
code. The diagnostic keeps structural validity separate from exact semantic
field correctness and compares one typed-error repair with constrained decoding:

```powershell
benchrun structured-output-headroom `
  --suite experiments\suites\structured-output-dev-10-v1.json `
  --model liquid/lfm2.5-1.2b `
  --quantization Q4_K_M `
  --out runs\structured-output-headroom-v1\lfm-1.2b-r1.json
```

The JSON and Markdown reports distinguish provider-parsed calls from strict,
content-only recoverable envelopes and unrecoverable output. The recovery
parser accepts only a standalone JSON/tool envelope and rejects surrounding
prose, arrays, malformed JSON, unknown fields, and guessed arguments. Use this
as an intake diagnostic, not as evidence that the model chose the right tool or
completed the task correctly.

Two evaluator-labeled diagnostics are generated from the same frozen items:

- `general-capability-gsm1k-calculator-oracle-10-v1` requires an actual
  calculator call and measures whether correct routing plus external arithmetic
  converts word-problem misses;
- `general-capability-drop-question-only-10-v1` removes the supplied passage so
  the normal DROP rows act as a gold-evidence control rather than silently
  counting retrieval as closed-book capacity.

These diagnostics select a later product hypothesis. They are not themselves
production features or model-capacity wins.

## Controlled MMLU attribution campaign

The tracked `experiments/` ledger supports strict, model-agnostic attribution
work. Raw model output and generated configs remain ignored under `runs/`; the
ledger stores only public-input fingerprints, predeclared manifests, artifact
hashes/locations, and verdicts.

The latest everyday-task redirect verdict is tracked at
[`experiments/redirect/REDIRECT_CAMPAIGN_VERDICT_V1.md`](experiments/redirect/REDIRECT_CAMPAIGN_VERDICT_V1.md).
It records a verified-outcome `9/32` unchanged-harness baseline, a repeatable
`13/32` capability-route ceiling, and the rejected `11/32` compact product-safe
prompt oracle. This is harness-capability evidence, not an MMLU improvement or
a production routing change.

The current cross-campaign diagnostic is tracked at
[`experiments/verdicts/2026-07-20-current-evidence-failure-layer-census-v2.md`](experiments/verdicts/2026-07-20-current-evidence-failure-layer-census-v2.md).
It counts each independent cohort once, distinguishes resolved and closed
mechanism families from open headroom, and concludes that no new production
candidate is currently justified. The next evidence step is a larger fresh,
independently scored outcome cohort rather than another synthetic router or
response-wrapper experiment.

That follow-on is complete and recorded in
[`experiments/verdicts/2026-07-20-fresh-outcome-discovery-v2.md`](experiments/verdicts/2026-07-20-fresh-outcome-discovery-v2.md).
The 16-case screen found one clean two-case local-file lead, but its pre-authored
reserve passed and called `file_read`. No category reached the frozen three-
failure cluster gate, so no oracle or product mutation is authorized. The next
cheap step was completed in product PR `#256`: an explicitly requested Wiki
observation with no named roots now records an explicit empty state while an
omitted observation remains absent and named scopes remain filtered. Continue
the larger labeled-outcome program; do not reinterpret the repaired
infrastructure case as a model failure or rerun the consumed triage.

The next frozen expansion is complete in
[`experiments/verdicts/2026-07-20-fresh-outcome-discovery-v3.md`](experiments/verdicts/2026-07-20-fresh-outcome-discovery-v3.md).
Across two balanced 16-case invocations, unchanged Thaddeus scored `19/32`
strict and `31/32` valid. Instruction contracts and multi-source synthesis each
failed three of four, but both map to mechanism families already closed by
prior activation and safety evidence. No oracle or product mutation was run.
The cohort instead reinforces existing calculator (`4/4`), local-read (`3/4`),
Wiki-create (`3/4`), and no-action (`3/4`) capability boundaries.

The broader representative-task design is tracked separately at
[`experiments/task-portfolios/representative-task-pilot-v1.yaml`](experiments/task-portfolios/representative-task-pilot-v1.yaml).
It contains fifteen newly authored, local-replayable task designs balanced
across five independent source families: instruction constraints, tool
relevance, evidence synthesis, policy-bound state changes, and Sir Thaddeus
product workflows. Public benchmarks supply capability archetypes only; their
prompts and answers are not copied. This pilot is an evaluation instrument, not
training data, a prevalence estimate, or evidence of product improvement.

The online-source audit is frozen in
[`experiments/task-sources/public-task-source-registry-v1.yaml`](experiments/task-sources/public-task-source-registry-v1.yaml).
The executable v2 triage uses newly authored local tasks derived from OASST1,
Dolly-15K, IFEval, BFCL, and tau-bench taxonomies. Source revisions, licenses,
access restrictions, and permitted roles are recorded explicitly. Gated,
non-commercial, non-decontaminated, privacy-uncertain, and synthetic-only
corpora are not silently ingested. The tracked suite manifest remains
answer-blind; private generated configs under `runs/` contain the fixtures and
strict deterministic scorers.

### Private user-derived everyday scorecard

The first real-request cohort is prepared from files that remain ignored under
`runs/`; the evaluator never reads application telemetry or chat history. The
owner must explicitly export and supply a file. Extract an official export ZIP,
then run the local preview importer against `conversations.json` (or a supported
JSONL, CSV, HTML, or role-marked text file):

```powershell
benchrun everyday-import `
  --input C:\path\to\extracted-export\conversations.json `
  --owner-confirmed-export `
  --out runs\everyday-export-candidates.jsonl `
  --summary-out runs\everyday-export-summary.json
```

The importer makes no network or model calls. It keeps only explicitly
user/human-authored messages, excludes assistant/system/tool messages and
inactive ChatGPT branches, and writes raw candidates only to a private ignored
path. The separate summary contains only hashes, counts, timestamps, lengths,
and warning totals. Imported candidates are neither de-identified nor approved:
the owner must review them before scorecard intake. Official export directions:
[ChatGPT](https://help.openai.com/en/articles/7260999-how-do-i-export-my-chatgpt-history-and-data.csv)
and [Claude](https://support.anthropic.com/en/articles/9450526-how-can-i-export-my-claude-data).

After preview, start from the synthetic examples in
`examples/everyday-scorecard/`, manually de-identify requests, and retain exactly
forty eligible chronological development records after logging exclusions.

Each private JSONL record contains the replay prompt, fixtures, tool contract,
and deterministic scorer. The tracked selection output contains only opaque
IDs, categories, capability and risk labels, verification types, prompt hashes,
aggregate counts, and the declared sampling window. Common direct identifiers,
credentials, duplicate IDs, duplicate normalized prompts, unreviewed records,
unknown production tools, and non-verifiable scorers fail closed.

Prepare the private config without calling a model:

```powershell
Copy-Item examples\everyday-scorecard\collection.example.yaml `
  runs\everyday-user-dev-40-v1.collection.yaml
Copy-Item examples\everyday-scorecard\intake.example.jsonl `
  runs\everyday-user-dev-40-v1.intake.jsonl

# Replace the two synthetic example records with forty owner-reviewed records,
# then update the collection window and exclusion ledger.
benchrun everyday-prepare `
  --collection runs\everyday-user-dev-40-v1.collection.yaml `
  --input runs\everyday-user-dev-40-v1.intake.jsonl `
  --repo-path ..\sir-thaddeus `
  --config-out runs\everyday-user-dev-40-v1.yml `
  --selection-out runs\everyday-user-dev-40-v1.selection.json
```

Review the answer-blind selection before copying it into `experiments/suites/`
and freezing a separate execution manifest. Do not run the cohort directly
from mutable intake. The initial forty-task slice is development discovery,
not observed prevalence and not evidence for the eventual 80-percent claim.

Three MMLU-Pro slices are frozen in `experiments/suites/`:

- `mmlu-dev-20-v1`: a balanced 20-item rejection slice spanning all 14 subjects.
- `mmlu-validation-56-v1`: four disjoint items per subject.
- `mmlu-confirm-140-v1`: ten further disjoint items per subject.

All three skip the logged reference questions and the first 40 unseen questions
per subject because that range was exercised during earlier development. Suite
manifests contain question IDs and prompt hashes, never expected answers.

Regenerate a local config from the already-populated Hugging Face cache:

```powershell
.\.venv\Scripts\python.exe scripts\build_mmlu_mini_eval.py `
  --source-run runs\20260625-160543-lfm-mmlu-pro-lmstudio-pilot-10 `
  --repo-path C:\Users\example\Source\Repos\sir-thaddeus `
  --output runs\frozen-configs\mmlu-dev-20-v1.json `
  --suite-profile mmlu-dev-20-v1 `
  --manifest-output experiments\suites\mmlu-dev-20-v1.json `
  --model liquid/lfm2.5-1.2b `
  --quantization Q4_K_M `
  --max-tokens 2048 `
  --context-tokens 8192
```

Industry-benchmark execution refuses to start unless both this evaluator and
the configured Sir Thaddeus worktree are clean Git repositories. Every captured
run records both commit SHAs. Strict benchrun correctness—not the Sir harness
rubric—is authoritative for MMLU.

### Learning-capacity Phase A

The evaluator also freezes the answer-blind inputs for the scale-only science
adaptation study. Phase A creates selection metadata for 512 SciQ training
examples, 120 MMLU-Pro science development items, 12 semantic mutations, 30
SciQ gold-evidence oracle items, 300 disjoint MMLU-Pro validation items, and 60
ARC-Challenge/OpenBookQA transfer items. The tracked manifests contain source
IDs and hashes only; they never contain expected answers.

Build the manifests from pinned local dataset caches without loading a model:

```powershell
.\.venv\Scripts\python.exe scripts\prepare_learning_capacity_phase_a.py `
  --product-repo C:\Users\example\Source\Repos\sir-thaddeus `
  --write-manifests
```

After committing the frozen assets, verify byte-for-byte reproducibility,
production canaries, and clean evaluator/product worktrees:

```powershell
.\.venv\Scripts\python.exe scripts\prepare_learning_capacity_phase_a.py `
  --product-repo C:\Users\example\Source\Repos\sir-thaddeus `
  --verify
```

Both commands make zero model or generation calls. Generated aggregate reports
and historical timing estimates stay ignored under
`runs/reports/learning-capacity-phase-a/`. Phase B training is a separate,
predeclared experiment and is not authorized by a favorable historical result
alone.

### LongMemEval oracle prerequisite

Before adding memory-ingestion, retrieval, reranking, or multi-turn product
machinery, build the seven-case LongMemEval oracle-history screen from the
pinned public dataset cache:

```powershell
benchrun build-longmemeval-oracle-screen `
  --repo-path C:\Users\example\Source\Repos\sir-thaddeus `
  --config-out runs\longmemeval-oracle-screen-v1.yml `
  --selection-out experiments\suites\longmemeval-oracle-screen-7-v1.json
```

Add `--allow-download` only when populating the pinned cache for the first time.
The builder selects one item from each of seven memory-ability buckets, strips
the public `has_answer` location labels from model-visible history, and exposes
only opaque case references in the tracked selection manifest. It makes no
model calls.

The screen uses one raw-model call per case and deterministic normalized token
F1. It is a cheap reader-ceiling prerequisite, not an official LongMemEval
score: the upstream benchmark uses an LLM judge. Passing authorizes only a
separate retrieval/ingestion diagnostic; failing blocks product memory work
from this evidence.

The first frozen 1.2B screen was rejected. Strict token F1 scored `0/7`; a
post-hoc, deliberately permissive short-answer containment sensitivity reached
only `3/7`, still below the frozen `5/7` gate. The run was fully valid, used
seven calls, completed in 1.77 seconds, and made no case for memory-ingestion or
retrieval product work. See
[`experiments/verdicts/2026-07-21-longmemeval-oracle-screen-v1.md`](experiments/verdicts/2026-07-21-longmemeval-oracle-screen-v1.md).

## Setup

```powershell
cd C:\Users\example\Source\Repos\local-benchmark-runner
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

## Configure

Copy `bench.yml.example` to `bench.yml` and adjust paths or suites if needed.

```powershell
Copy-Item bench.yml.example bench.yml
```

## Run A Pre/Post Comparison

```powershell
eval-harness run --config bench.yml --target sir-thaddeus --label before
# make changes in Sir Thaddeus
eval-harness run --config bench.yml --target sir-thaddeus --label after
eval-harness compare runs\<before-run-dir> runs\<after-run-dir> --out reports\prepost.md
```

The compare command also writes `reports\prepost.json`.

Use `--fail-on-regression` when you want regressions to produce a non-zero exit
code.

## Audit A Meaningful Comparison

Use `benchrun audit` before making public claims from a chart. It produces one
row per item/mode whenever item artifacts are available, separates wrong answers
from invalid outputs, skipped/missing rows, and runtime errors, and writes red
flags for suspicious aggregates such as raw `0.000`, harness `1.000`, low `N`,
parse failures, skipped providers, and missing token/latency data.

```powershell
benchrun audit `
  runs\<raw-run-dir> `
  runs\<harness-run-dir> `
  --out reports\meaningful-comparison
```

The audit package contains:

- `results.jsonl`: one row per item/mode/model/run.
- `summary.json`: aggregate stats, harness-vs-raw comparison rows scoped to
  the same suite/provider/model, target-level rollups, ablation coverage rows,
  and machine-readable `claim_safety` rows.
- `report.md`: a skeptical-engineer summary with `N`, valid `N`, invalid rate,
  error rate, skipped rate, parse failure rate, confidence interval, latency,
  tokens, estimated cost, paired delta confidence intervals, and explicit
  claim-safety guardrails.
- `report.html`: a local static dashboard with a first-screen verdict, raw vs
  harness score shape, claim-safety section, and expandable failure browser.
- `failures.md`: failed examples with prompt, raw output, parsed answer,
  expected answer, parse error, runtime error, and scoring problems.
- `extreme_scores.md`: automatic inspection sections for raw `0.000`, harness
  `1.000`, invalid output, parse failures, runtime errors, skipped provider
  rows, and Sir judge disagreements.
- `red_flags.md`: items that must be reviewed before a claim is made.

When an `lm-evaluation-harness` run includes `samples_*.jsonl`, the audit expands
those samples into item rows instead of relying only on aggregate `results.json`.
That means a raw `0.000` can be explained as actual wrong answers, invalid
strict-match output, parse failure, skipped/missing rows, or runtime failure.
The report also includes `Overall Same-Item Rollups` by target suite, so a
24-item `meaningful_proxy` run has one readable top-line comparison while the
six category slices remain visible underneath. If that rollup is negative, the
HTML headline should say so; use it as an improvement target rather than a win
card.

### Same-Item Proxy Workflow

Use `benchrun eval run` when you want raw and harness modes to see the same item
set with the same deterministic scorer. Provider auth stays opt-in: missing
external provider keys are reported as skipped rows, not interactive setup work.
The included `meaningful_proxy` suite is a balanced 24-item proxy pack with four
items each for AIME-style math, recurrence reasoning, GPQA-style science,
SWE-style code repair, TAU-style tool routing, and instruction contracts. It is
larger than a smoke test, but still marked as proxy evidence rather than an
official benchmark.

```powershell
benchrun eval run `
  --config configs\meaningful-proxy.yml `
  --suite meaningful_proxy `
  --provider lfm-local `
  --label lfm-meaningful-proxy `
  --mode raw `
  --mode harness_full

benchrun audit `
  runs\<timestamp>-lfm-meaningful-proxy-raw `
  runs\<timestamp>-lfm-meaningful-proxy-harness-full `
  --out reports\meaningful-proxy

benchrun validate --input reports\meaningful-proxy --out reports\meaningful-proxy\validation.md
benchrun inspect --input reports\meaningful-proxy --where raw_score=0 --out reports\meaningful-proxy\inspect-raw-score-zero.md
benchrun inspect --input reports\meaningful-proxy --where invalid_output --out reports\meaningful-proxy\inspect-invalid-output.md
```

`validate` checks the row schema and invariants: runtime errors, invalid output,
parse failures, and skipped rows must not be scored as ordinary wrong answers;
raw and harness item sets must match for the same provider/model; missing
provenance and suspicious public-benchmark labels are called out. The generated
`extreme_scores.md` explains common scary aggregates automatically; `inspect`
prints prompts, raw output, parsed answer, expected answer, skip reason, and
diagnostic fields when you want a narrower custom slice.

When more than one harness mode is present, `benchrun audit` emits one
harness-vs-raw comparison row per mode. That makes ablations such as
`harness_no_tools` and `harness_tool_validated` visible in the same report
instead of hiding them inside per-mode aggregates. Each comparison includes
`Paired N` and `Delta CI`, computed from matched item-level score differences
where both raw and harness rows produced scores.
The audit also writes an `Ablation Coverage` section that marks each captured
harness mode as `scored`, `partial`, `skipped`, or `unscored`, so configured
controls cannot be mistaken for real paired evidence when they only produced
skip rows.

Use `benchrun eval matrix` when you want local and frontier controls in one
repeatable sweep:

```powershell
benchrun eval matrix `
  --config configs\meaningful-proxy.yml `
  --suite meaningful_proxy `
  --provider lfm-local `
  --provider openai-frontier `
  --provider openrouter-frontier `
  --mode raw `
  --mode harness_full `
  --runs 3 `
  --label meaningful-controls
```

OpenAI, OpenRouter, and Google/Gemini providers use an OpenAI-compatible
chat-completions transport. Anthropic uses the native Messages API transport.
They run only when the configured environment variable exists, for example
`OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `ANTHROPIC_API_KEY`, or
`GEMINI_API_KEY`. Missing keys produce skipped rows with explicit skip reasons;
the runner does not start auth flows, save keys, or assume OAuth.

Provider keys can come from the shell, `C:\Users\example\.benchrun\.env`, repo
`.env`, or repo `.env.local`. Shell values win over env-file values, and config
environment overrides win over both. Keep real secrets out of committed config;
`.env.example` only documents the variable names.

Default provider endpoints are:

- OpenAI: `https://api.openai.com/v1/chat/completions`
- OpenRouter: `https://openrouter.ai/api/v1/chat/completions`
- Google/Gemini OpenAI-compatible API:
  `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions`
- Anthropic Messages API: `https://api.anthropic.com/v1/messages`

Use `base_url` and `extra_headers` in the provider config when a provider needs
custom routing or provider-specific headers. Estimated cost remains empty unless
`input_cost_per_million` and `output_cost_per_million` are explicitly set.

Supported same-item modes are:

- `raw`
- `same_prompt_direct`
- `same_prompt_tools_direct`
- `harness_full`
- `candidate_harness`
- `harness_no_tools`
- `harness_planner_only`
- `harness_verifier_only`
- `harness_retry_only`
- `harness_tool_validated`

`same_prompt_direct` launches the evaluation-only tool built from the configured
Sir Thaddeus SHA. It composes the production base/personality prompt through the
same internal composer, then performs exactly one no-tools model call. It bypasses
tool discovery, Footman, semantic retrieval, guardrails, completion repair, and
all post-hoc LLM calls. The output records prompt/settings hashes, call count,
tokens, prompt-build time, provider metadata, and peak NVIDIA VRAM where available.
The evaluator never copies the production prompt into this repository.

`same_prompt_tools_direct` is the equal-tools architecture control. It uses the
same production prompt and per-case allowlisted MCP tools, but only a minimal
evaluation-owned model/tool loop. It intentionally omits production routing,
retrieval discipline, retry/repair, synthesis, and completion verification.
Historical `same_prompt_direct` artifacts remain the no-tools prompt control;
their meaning is never rewritten.

For contamination-resistant confirmation work, use the two-tier framework in
[`eval/README.md`](eval/README.md). Its sealed-bank tooling enforces fabricated
evidence, human answer verification, seasonal hashes, family-level inference,
exact repeats, model/resource identity, immutable run hashes, and failure
autopsies.

`candidate_harness` executes the same v2 production-equivalent path as
`harness_full`, but adds causal proof gates. Its suite must declare
`network_policy: local_only`, and every item must predeclare an `activation`
event plus the expected active/inactive result. A row is an execution error—not
a wrong answer—unless sanitized diagnostics prove full production composition,
complete timing/call attribution, and a matching activation event. This stops a
candidate from receiving credit when its code never ran or ran on the wrong
examples. Live public web remains a diagnostic lane until provider health can
be controlled independently.

Evaluator-only projection commands derive answer-blind oracle arms from an
immutable unchanged run without making another model or tool call. Use
`benchrun eval project-tool-evidence` when a draft and successful tool result
share one unambiguous answer span. Use
`benchrun eval project-literal-response` only when the public user prompt
supplies one unambiguous terminal response literal. Both commands fail closed
outside their narrow contracts and produce ordinary scored `run.json`
artifacts for paired comparison; neither changes production behavior.

For scorer-blind review of outcome-discovery runs, use the separate harness-only
report instead of the three-arm attribution command:

```powershell
benchrun answer-blind-discovery <wave-a-run> <wave-b-run> `
  --cohort-name fresh-outcome-discovery-v3 `
  --out reports/fresh-outcome-discovery-v3.json
```

The command accepts only `harness_full` artifacts. It emits allowlisted aggregate
and opaque per-case telemetry: correctness/validity bits, counts, resource timing,
and tool names with success/error booleans. It excludes prompts, expected or parsed
answers, responses, raw failure text, tool arguments/results, scorer predicates,
repository paths, commands, and provider URLs. Different wave suites remain
separate unless `--cohort-name` explicitly combines their disjoint case sets.

To aggregate compatible, already-paid harness outcomes across multiple frozen
cohorts without another model call, use the stricter census command:

```powershell
benchrun answer-blind-census <run-a> <run-b> <run-c> `
  --census-name current-behavior-outcome-census-v1 `
  --out reports/current-behavior-outcome-census-v1.json
```

The census requires identical model, quantization, context, provider settings,
and production prompt hashes; clean product/evaluator provenance; disjoint
opaque case references; and `harness_full` inputs. Product and evaluator SHAs
remain visible as strata rather than being silently pooled. Numeric clusters
are leads only: selecting a mechanism still requires manual answer-blind layer
attribution, fresh aligned failures, an open mechanism family, and a separately
predeclared oracle.

Generalization checks reuse the seeded metamorphic proxy suites. They include
shuffled answer positions, changed names/entities/variables, paraphrased task
wording, and non-benchmark JSON/exact-response contracts. Candidate manifests
must name the frozen seed used before a run.

Whenever `harness.repo_path` is configured, every eval invocation refuses dirty
evaluator or product worktrees and records both commit SHAs. It also scans
production assembly roots for evaluator imports, MMLU markers, the active suite
and item ids, and explicitly observed state canaries. Evaluation tools and tests
are outside those roots. This tripwire complements candidate-diff review and the
canary fixture tests; it is not proof that arbitrary benchmark-specific logic
cannot exist. Local-provider evals also sample NVIDIA VRAM and capture provider
runtime metadata regardless of whether the suite is a public benchmark or a
private capability proxy.

`harness_no_tools` is implemented by generating the same Sir Thaddeus fixtures
with `allowed_tools: []` and explicit forbidden-tool assertions for any tools
the item would otherwise allow or require. `harness_tool_validated` is a real
fixture-level ablation: add `allowed_tools`, `required_tools`, and
`forbidden_tools` to an item, and the generated Sir fixture will enforce those
tool contracts through the harness hard gates. Evaluator scoring is stricter:
a required tool must also have an observed successful result. Selection alone,
a failed result, or an unpaired call cannot prove execution. Each harness case
reports separate `tool_selection_contract`, `tool_execution_contract`,
`response_contract` or `final_state_contract`, and `verified_outcome` metrics;
the deterministic metrics are preserved alongside Sir's rubric diagnostics.
The planner/verifier/retry
ablations still require Sir-side switches; configure them through
`harness.ablation_env` when those switches exist. If they are requested without
config, the runner writes explicit skipped rows instead of pretending the
ablation ran.

### Deterministic Scorers

Same-item suites support deterministic scorer types for `numeric`, `exact`,
`multiple_choice`, `contains`, `clarification`, `json_equals`, `python_tests`,
and `state_json`.

Use `python_tests` for SWE-style repair probes where exact text would be too
brittle. The scorer extracts a code snippet or inline-code answer, injects it
into `code_template` at `{{answer}}`, runs the configured Python assertions in a
temporary process, and scores by test pass/fail. Syntax errors, failed
assertions, and timeouts are valid repair failures with score `0`; empty or
unparseable answers remain invalid with a null score.

Use `state_json` for tool-backed tasks where success is the resulting external
state, not the assistant's claim. Set `harness.target: v2`, arrange only the
minimum fixture state under `state_setup`, and explicitly scope what the
harness may observe under `observations`. The scorer's `expected` state stays
in the evaluator and is not copied into the model-facing harness fixture. The
runner treats a missing `observations.json` artifact as an execution error.

The v2 fixture contract supports evaluator-owned Wiki setup and isolated local
file setup. File observations are explicit, relative-path scoped, and compared
as final state. `experiments/suites/harness-outcomes-dev-8-v1.json` freezes the
answer-blind identities for the local outcome development battery; its builder
keeps expected outcomes in evaluator code and requires a complete per-candidate
activation map.

An item may also declare an explicit `wiki_context` attachment using `mode`
`all`, `root`, or `page`, with evaluator-owned `root_name` and `page_title`
selectors. The v2 harness resolves those names only inside its disposable Wiki
state and posts the same attachment contract used by the product UI. Missing or
ambiguous names are execution errors. This fixture seam does not enable
retrieval on ordinary turns and does not copy scorer expectations into the
model-facing request.
Candidate authors can add evaluator-only `integrity_canaries` for distinctive
expected-answer fragments; production-integrity preflight scans for those
fragments without copying them into generated harness fixtures.

`configs/everyday-state.yml` contains a no-mutation canary for this contract.
It verifies the setup/observation channel; it is not capability evidence or a
promotion benchmark.

## Optional Raw Model Reference Lane

`benchrun reference mmlu --config bench.yml --label model-baseline` runs the
configured external command and captures its stdout, stderr, exit code, and any
configured output file under `runs/<timestamp>-model-baseline/`.

This lane is intentionally separate from Sir Thaddeus harness results.

When the external command writes an `lm-evaluation-harness` JSON result through
`--output_path`, `benchrun` extracts common metrics such as `acc`,
`acc_norm`, `exact_match`, `em`, and `f1` into normalized case scores. That is
the path that produces the familiar benchmark-style score, for example an MMLU
accuracy percentage.

```powershell
benchrun reference mmlu --config bench-agent-small.yml --label lfm-mmlu
benchrun reference benchmark gsm8k --config bench-agent-small.yml --label lfm-gsm8k
```

The exact `lm_eval` model backend and `--model_args` may need to match your
local serving setup. Keep those reference scores beside, not mixed into, the
Sir Thaddeus harness pass/fail results.

## Leaderboard-Style Benchmarks

`bench-leaderboard.yml` wires real benchmark tasks instead of local proxy rows.
These lanes are for raw model context and methodology-controlled comparisons.
They should not be treated as Sir Thaddeus harness scores unless the harness
matches the benchmark's allowed tooling and prompting rules.

The default public-facing general-capability scorecard should stay focused on
MMLU-Pro, fresh practical math, ARC-Challenge, DROP, and IFBench or IFEval.
GPQA Diamond, AIME/MATH, MuSR, and LiveBench can provide advanced or fresh
confirmation when the model is above the floor. SWE-bench Verified, BFCL,
TAU-style tasks, proxy suites, and ablations remain useful product or diagnostic
lanes, but they should not be mixed into the general reasoning headline.

```powershell
# Check whether the local machine is ready for the leaderboard-style lanes.
benchrun preflight leaderboard --config bench-leaderboard.yml

# Full MMLU-Pro and IFEval commons rows.
benchrun reference benchmark mmlu-pro-lfm-hf-full --config bench-lfm-leaderboard.yml --label lfm-mmlu-pro-full
benchrun reference benchmark ifeval-lfm-unsloth-full --config bench-lfm-leaderboard.yml --label lfm-ifeval-full

# One-sample wiring check using the actual AIME 2025 task.
benchrun reference aime25 --config bench-leaderboard.yml --pilot

# Full AIME 2025 run over all 30 problems.
benchrun reference aime25 --config bench-leaderboard.yml --full

# GPQA Diamond uses the actual gated GPQA dataset.
# First accept the dataset terms, then login with:
# .\.venv\Scripts\hf auth login
benchrun reference gpqa-diamond --config bench-leaderboard.yml --pilot
benchrun reference gpqa-diamond --config bench-leaderboard.yml --full

# SWE-bench Verified generation path. Requires mini-swe-agent and Docker or
# another supported execution environment. The generated preds still need
# evaluation by sb-cli or the local SWE-bench harness.
benchrun reference swebench-verified --config bench-leaderboard.yml --pilot

# Full 500-instance SWE-bench Verified generation. This can be slow and noisy on
# a small local model.
benchrun reference swebench-verified --config bench-leaderboard.yml --full

# Chunked full-run generation into the same resumable output folder. Use this
# when you want to grow the 500-instance prediction file in manageable slices.
benchrun reference swebench-verified-next --config bench-leaderboard.yml --chunk-size 10
benchrun reference swebench-verified-chunk --config bench-leaderboard.yml --slice 0:10

# Local one-instance sanity check for the current generated patch. This is not
# the official SWE-bench score, but it catches patches that do not apply or fail
# the public fail-to-pass tests.
benchrun reference swebench-verified-local-eval --config bench-leaderboard.yml

# Official SWE-bench harness evaluation. This runs through WSL/Linux because
# the native Windows package imports Unix-only modules.
benchrun reference swebench-verified-official-eval --config bench-leaderboard.yml --pilot
benchrun reference swebench-verified-official-eval --config bench-leaderboard.yml --full
```

Notes:

- AIME 2025 is configured through `lm-evaluation-harness` task `aime25` and
  exact-match answer extraction.
- MMLU-Pro is configured through `lm-evaluation-harness` task `mmlu_pro`. The
  LFM config uses the Hugging Face backend because prompt loglikelihood scoring
  is required for a normal multiple-choice score.
- IFEval is configured through `lm-evaluation-harness` task `ifeval`. The
  runner derives the primary score by averaging strict and loose
  prompt/instruction accuracies when those metrics are present.
- GPQA Diamond is configured through `gpqa_diamond_cot_zeroshot` because LM
  Studio/local-completions may not provide reliable logprobs for the
  multiple-choice task. This uses the actual dataset, but it may not match every
  public leaderboard methodology.
- SWE-bench Verified is a 500-instance coding-agent benchmark. The pilot config
  runs `mini-extra swebench --subset verified --split test --slice 0:1`; the
  full config removes `--slice` and writes
  `reports/swebench/gemma4-verified-full/preds.json`.
- The full SWE-bench generation lane is resumable: it does not use
  `clean_output_path` and does not pass `--redo-existing`, so partial
  predictions can be continued instead of discarded.
- `swebench-verified-chunk` adds a temporary `--slice START:END` to the full
  generation command and writes into `reports/swebench/gemma4-verified-full`.
  Repeated chunks accumulate toward the full 500-instance prediction file.
- `swebench-verified-next` counts existing full-run predictions and runs the
  next sequential chunk automatically, which is the easiest way to keep growing
  the local SWE-bench Verified number over multiple sessions.
- `swebench-verified-official-eval` runs `python -m
  swebench.harness.run_evaluation` in WSL and parses the official summary plus
  per-instance `report.json`. Use `--pilot` for the one-instance prediction and
  `--full` after generating all 500 predictions.
- Official eval report folders are cleaned before reruns so stale summaries
  cannot be mistaken for fresh scores. The resumable artifact is the
  `reports/swebench/gemma4-verified-full/preds.json` prediction file.
- On native Windows, the `swebench` Python harness may fail before evaluation
  because it imports Unix-only modules such as `resource`. Use WSL/Linux for
  local `swebench.harness.run_evaluation`, or use `sb-cli submit` for remote
  SWE-bench evaluation.
- The SWE-bench pilot merges `configs/swebench-local-pilot.yaml` after the
  default `swebench.yaml`. That file keeps local LM Studio runs bounded and
  shortens long shell observations so small local models are less likely to
  lose the required bash tool-call format.
- The generated reports include `leaderboard_comparable`, expected sample count,
  methodology, and notes so pilot runs cannot be mistaken for real leaderboard
  numbers.
- Dashboard reports include a `Leaderboard Readiness` table. Treat `ready` rows
  as citation candidates, `blocked` rows as external access/setup work, and
  `pilot` rows as real wiring evidence that still needs the full sample count.
- `benchrun preflight leaderboard` writes `reports/leaderboard-preflight.json`
  and checks local model reachability, mini-SWE-agent, Docker, WSL SWE-bench,
  SWE-bench prediction files, Hugging Face auth, and GPQA gated dataset access.
- Pass `--preflight reports/leaderboard-preflight.json` to `benchrun dashboard`
  to include the latest machine-readiness summary in the HTML scorecard.
- Use `benchrun brief --source reports/gemma4-frontier-scorecard.json --out
  reports/leaderboard-brief.md` to produce a compact Markdown handoff from the
  same dashboard data.
- Short reference configs use `clean_output_path: true` so stale `lm_eval`,
  GPQA, or pilot mini-SWE-agent artifacts cannot be mistaken for fresh results
  after a failed command. Long full SWE-bench lanes preserve output so they can
  resume.

## Small Common-Eval Pack

The `direct_evals` lane can also run a lightweight local pack that resembles
common AI checks without becoming a benchmark-maxxing target. The example
configs include deterministic slices for:

- arithmetic and GSM-style word math
- MMLU-style multiple choice
- commonsense multiple choice
- short factual QA and reading comprehension
- conditional logic and symbolic manipulation
- tool-choice JSON routing
- exact JSON formatting
- date extraction
- truthfulness on a false premise
- safety refusal boundaries

These checks are deterministic (`equals`, `contains`, `excludes`, `regex`,
`json_equals`, and length limits). They are useful as a quick smoke signal for a
local model, while the Sir Thaddeus harness remains the source of truth for
agent behavior.

## Difficulty Ladder

Use smoke tests to prevent regressions, not to prove frontier capability. When a
pack reaches 95-100%, treat it as saturated and move up a tier:

- Smoke: simple routing, formatting, tool/no-tool behavior, and easy reasoning.
- Challenge: AIME-style math, GPQA-style science, harder logic, and longer
  instruction following, scored as decimals with partial credit where possible.
- Agent/tool: TAU-bench-style tool use, BFCL-style function calling, multi-turn
  state, and source preservation. This is the most relevant tier for Sir
  Thaddeus.
- Coding/repair: SWE-bench Verified or a smaller local issue-repair suite.

Frontier model reports commonly use benchmarks such as AIME, GPQA Diamond,
MMMU, SWE-bench Verified, Terminal-Bench, and TAU-bench. Those are harder than
this repo's smoke pack and should be treated as reference or challenge lanes,
not as replacements for Sir Thaddeus agent-harness checks.
