# Tool-call syntax headroom v1

## Verdict

**No product headroom; retain the diagnostic as evaluator infrastructure.**
LFM 1.2B and Qwen 2B each produced 8/8 parsed, schema-valid tool calls through
LM Studio. Neither produced a malformed content-only envelope that a
deterministic recovery parser could rescue. The predeclared authorization rule
therefore blocks product implementation.

Product baseline: `8fc24ea6c3a9aae628368d9868a95eb398d98e21`  
Evaluator diagnostic SHA: `5d91ee3`  
Suite: `tool-call-syntax-dev-8-v1`  
Tools executed: **none**

| Model | Parsed valid | Recoverable content | Valid shapes | P50/P95 ms |
|---|---:|---:|---:|---:|
| LFM 1.2B Q4_K_M | 8/8 | 0 | 8/8 | 877/1,383 |
| Qwen 2B Q4_K_S | 8/8 | 0 | 8/8 | 312/403 |

Artifacts:

- `runs/tool-call-syntax-headroom-v1/lfm-1.2b-r1.json`  
  SHA-256: `181cb23c8f5343a9b88d1e4e6f0e89a6f7ef97c4c56dda4e96fb16c2ec1da709`
- `runs/tool-call-syntax-headroom-v1/qwen3.5-2b-r1.json`  
  SHA-256: `aae9e1b6803c1126a7ff990af080eaeddab640c0553604aff05e2ffe57791da4`

## Interpretation

LM Studio reports both artifacts as trained for tool use and parsed every
forced single-tool response into the OpenAI-compatible `message.tool_calls`
field. A content-recovery parser would add an unexercised security surface and
cannot improve these cohorts.

This does not prove that every arbitrary model will call tools correctly.
Instead, the evaluator command becomes a cheap intake check for a newly added
model. A future product experiment is authorized only if a new model produces a
reproducible recoverable-content region and the strict negative corpus remains
at zero false positives.

## Integrity and disposition

- No tool was executed and no product state changed.
- No benchmark answer or hidden scorer was used.
- No expected value, suite identifier, or model identifier entered product
  code; in fact, product code was not changed.
- The Sir Thaddeus recovery-parser candidate is rejected before implementation.
- Keep the answer-blind evaluator command and its strict parser tests for future
  model intake.

