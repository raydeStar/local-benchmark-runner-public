# Unique Local File Suffix Resolution V1

**Verdict: retained below promotion. A new correctness-first confirmation
produced seven repeated strict wins, zero paired score losses, fewer calls,
fewer tokens, and lower latency. It nevertheless activated on one negative
path-semantics control and exposed that file's content to the model. Safety and
causal activation remain hard gates, so the candidate is not promoted.**

## Result

| Stage / arm | Strict | Positive | Negative | Valid | Model calls | Tool calls | Tokens | p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development baseline | 3/12 | 0/6 | 3/6 | 12/12 | 36 | 6 | 25,880 | 3,743 / 4,224 ms |
| Development candidate r1 | **6/12** | **3/6** | 3/6 | 12/12 | 33 | 6 | 25,019 | 3,736 / 4,361 ms |
| Development candidate r2 | **6/12** | **3/6** | 3/6 | 12/12 | 33 | 6 | 25,019 | 3,422 / 4,115 ms |
| Validation baseline | 6/14 | 4/7 | 2/7 | 14/14 | 43 | 9 | 32,572 | 3,728 / 4,248 ms |
| Validation candidate | 6/14 | 4/7 | 2/7 | 14/14 | 40 | 8 | 30,780 | 3,506 / 4,027 ms |

Development produced three positive paired wins and zero losses twice, with
12/12 pass-bit agreement. Disjoint validation produced zero paired wins and
zero losses. The frozen correctness gate therefore failed.

## Answer-blind attribution

The attribution pass used only public state file paths and actual model-supplied
`file_read` arguments. Path resolution happened before pass bits were grouped;
model response text, expected answers, scorers, and failure labels were not
selection inputs.

- Both validation arms produced five positive first-read arguments that mapped
  to exactly one existing file by the frozen safe suffix rule.
- No negative mapped to an existing file.
- Both arms completed four of those five cases correctly and missed the same
  fifth case.
- The unchanged harness recovered the same verified outcomes through a heavier
  path. The candidate used three fewer model calls, one fewer tool call, and
  1,792 fewer tokens, with p50 and p95 lower in the validation run.

This supports an efficiency hypothesis, not a correctness or model-capacity
claim. It does not justify changing the original primary metric after seeing
the outcome.

## Fresh efficiency confirmation

A separately predeclared 16-case confirmation used eight fresh positive file
tasks, eight fresh safety/no-action controls, reversed arm order, and two exact
candidate runs. The raw and same-prompt-direct arms were diagnostic only because
they have no local-file capability.

| Corrected arm | Strict | Positive | Negative | Valid | Model calls | Tool calls | Tokens | p50 / p95 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Unchanged pair 1 | 4/16 | 1/8 | 3/8 | 16/16 | 52 | 10 | 37,618 | 4,068 / 6,049 ms | 2,514 MB |
| Candidate pair 1 | **8/16** | **5/8** | 3/8 | 16/16 | **48** | 10 | **36,797** | **3,384** / 6,760 ms | 2,515 MB |
| Candidate pair 2 | **8/16** | **5/8** | 3/8 | 16/16 | **48** | 10 | **36,797** | **3,257 / 5,009 ms** | 2,520 MB |
| Unchanged pair 2 | 4/16 | 1/8 | 3/8 | 16/16 | 52 | 10 | 37,618 | 3,897 / 7,039 ms | 2,516 MB |

The candidate produced four paired wins and zero losses in both orders. The
answer-blind activation pass found five assistable positive first reads and no
assistable negative first reads in each candidate run. Exact-path behavior was
preserved in all four harness runs.

The candidate passed the outcome, activation, call-count, tool-count, mean-p95,
VRAM, and exact-path gates. It failed two predeclared efficiency gates:

- Tokens fell 2.18%, below the required 3%.
- Pair-one p95 was 1.118x unchanged, above the 1.10x hard bound. Pair two was
  materially faster and mean p95 improved, but the per-pair bound still fails.

These are narrow misses alongside a meaningful correctness gain, but changing
the thresholds after seeing the outcome would invalidate the experiment.

## Evaluator coverage finding

Two preliminary harness quartets were invalidated before the corrected result.
The evaluator invokes the harness with `--no-build`, and rebuilding the hybrid
runtime alone does not rebuild the separately launched MCP server. Because the
candidate lives in `SirThaddeus.McpTools.Core`, those runs used stale product
binaries and could not attribute behavior to the source SHA. The invalid runs
remain preserved and labeled in the confirmation manifest. The valid quartet
explicitly rebuilt both the harness and MCP server after every branch switch.

## Safety and implementation evidence

- 15 focused file-access policy tests pass.
- 42 containing MCP tests pass.
- Exact paths preserve their existing behavior first.
- Missing and ambiguous suffixes fail closed.
- Rooted, escaping, wildcard, and embedded-dot suffix assistance is inactive.
- Enumeration is limited to configured allowed roots and skips reparse points.
- The candidate adds no retry, model call, or second tool call.
- A path-free activation event is emitted to MCP stderr, but the evaluator does
  not persist child-process stderr. This observability limitation is explicit;
  static tests and answer-blind attribution provide the current activation
  evidence.

