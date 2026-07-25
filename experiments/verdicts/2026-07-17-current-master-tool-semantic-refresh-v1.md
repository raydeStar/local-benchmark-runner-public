# Current-master tool-semantic refresh v1

## Verdict

**Diagnostic accepted; a separate response-contract oracle is authorized, but
no product candidate is.**

Current Sir Thaddeus `master` scored `9/16` with `16/16` valid artifacts on the
frozen local tool-semantic full-menu slice. Positive outcomes were `7/10`,
no-tool contracts were `2/6`, and none of the six no-tool cases invoked a
forbidden tool.

The historical pre-projection product scored `7/16` on the same public slice:
`5/10` positive and `2/6` no-tool. The two recovered positives are consistent
with the promoted answer-only successful-tool-evidence projection removing the
two former wrapper failures. Because the runs used different product SHAs and
were not an interleaved causal comparison, this refresh treats the movement as
current-state evidence rather than new promotion evidence.

## Current failure map

| Publicly observable class | Count | Interpretation |
|---|---:|---|
| Fabricated or skipped file argument/read | 2 | Argument translation remains imperfect. |
| Guessed Wiki page identifier without discovery | 1 | Multi-step evidence discovery remains imperfect. |
| User-supplied literal response paraphrased or replaced | 3 | Meets the frozen floor for a separate answer-blind oracle. |
| Incorrect answer about an exposed Wiki capability | 1 | Single factual/tool-awareness miss; below the candidate floor. |

The three literal-contract prompts expose the requested response in the public
user message. An evaluator-only oracle may therefore test deterministic
contract extraction without reading expected answers, hidden scorer fields, or
benchmark identifiers. It must include semantic mutations and adversarial
negatives; a direct product implementation is not yet justified.

## Results

| Measure | Current master | Historical reference |
|---|---:|---:|
| Strict correctness | **9/16** | 7/16 |
| Positive correctness | **7/10** | 5/10 |
| No-tool correctness | 2/6 | 2/6 |
| Validity | 16/16 | 16/16 |
| Positive verified outcomes | 7/10 | Not recorded under the corrected scorer |
| Model calls | 44 | 46 |
| Tool calls | 9 | 9 |
| Total tokens | 67,704 | 68,436 |
| p50 / p95 latency | 797 / 8,903 ms | 1,487 / 8,897 ms |
| p95 first token | 2,529 ms | 4,368 ms |
| Peak VRAM | 3,551 MB | 3,309 MB |

The invocation completed in `41.1` seconds. The p50 and first-token observations
improved, while p95 end-to-end latency was effectively unchanged and peak VRAM
was higher. These single-run resource values are descriptive, not a performance
promotion claim.

## Integrity and next action

- Product SHA: `a94ce4401b3d8aa5ddb4e4c650e0f182d8db7d0f`.
- Evaluator execution SHA: `dfc3ac6561f2f4aabf9bcb544eb2cbbf9ccbf117`.
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, context `8192`, temperature `0`.
- Planned and executed case evaluations: `16`.
- The product and evaluator worktrees were clean at inference start.
- Production assemblies contained none of the suite identifiers or canaries.
- Raw artifacts remain ignored under `runs/`; their path and hashes are in the
  manifest.

Predeclare one evaluator-only literal response-contract oracle on a fresh
branch. Stop if it cannot correct all three clustered misses without activating
on negative mutations. Only a repeated oracle result may authorize a product
candidate.
