# Helper-call activation and latency cohort v1

**Verdict:** diagnostic accepted; no routing or fast-path product candidate

## Question

Does unchanged Sir Thaddeus invoke optional helper LLM stages often enough,
and do those stages add enough blocking time on ordinary conversation, to
justify a latency-focused routing refactor?

## Frozen environment

- Product: `22e0e344c4db4985053bef20d7182c9cf5793fce`
- Evaluator baseline: `d7680ed190c7fb1a58e7eff58d3231e6e63823b2`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`
- LM Studio loaded context: 8,192 tokens
- Runtime configured context window: 16,384 tokens
- Temperature: 0.7
- Cohort: the frozen 15-category desktop routing-latency campaign
- Invocation budget: one repeat per invocation, each under ten minutes

No production behavior, prompt, route, tool policy, memory policy, validation,
repair, or streaming logic changed.

## Infrastructure correction

The first 19.2-second attempt was invalid because the clean product worktree
did not contain the built MCP server beside the runtime. Logs showed
`mcp.server.missing`, zero exposed tools, and no possible Footman activation.
The existing MCP server was built and staged into ignored build output; no
tracked product file changed. Both frozen runs were then repeated byte-for-byte.

## Repeated result

| Metric | Development | Exact repeat | Pooled |
| --- | ---: | ---: | ---: |
| Completed turns | 15/15 | 15/15 | 30/30 |
| Public checks | 14/15 | 14/15 | 28/30 |
| Fully attributed | 14/15 | 14/15 | 28/30 |
| Provider calls | 42 | 42 | 84 |
| Helper provider time | 4,525 ms | 4,472 ms | 8,997 ms |
| p50 first visible | 727 ms | 617 ms | 704 ms |
| p95 first visible | 2,138 ms | 1,252 ms | 2,050 ms |
| p50 end to end | 2,204 ms | 1,823 ms | 1,868 ms |
| p95 end to end | 3,990 ms | 3,939 ms | 3,939 ms |

Prompt assembly was negligible: pooled p50 was 0.014 ms and p95 was 2.98 ms.
Provider queue wait was effectively zero in the observed calls.

## Helper activation

| Helper | Pooled activation | Ordinary activation | Ordinary cost | Frozen threshold |
| --- | ---: | ---: | ---: | --- |
| Memory classifier LLM | 10/30 | 2/10 | 110 ms median; 1.2% E2E | Not met |
| Footman LLM | 0/30 | 0/10 | 0 ms | Not met |
| Guardrails LLM | 0/30 | 0/10 | 0 ms | Not met |
| Completion-validator LLM | 24/30 | 8/10 | 204 ms median; 8.8% E2E | Not met |
| Completion repair | 7 attempts | 0/10 | 0% ordinary E2E | Not met |
| Search-fallback LLM | 0/30 | 0/10 | 0 ms | Not met |

Across the ten ordinary-conversation turns, all optional helper provider work
was 10.0% of aggregate end-to-end time. Completion validation was frequent but
modest. Footman did not make a model call: every observed decision was a
deterministic high-confidence route.

The cohort therefore does not support the hypothesis that an LLM router blocks
nearly every ordinary response. It does show that a post-draft validator LLM is
common, but the measured cost did not cross the predeclared candidate gate and
global removal has already reduced quality in prior experiments.

## Reliability findings

Two findings deserve separate follow-up rather than being folded into a routing
refactor:

1. The same explicit-memory turn failed in both runs because the runtime budget
   assumed 16,384 tokens while LM Studio was loaded at 8,192. The provider
   rejected a prompt with `n_keep=10699` against `n_ctx=8192`; the router then
   mislabeled the failure as `lm_unreachable` and returned a stub response.
2. Seven completion-repair attempts made 14 provider calls, consumed 2,740 ms,
   and changed zero final outputs. Existing diagnostics do not distinguish an
   identical repair from a changed repair that failed revalidation, so removing
   those calls is not yet justified.

The context-window mismatch is the stronger reliability issue. A separate
product candidate should first align prompt budgeting with the provider's
actual loaded context and preserve current compaction and safety behavior. The
repair signal belongs in an instrumentation-only follow-up that records boolean
outcomes, not response text.

## Decision

Do not implement a layered conversational router or remove validation based on
this cohort. Preserve the current production path. The smallest justified next
work is a separately predeclared context-budget reliability fix; the next
latency-specific work is instrumentation of no-change repair attempts.

Direct answer: routing is not currently causing enough demonstrated avoidable
ordinary-conversation latency to justify a routing refactor. The dominant
actionable defect found here is context-budget mismatch, not route selection.

## Verification and artifacts

- Runtime and MCP server Debug builds passed.
- Evaluator focused tests and the complete evaluator test suite passed.
- Product worktree remained clean.
- Combined report: `runs/helper-call-latency-cohort-v1/combined-report.json`
  (`58511f107481d660593ea2af0d1283210a33bd2156a0e79e8741379105498a49`)
- Human-readable report: `runs/helper-call-latency-cohort-v1/combined-report.md`
  (`1b07aac8f1af51d8a9c262636149bd169f8b00597e12dd2f7028ff21469ea3d6`)

Raw logs, audits, traces, prompts, and responses remain ignored under `runs/`.
