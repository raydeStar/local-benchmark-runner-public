# Missing attachment request clause v2

## Verdict

**Rejected.** The candidate repeated a large deterministic latency and
call-count improvement, but fresh validation failed both precision and recall.
No product behavior should be merged.

## Frozen inputs

- Product baseline: `22e0e344c4db4985053bef20d7182c9cf5793fce`
- Product candidate: `dc6402f03ae93bb8cf8d67943972cb376736cec1`
- Evaluator baseline: `bc15f8085ced65981d7c057a5126a1ba7264127b`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, loaded context 8192
- Primary metric: truthful product behavior with perfect activation precision
  and recall; model-capacity and MMLU scores were not in scope

## What changed

V1 used unordered attachment and operation words. V2 required the top-level
clause to be an attachment-processing request, or an attachment declaration
immediately followed by one. It did not add exceptions for V1's reminder and
email failures.

## Results

| Gate | Candidate | Unchanged control | Result |
| --- | ---: | ---: | --- |
| Focused tests | 40/40 | n/a | pass |
| Development activation | 6/6 positive, 0/10 negative | n/a | pass |
| Development positive model calls | 0 | 23 | pass |
| Exact-repeat activation | 6/6 positive, 0/10 negative | n/a | pass |
| Repeat positive p95 first visible | 74 ms | 1,235 ms | pass |
| Repeat positive p95 end to end | 883 ms | 2,481 ms | pass |
| Fresh validation | 5/7 positive, 2/12 negative | not run after hard rejection | **fail** |

Development contained one 2.06-second pre-pipeline startup outlier on the first
candidate turn. Exact repeat reduced that first-turn outlier to 74 ms; the other
deterministic turns were visible in roughly 3 to 5 ms. The measured mechanism
itself was fast and used zero provider or tool calls.

The one-prompt controls were also informative but not promotion evidence. Raw
minimal used one call and 313 ms, asked for content, and made an overly broad
capability claim. Same-prompt direct used one call and 465 ms but hallucinated
that the absent attachment contained profile and system information. Both
passed the deliberately shallow `contains: attach` scorer.

## Fresh validation failures

- Missed `photo.jpg` because the artifact catalog was document-centric.
- Missed plural `spreadsheets` because the noun pattern was brittle.
- Intercepted content explicitly pasted in the prompt.
- Intercepted a resolvable `s3://` location.

These are mechanism failures, not infrastructure failures. All 19 validation
turns completed.

## Research conclusion

Clause anchoring was materially better than unordered word matching, but it did
not make lexical source detection a safe boundary. Adding every extension,
plural, URI scheme, and pasted-content phrase would become an endless and
fragile catalog. Stop the missing-attachment regex family.

A future version is justifiable only if the UI/runtime supplies structured
attachment metadata or the user selects an explicit attachment action. That
would make the decision deterministic from state rather than inferred language.

## Rollback

Delete the unpushed product branch and worktree. Retain this manifest, verdict,
and ignored raw artifacts. No rejected runtime code remains in production.