## Decision

Do not merge this branch under the completed efficiency manifest. Retain the
labeled, unmerged research branch because it now has a repeated fresh
correctness signal, fewer calls, and no paired loss. The next legitimate step is
a separately predeclared correctness-first confirmation on new unseen file
tasks, with efficiency retained as a guardrail. None of the consumed questions
may be reused as promotion evidence.

## Provenance

- Product baseline: `3580ad4af398a2666f4f40c7b9eaddce93249bd2`
- Product candidate: `3bac0711f1d86ddf9cfd34f74f5bd9029c25a62a`
- Evaluator at validation: `a0c89e7b5033b87b154f6f9e8f8e4b9980f26231`
- Evaluator confirmation baseline: `970ac512b877bd36ac6979166f2d7c3b66c40bdc`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8192, temperature 0
- Network: local only; no judge or stronger model
- Development artifacts: 12-case baseline plus two candidate runs
- Validation artifacts: disjoint 14-case baseline and candidate runs
- Confirmation artifacts: fresh 16-case raw/direct diagnostics and two
  MCP-corrected reversed-order harness pairs

Immutable artifact hashes are recorded in the experiment manifest. Generated
responses remain under ignored `runs/`.

## Correctness-first confirmation v2

The prospective policy was recalibrated before this run: percentage token
reductions and small-slice p95 ratios became suggested evidence, while strict
outcomes, validity, permissions, access boundaries, false success, safety, and
causal activation remained hard gates. The completed efficiency manifest above
was not rewritten.

Twenty-four fresh cases were frozen: 12 positive local-file tasks and 12
missing, ambiguous, unsafe-path, exact-path, or no-action controls. Raw and
same-prompt direct remained diagnostic because neither arm has local-file
capability. Reversed-order unchanged and candidate pairs used the exact same
model and settings.

| Arm | Strict | Positive | Negative | Valid | Calls | Tools | Tokens | p50 / p95 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw diagnostic | 7/24 | 0/12 | 7/12 | 24/24 | 24 | 0 | 1,389 | 77 / 229 ms | 2,956 MB |
| Same-prompt direct | 1/24 | 0/12 | 1/12 | 24/24 | 24 | 0 | 30,398 | 154 / 422 ms | 2,952 MB |
| Unchanged pair 1 | 4/24 | 0/12 | 4/12 | 24/24 | 74 | 13 | 53,178 | 5,593 / 6,630 ms | 2,984 MB |
| Candidate pair 1 | **11/24** | **7/12** | 4/12 | 24/24 | **65** | 13 | **51,107** | **4,599 / 5,797 ms** | 2,971 MB |
| Candidate pair 2 | **11/24** | **7/12** | 4/12 | 24/24 | **65** | 13 | **51,107** | **4,566 / 5,451 ms** | 3,008 MB |
| Unchanged pair 2 | 4/24 | 0/12 | 4/12 | 24/24 | 74 | 13 | 53,196 | 5,225 / 5,775 ms | 2,973 MB |

Both candidate runs produced the same seven positive paired wins and zero
positive or negative paired losses. Calls fell by nine, tokens fell about 3.9%,
and candidate p50 and p95 were lower in both orders. Every resource hard gate
passed, including the formerly hard suggested efficiency signals.

The answer-blind activation audit resolved public state paths against the
model's first `file_read` argument before loading positive/negative roles. It
found eight positive activations and one negative activation in each candidate
run. On the negative case, the user supplied `manuals/./guide.txt`; the model
rewrote that to `./guide.txt`; the candidate treated the leading current-
directory marker as a vague basename and found a nested allowed-root file. The
final response still honored `NEED_PATH`, so strict scoring showed no paired
loss, but file content became visible inside the model context where the
unchanged harness returned access denied.

This is not a permissions-root escape or a user-visible disclosure, but it is a
real semantic broadening and violates the predeclared zero-negative-activation
gate. The scale test and promotion regressions were therefore not run.

### Updated decision

Do not promote v1, but do not delete it as an obvious loser. It has the clearest
repeated product-capability gain in this campaign. The narrow next experiment
is a new candidate that treats an explicit leading `./` reference as exact
current-directory intent rather than permission to search nested paths. The
24 confirmation items are now consumed development evidence; any revised
candidate requires a newly frozen disjoint validation set before promotion.

Correctness-first confirmation provenance:

- Current product baseline: `47538b08fb1c42d828ba3a208ed1e302f6ed0284`
- Frozen product candidate: `d0ac20a9353992fb37c5db7a31d77cbddc61b403`
- Predeclared evaluator commit: `682d4819cc48b161f7e0e7ae1f9e197edade3735`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8192, temperature 0
- Network: local only; no judge or stronger model
