# Memory Capability Surface Oracle v1

**Verdict: oracle passed twice; the existing selector family remains closed.**

## Question

Prompt-envelope attribution showed that the frozen explicit-memory request
overflowed because the main model saw sixty tool definitions. This
evaluation-only oracle asked whether the unchanged model could complete the
same task when supplied exactly the required read capability.

The oracle did not change production routing or runtime code. It used the
existing harness allowlist seam to expose only `memory_retrieve` in fresh,
empty-memory sandboxes.

## Frozen configuration

- Product baseline: `d2771ce2db8e97735716f9db8c2692e6b69df475`
- Product diagnostic: `da39fa7940b9f12e461ee99f7c3cc6d8dd6be0d1`
- Evaluator runner: `809bbbb0e7aebf38d7af3d3cb2846d2c2b2a72fa`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`
- LM Studio and runtime context: 8,192 tokens
- Requested output: 2,048 tokens; temperature: 0.7; concurrency: 1
- New case evaluations: 2/2, in separate fresh sandboxes
- Compatible full-surface controls: the two immediately preceding attribution
  runs on the same product diagnostic SHA and frozen settings

## Result

| Metric | Full surface, repeated | Oracle development | Oracle repeat |
| --- | ---: | ---: | ---: |
| Public empty-memory contract | failed via provider overflow | pass | pass |
| Context overflow | yes | no | no |
| Main visible tools | 60 | 1 | 1 |
| Message estimate | 1,594 | 1,594 | 1,594 |
| Tool-definition estimate | 8,455 | 248 | 248 |
| Complete input estimate | 10,049 | 1,842 | 1,842 |
| Requested output | 2,048 | 2,048 | 2,048 |
| Estimated request budget | 12,097 | 3,890 | 3,890 |
| Estimated context headroom | -3,905 | 4,302 | 4,302 |

Both oracle reports are byte-identical because they contain only frozen case
labels, booleans, counts, and token estimates. Raw prompts, responses, memory
state, logs, tool names, definitions, and arguments remain ignored under
`runs/`.

## Decision

The correct capability surface creates enough headroom for this model to
complete the task. That establishes causal headroom: the failure is not an
unavoidable capacity ceiling.

The oracle is not a production win. It knew the required capability in advance
and therefore did not test whether Thaddeus can select it safely.

After the run, the experiment ledger was reconciled against earlier candidates.
That review found that the compatible conservative selector family had already
been tested. V1 removed the overflow but remained below promotion; precedence
v2 routed four of ten fresh action controls to memory; and the unchanged
current-master v3 replay increased provider calls from 45 to 50 despite good
routing precision. Those results still control the product decision. This
oracle does not reopen or authorize another phrase-based tool-budget candidate.

The frozen pre-run decision rule is retained in the manifest for auditability.
A future candidate would need a materially different selection mechanism and a
predeclared explanation for how it addresses both unsafe selection and the
provider-call regression. It would then need to survive:

- explicit-memory paraphrases and irrelevant-tool distractors;
- implicit-memory and general-knowledge negatives;
- memory write/update/delete requests that must retain write capabilities;
- ordinary conversation and explicit non-memory tool tasks;
- exact repeat, context-overflow checks, and existing routing/product tests.

No exact model ID, fixture label, prompt fragment, expected answer, or benchmark
score may participate in runtime selection.

## Artifacts

- Development:
  `runs/memory-capability-surface-oracle-v1/development-r1-report.json`
  (`05d1992e942cd88c149ad924e3cd948dab3987704e6d8263d9535f285734ac2d`)
- Exact repeat:
  `runs/memory-capability-surface-oracle-v1/repeat-r2-report.json`
  (`05d1992e942cd88c149ad924e3cd948dab3987704e6d8263d9535f285734ac2d`)
