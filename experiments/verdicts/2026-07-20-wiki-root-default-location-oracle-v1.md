# Wiki Root Default Location Oracle V1

**Verdict: oracle passed and reproduced. One separately predeclared product
candidate is authorized; no production behavior is promoted.**

## Result

| Invocation | Full schema exact | Name-only exact | Structural validity | Paired wins / losses | P50 / P95 |
|---|---:|---:|---:|---:|---:|
| Development | 6/8 | **8/8** | 16/16 | 2 / 0 | 744 / 835 ms |
| Exact repeat | 6/8 | **8/8** | 16/16 | 2 / 0 | 830 / 1,301 ms |

The same two full-schema prompts produced an otherwise correct root name plus
an invented optional `path` on both invocations. The name-only schema preserved
the exact public root name on all eight prompts. It also reduced aggregate
prompt tokens from 1,362 to 1,090 per arm. Provider latency did not improve
consistently, so this is argument-accuracy headroom rather than a latency claim.

## Interpretation

The production contract already creates a root in the configured Wiki library
when `path` is omitted. Recent, now-consumed product validation also observed
three authorized root requests fail because the same model invented unsafe
absolute paths. This direct oracle does not reuse those prompts and does not
execute any tool. It isolates one causal question: can the model preserve the
user-owned name when an application-owned deployment detail is removed from
the schema? The answer reproduced as yes.

This does not prove a product win. A separately frozen production candidate
must still demonstrate final-state improvement and preserve:

- explicit valid custom-location requests;
- hypothetical, deferred, negated, and ambiguous no-action requests;
- fresh call-scoped Wiki write confirmation;
- normal tool execution, streaming, and desktop/headless parity;
- unchanged model-call count and acceptable latency/resource use.

## Integrity and provenance

- Evaluator baseline: `760f1bbf558e4e0091de4ac26e3e7464e422f9c1`
- Oracle implementation: `f0c99e76a712b5ce669ad661eb0679dab0a52131`
- Product behavior baseline: `4d692444c3f5c3e011479904300bc38d17de91fe`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8192, temperature 0
- Planned and actual evaluations: 16 per invocation, two invocations
- Development artifact SHA-256: `85f71215fb4a81fa5cb5288d0f4b9b012808cc24e1fa80138baa8748a2b975a1`
- Repeat artifact SHA-256: `716d68bf9ccd6d232a013eb3707439b75d56a24b98547cccfd8d69e75b4db71d`
- Expected arguments stayed evaluator-only; tools were forced but never executed.
- No suite ID, expected value, scorer, or model-specific branch entered production.

## Next gate

Predeclare one product candidate from current `master`. The narrow mechanism
may suppress the optional `path` only for an explicit ordinary root-creation
turn where the existing selector activates and the user did not request a
location. Requests containing an explicit location stay on the unchanged
schema. Build fresh positive and negative suites before the first product-model
run; do not tune against the consumed Wiki confirmation validation.
