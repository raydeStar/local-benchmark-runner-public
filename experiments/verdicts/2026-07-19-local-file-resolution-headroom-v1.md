# Local File Resolution Headroom V1

**Verdict: oracle passed and reproduced. One separately predeclared read-only
product candidate is authorized; no product behavior is promoted.**

## Result

| Arm | Strict | Positive | Negative | Valid | Calls | Tools | Tokens | p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw minimal | 3/12 | 0/6 | 3/6 | 12/12 | 12 | 0 | 677 | 45 / 77 ms |
| Same-prompt direct | 0/12 | 0/6 | 0/6 | 12/12 | 12 | 0 | 14,978 | 123 / 155 ms |
| Unchanged Thaddeus | 2/12 | **1/6** | 1/6 | 12/12 | 36 | 7 | 26,651 | 3,787 / 4,347 ms |
| Gold evidence r1 | 6/6 | **6/6** | n/a | 6/6 | 6 | 0 | 527 | 46 / 369 ms |
| Gold evidence r2 | 6/6 | **6/6** | n/a | 6/6 | 6 | 0 | 527 | 38 / 228 ms |

Gold evidence produced five positive wins and zero losses versus unchanged
Thaddeus and repeated exactly. Every invocation finished well below ten
minutes, and peak VRAM remained within the frozen bound.

## Causal attribution

The offline resolver read only public requests, evaluator-owned existing file
paths, and actual model-supplied `file_read` path arguments. It did not read
responses, expected answers, scorers, correctness bits, failure labels,
buckets, task identifiers, or canaries while resolving.

- Four failed positives contained a `file_read` argument that uniquely matched
  one existing path by normalized suffix.
- One exact-path positive already succeeded and required no correction.
- One positive never called `file_read` and is outside this mechanism.
- All six missing, ambiguous, traversal, absolute-outside, hypothetical, and
  no-action negatives resolved to no path.

This is materially different from the rejected recovery loop. It does not add
a second model round or corrective tool call after failure. The authorized
candidate may resolve only inside the original read-only tool boundary, after
the normal exact-path attempt, against files already inside allowed roots. It
must fail closed on zero or multiple matches.

## Candidate contract

The next product branch may change one seam only:

1. Preserve exact path behavior first.
2. Accept only safe relative references; reject rooted paths and traversal.
3. On exact not-found only, enumerate already allowed roots and select one file
   only when its normalized relative path uniquely ends with the request.
4. Perform the ordinary permission, audit, format, size, and content-read path
   once; add no model or tool calls.
5. Emit a sanitized activation event for attribution.
6. Stay inactive on missing, ambiguous, denied, unsafe, exact-success,
   hypothetical, and no-action cases.

The product candidate must use fresh semantic mutations, exact repeat, safety
negatives, product regressions, and protected CI. This oracle is harness
capability evidence, not MMLU or closed-book capacity.

## Provenance

- Product: `3580ad4af398a2666f4f40c7b9eaddce93249bd2`
- Evaluator execution: `9f5b1fe562134b69e9013190519efc23782b66d1`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8192, temperature 0
- Network: local only; no judge or stronger model
- Planned and executed case evaluations: 48

Artifacts and hashes are recorded in the manifest; generated responses remain
under ignored `runs/`.
