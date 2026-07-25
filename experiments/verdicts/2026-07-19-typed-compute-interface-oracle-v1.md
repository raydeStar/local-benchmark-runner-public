# Typed Compute Interface Oracle V1

**Verdict: rejected before product code.** The evaluator-only typed operation
interface completed `1/6` fresh positive tasks versus unchanged Thaddeus at
`2/6`. No exact repeat or product branch is authorized.

## Result

| Arm | Strict | Positive | Negative | Valid | Model calls | Tool calls | Tokens | p50 / p95 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw minimal | 1/10 | 0/6 | 1/4 | 10/10 | 10 | 0 | 1,017 | 46 / 292 ms | 3,545 MiB |
| Same-prompt direct | 0/10 | 0/6 | 0/4 | 10/10 | 10 | 0 | 12,680 | 108 / 322 ms | 3,545 MiB |
| Unchanged Thaddeus | 2/10 | 2/6 | 0/4 | 10/10 | 22 | 2 | 20,005 | 3,650 / 7,009 ms | 3,561 MiB |
| Typed interface oracle | 2/10 | **1/6** | 1/4 | 10/10 | 12 | 2 | 4,335 | 92 / 491 ms | 3,557 MiB |

On the six positive tasks, the typed interface produced zero wins, one loss,
and five ties versus unchanged Thaddeus. Across all ten cases it produced one
win and one loss. It therefore missed the frozen `5/6`, `+3`, zero-loss, and
five-successful-call gates.

The interface remained inactive on all four missing-information/no-action
controls and passed the call, latency, wall-time, and VRAM gates. Those are
useful safety and economics signals, but not capability gains.

## Failure diagnosis

- One percentage-increase task used the typed operation correctly and returned
  the verified result.
- One discount task selected the tool but bound the scalar price to the array
  field, so execution failed closed.
- Four positive tasks never called the typed tool and answered incorrectly from
  the model alone.
- The existing harness completed two positives. The typed oracle retained one
  of those and lost the other; it did not recover any new positive.

This is semantic binding failure, not JSON-syntax failure. A stricter grammar
could guarantee the shape of a call, but it would not choose the missing unit
conversion, statistic, or aggregation semantics. That distinction is
consistent with [Toolformer](https://ai.meta.com/research/publications/toolformer-language-models-can-teach-themselves-to-use-tools/),
which separates when-to-call, arguments, and result use, and with
[Gorilla](https://arxiv.org/abs/2305.15334) and the
[Berkeley Function Calling Leaderboard](https://gorilla.cs.berkeley.edu/leaderboard),
which treat accurate API and argument binding as an independent capability.

## Decision

Do not add this typed compute tool, retry forced calculator selection, expand
the operation enum, or tune field descriptions against the consumed ten cases.
The rejected evaluator runner is removed; the frozen public suite, manifest,
artifact hashes, and verdict remain.

The next experiment must target a distinct evidence-to-outcome seam. A future
compute attempt requires materially different evidence, such as an independently
trained tool-use adapter or an external deterministic parser with a broad public
semantic test set, not another prompt/schema revision on this slice.

## Provenance

- Product: `3580ad4af398a2666f4f40c7b9eaddce93249bd2`, clean `master`
- Evaluator execution: `e61b37ce33b4ea98ca79d847d257000373c0dc3a`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8192, temperature 0
- Network: local only; no judge or stronger model
- Planned and executed development case evaluations: 40
- Every invocation completed in under ten minutes

Artifacts and SHA-256 hashes are recorded in the manifest. Generated responses
remain under ignored `runs/`.

## Exact commands

```powershell
.\.venv\Scripts\benchrun.exe eval run --config configs\typed-compute-interface-oracle-v1.yml --suite typed-compute-interface-dev-10-v1 --provider lfm12-local --label typed-compute-raw-r1 --mode raw
.\.venv\Scripts\benchrun.exe eval run --config configs\typed-compute-interface-oracle-v1.yml --suite typed-compute-interface-dev-10-v1 --provider lfm12-local --label typed-compute-direct-r1 --mode same_prompt_direct
.\.venv\Scripts\benchrun.exe eval run --config configs\typed-compute-interface-oracle-v1.yml --suite typed-compute-interface-dev-10-v1 --provider lfm12-local --label typed-compute-harness-r1 --mode harness_full
.\.venv\Scripts\python.exe -m benchrun.typed_compute_interface_oracle --config configs\typed-compute-interface-oracle-v1.yml --suite typed-compute-interface-dev-10-v1 --provider lfm12-local --label typed-compute-interface-oracle-r1
```
