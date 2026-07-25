# Native model load contract v1

**Verdict: inconclusive-retained; do not promote v1.**

## Mechanism

Use LM Studio's native loaded-instance listing and official load endpoint to
verify or create the configured model instance with the visible runtime context
budget, Flash Attention, and GPU KV-cache offload. Preserve an unrelated or
already-loaded instance rather than silently displacing it. This is a provider
reliability mechanism, not an MMLU or model-capacity claim.

Product baseline: `45bb532f07c5dd08038ec172261ab37c9f35c9df`

Frozen candidate: `f2962ba228265963621fee223c3ab56e8eb0ab64`

Model: `liquid/lfm2.5-1.2b`, Q4_K_M, LM Studio, one concurrent
request. Baseline JIT-loaded 8,000 tokens; candidate loaded the declared 16,384.

## Valid paired result

| Run | Public contracts | Overflows | Provider calls | Permission prompts | p95 end to end | Peak GPU |
|---|---:|---:|---:|---:|---:|---:|
| Baseline development | 1/3 | 1 | 9 | 0 | 2,151.164 ms | 3,148 MiB |
| Candidate development | 2/3 | 0 | 13 | 1 | 2,578.755 ms | 3,165 MiB |
| Candidate repeat | 2/3 | 0 | 13 | 1 | 2,701.133 ms | 3,104 MiB |
| Baseline repeat | 1/3 | 1 | 9 | 0 | 2,147.410 ms | 3,000 MiB |

The candidate reproduced the intended provider state and the same one-contract
gain in candidate-first order. Both candidate runs emitted
`llm.model_autoload_ready`, reported exactly 16,384 native context tokens, and
removed the baseline `n_keep`/`n_ctx` overflow.

The same model response also requested `memory_store_facts` with an empty fact
array on the read-only memory case. The corrected evaluator conservatively
denied that request through the production permission API. The turn then
completed correctly, but the irrelevant permission prompt and four extra model
calls are product regressions. Repeat p95 was 1.258x baseline, narrowly outside
the predeclared 1.25x ceiling.

## Provider preservation

With the exact original 8,192-token instance already loaded, the candidate did
not reload, unload, or displace it. It emitted `llm.warmup_degraded` rather than
falsely claiming 16,384-token readiness, and the final native configuration was
an exact match. The provider remains restored to that sole 8,192-token target.

## Evidence integrity and disposition

The first development and repeat launches are diagnostic only because the
custom probe did not respond to production permission prompts. They exposed an
evaluator gap; their completion and latency values are not promotion evidence.
The evaluator was then frozen with a deterministic deny-and-record control and
the unchanged product SHA was rerun in both orders.

No hidden suite identifiers, expected answers, scorer imports, model-specific
gates, or benchmark-aware branches were added to production code. Validation
was not consumed after the candidate missed its permission and latency gates.

Retain the unmerged research branch because the lifecycle mechanism cleared
exact repeat and provider-preservation controls. Do not merge v1. A generalized
no-op permission or tool-selection fix must be evaluated independently against
the production baseline; only then may this frozen mechanism be rerun on a new
baseline.
