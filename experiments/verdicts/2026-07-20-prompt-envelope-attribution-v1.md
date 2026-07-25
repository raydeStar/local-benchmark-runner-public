# Prompt Envelope Attribution v1

**Verdict: diagnostic accepted; an oracle capability-surface probe is authorized.**

## Question

The frozen 1.2B model repeatedly failed the explicit-memory turn because LM
Studio reported that the prompt exceeded its 8,192-token context. This
diagnostic measured content-free size estimates at the final provider boundary
without changing prompts, messages, tools, routing, memory, validation,
permissions, replies, or request serialization.

## Frozen configuration

- Product baseline: `d2771ce2db8e97735716f9db8c2692e6b69df475`
- Instrumented product: `da39fa7940b9f12e461ee99f7c3cc6d8dd6be0d1`
- Evaluator runner: `625fe0879fb5a6c1131197f42a99c865754d1898`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`
- LM Studio and runtime context: 8,192 tokens
- Requested output: 2,048 tokens; temperature: 0.7; concurrency: 1
- Cohort: four frozen turns, run twice in fresh sandboxes
- Planned and completed case evaluations: 8/8

## Repeated result

The explicit-memory request produced the same envelope and provider failure in
both invocations:

| Component | Sentinel | Exact repeat |
| --- | ---: | ---: |
| System-message estimate | 1,568 | 1,568 |
| Non-system estimate | 25 | 25 |
| Message estimate | 1,594 | 1,594 |
| Visible tools | 60 | 60 |
| Serialized tool-definition estimate | 8,455 | 8,455 |
| Complete input-envelope estimate | 10,049 | 10,049 |
| Requested output | 2,048 | 2,048 |
| Estimated request budget | 12,097 | 12,097 |
| Estimated headroom against 8,192 | -3,905 | -3,905 |
| Provider `n_keep` / `n_ctx` | 10,699 / 8,192 | 10,699 / 8,192 |

Messages plus the requested output would fit: `1,594 + 2,048 = 3,642`.
The tool schema surface alone contributes an estimated 8,455 tokens. The
provider's own tokenizer/template count also exceeds context by 2,507 tokens,
so the conclusion does not depend on treating the local four-characters-per-
token estimate as exact.

The other turns completed. Their main visible tool surfaces were materially
smaller: nine tools for greeting and implicit-memory conversation, and twenty
tools during the explicit tool action. No prompt, response, memory content,
tool name, schema, or argument appears in the tracked reports.

## Decision

This is repeatable **tool-surface overload**, not evidence that the core
personality/system prompt is too large. It does not yet prove that production
tool pruning is safe or that a particular route selects the correct tools.

The next valid step is an evaluation-only oracle: supply the exact capability
surface required for the frozen explicit-memory task and determine whether the
same model completes without overflow. If the oracle still fails, routing
machinery cannot solve the task. If it succeeds twice, a separate generalized
route-selection candidate may be predeclared and tested across distractors and
non-memory controls.

## Verification and artifacts

- Product focused tests: 18 passed.
- Evaluator full pytest suite: passed (one existing skip).
- Sentinel report:
  `runs/prompt-envelope-attribution-v1/sentinel-r1-report.json`
  (`4ac0888c1920d8848f0c4cdd9bf0c9dadd8f3f11da4da7ff4d87b748a7014a4d`)
- Exact-repeat report:
  `runs/prompt-envelope-attribution-v1/repeat-r2-report.json`
  (`0ee26675e9684992f2717016ce9fca287bbe8afe863d0de91994c38b358ae42c`)

Raw logs, prompts, responses, traces, and sandbox state remain ignored under
`runs/`.
