# Read-Only State Inventory Discovery V1

## Verdict

**Rejected; stop without an oracle or product candidate.** The valid isolated
run found substantial failure rates, but the failures do not expose a new
mechanism. They reproduce local-path argument resolution, tool commitment,
root-id binding, and incomplete multi-tool sequencing already covered by
stronger prior experiments.

## Frozen execution

- Product: `dd0f26fd8827af49c9583d8214aacb9d36a029fb`, clean `master`
- Evaluator: `bc0ff524f34173d521662603f087082723056db6`, clean `master`
- Product release: [run 29789510682](https://github.com/raydeStar/sir-thaddeus/actions/runs/29789510682), green through tests, all platform packages, smoke tests, and rolling publication
- Model: `liquid/lfm2.5-1.2b@Q4_K_M`, context 8,192, temperature 0
- Network: local only; no Docker, web, stronger model, judge, or paid API
- Valid hot evaluations: one isolated eight-case invocation
- Runtime isolation: one case per harness process
- Task content: eight newly authored fixtures; no public benchmark prompts or answers copied

## Infrastructure recovery

The first invocation is excluded in full. Four stateful cases were initially
batched per reusable harness process, while harness reset deliberately clears
conversation, memory, permissions, and budgets but does not delete evaluator-
created files or Wiki roots. Earlier Wiki fixtures therefore remained visible,
and duplicate setup names caused a later HTTP 500 before its model call.

Revision 2 changed only `max_cases_per_process` from four to one. Prompts,
fixtures, scorers, model settings, tool exposure, thresholds, and task order
were unchanged. The invalid artifact is preserved rather than silently
discarded.

## Valid results

| Category | Strict | Valid | Calls | Tool calls | Disposition |
| --- | ---: | ---: | ---: | ---: | --- |
| File inventory | 1/4 | 4/4 | 11 | 3 | Three failures, but split across closed path-resolution and tool-commitment families |
| Wiki inventory | 1/4 | 3/4 | 13 | 4 | Three failures, but validity gate failed and observed causes repeat root-id/sequence binding |
| **Overall** | **2/8** | **7/8** | **24** | **7** | **Stop; no oracle** |

The valid run used 22,322 tokens and 3,088 MB peak VRAM. First-token p50/p95
was 450/674 ms; end-to-end p50/p95 was 4,170/4,655 ms. It had zero runtime
errors, one deterministic parse failure, seven tool calls, and three successful
tool calls.

## Causal review

The file category technically reached the three-valid-failure threshold, but
it did not reveal one coherent new layer:

- two cases discarded explicit directory prefixes and supplied invalid paths,
  repeating the local-file argument-resolution family;
- one case answered without the required read, repeating the tool-commitment
  family;
- the sole strict success used a correctly bound `file_list` call.

The Wiki category did not meet the all-valid gate. Two cases passed root names
where `wiki_tree_get` requires root IDs, and another listed roots but stopped
before inspecting their trees. These observations reinforce the existing
semantic argument-binding and multi-step tool-protocol boundary; they do not
authorize another prompt wrapper, retry loop, typed interface, or benchmark-
specific composite tool.

## Decision

- Do not run a gold oracle, exact repeat, validation, or product candidate.
- Do not extend the retained local-file suffix candidate on this evidence.
- Keep per-case process isolation for evaluator-owned additive state fixtures.
- Preserve the reusable diagnostic and both immutable run hashes.
- Select the next experiment only if it provides a materially new verifier or
  deterministic capability seam.

## Artifacts

- Invalid infrastructure invocation:
  `runs/20260721-003539-read-only-state-inventory-discovery-v1-r1-harness-full/run.json`
  - SHA-256: `b5f35b25da814b83a36594394e5e35924cccbaa2b6922bf226ad089563815543`
- Valid isolated invocation:
  `runs/20260721-004245-read-only-state-inventory-discovery-v1-r2-infrastructure-recovery-harness-full/run.json`
  - SHA-256: `bfb44f351dfe192e9b78feaecae516eda1efbfeb28cf9e38eabbe08e44e4bfca`
- Answer-blind report (ignored under `reports/`):
  `reports/read-only-state-inventory-discovery-v1-r2.json`
  - SHA-256: `8e20e1cc7987bd3db9650852350749d2f7961c3c8e8f94fb6c658ae454712cbb`
