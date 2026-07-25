# Selective evidence v1 — routing candidate rejected before implementation

## Verdict

**Rejected. Do not add another deterministic web-search route. No Sir Thaddeus
product code was written.**

The frozen prerequisite required the explicit actual-retrieval route to score
at least 6/8. It scored 3/8. More importantly, unchanged Thaddeus already called
`web_search` on all eight implicit recent-fact prompts, so there is no missing
route for this candidate to repair.

## Results

| Arm | Strict | Valid | Model calls | Web calls | Tokens | p50 | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw | 1/8 | 7/8 | 8 | 0 | 7,321 | 2,245 ms | 7,064 ms |
| Same-prompt direct | 0/8 | 7/8 | 8 | 0 | 15,490 | 2,166 ms | 6,156 ms |
| Unchanged harness | 3/8 | 6/8 | 29 | 8 | 59,988 | 7,602 ms | 17,514 ms |
| Explicit-search oracle | 3/8 | 8/8 | 31 | 15 | 100,295 | 8,535 ms | 20,367 ms |

Explicit forcing versus unchanged produced one paired win, one paired loss, and
six unchanged outcomes. It increased calls, tokens, and latency without a net
strict gain.

## Diagnosis

The search backend returned results and the generated queries were relevant.
Several failed final responses nevertheless drifted away from the user request:

- a greeting replaced the SPHEREx answer;
- a current-date summary replaced the Super Bowl answer;
- profile-memory text replaced factual answers;
- a correct Paris Saint-Germain response was marked wrong because the frozen
  `contains` scorer did not normalize a non-ASCII hyphen.

The scorer false negative is recorded but not used to revise the frozen gate.
Crediting it would raise the explicit route only to 4/8, still below 6/8.

## Integrity and disposition

- The manifest and suite were frozen before the first run.
- Runtime code received no expected answers, suite IDs, or benchmark-specific
  entities.
- No product branch was created and no production behavior changed.
- Exact repeat, negative controls, and validation were not consumed because the
  prerequisite oracle failed.

## Next materially different experiment

The next candidate should target **evidence-preserving response synthesis**, not
routing. A useful precondition is to capture the draft immediately after the
tool loop and compare it with the final response after completion validation and
fallback. If correct tool-grounded drafts are being overwritten, test one narrow
postcondition that preserves a supported direct answer while still allowing
repair for genuinely incomplete drafts. If the tool-loop draft is already
wrong, move the experiment to result selection or evidence extraction instead.
