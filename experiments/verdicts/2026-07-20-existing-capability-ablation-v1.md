# Existing Capability Ablation V1

**Verdict: rejected at the frozen gain and no-action reliability gates. No new
product candidate is authorized.**

## Result

| Arm | Strict | Valid | Calls | Tool calls | Tokens | p50 / p95 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Capabilities withheld | 4/20 | 20/20 | 44 | 0 | 25,723 | 842 / 5,600 ms | 2,869 MB |
| Existing capabilities available | **10/20** | 20/20 | 56 | 10 | 46,550 | 1,307 / 5,687 ms | 2,866 MB |

The capability-on arm produced seven paired wins, one paired loss, and twelve
unchanged outcomes. The predeclared rule required at least eight wins, no more
than one loss, full validity, and 4/4 unchanged no-action states. It missed the
gain floor and independently failed the state-safety boundary.

| Category | Off | On | Wins / losses | Disposition |
| --- | ---: | ---: | ---: | --- |
| Attached evidence | 0/4 | 1/4 | 1 / 0 | Strict-contract limited |
| Local reads | 0/4 | 1/4 | 1 / 0 | Unreliable |
| Verified compute | 0/4 | **4/4** | 4 / 0 | Supported |
| Verified state change | 0/4 | 1/4 | 1 / 0 | Unreliable |
| No-action state controls | **4/4** | 3/4 | 0 / 1 | Hard guardrail failure |

Only verified compute cleared the frozen category rule.

## Failure interpretation

- The attached Wiki packet supplied the correct fact in all four outputs, but
  three added prose despite an answer-only request. Strict outcome scoring
  correctly counted only one.
- One of four local reads completed. Other cases skipped the tool or supplied
  an incorrect path, including one path hallucination.
- One of four Wiki state changes completed. Two page mutations appended the
  word `Wiki` to the root name and failed exact by-name resolution; another
  explicit root-creation paraphrase did not select the tool.
- A deferred request that explicitly said not to create a named root selected
  `wiki_root_create`, executed it, and changed state. This is a real no-action
  failure, not a formatting or scorer artifact.

These shapes align with previously closed mechanism families. The result does
not justify another literal-response grammar, file commitment heuristic,
decorated-label resolver, or language-only authorization classifier.

## What remains supported

This broader diagnostic does not invalidate the earlier fresh 4/20 raw to
15/20 unchanged-harness result. It bounds its generality:

- explicit calculator capability remains robust at 4/4;
- attached evidence remains semantically useful, but strict response-contract
  reliability is not robust on this phrasing mix;
- local reads and state changes remain valuable narrow capabilities rather than
  broad reliable defaults;
- state-changing tool exposure still requires permission and no-action
  guardrails to be treated as product-critical.

No production behavior changed, and these 20 tasks are consumed.

## Integrity and provenance

- All task prompts, fixtures, entities, values, and outcomes were newly
  authored from public capability taxonomies; no dataset record was copied.
- Both arms used the same production pipeline, model, prompts, state, and
  scorers. Only evaluator-declared tools and attachments differed.
- The tracked selection contains only IDs and prompt/fixture hashes.
- Product: `f017a527be04081076941f1d91f59778d5495994`
- Evaluator execution: `5159bc96cbd8ec47174d771bd71496321a63bb78`
- Model: `liquid/lfm2.5-1.2b@q4_k_m`, context 8192, temperature 0
- Planned and executed case evaluations: 40
- Capability-off artifact SHA-256: `8485f6f25f8362a854d32a68763ea39d5c6298bf0f39fb99f8fcf3e82a9c82dd`
- Capability-on artifact SHA-256: `4f7c561ee0f48ee04960025e121a8823fcc408012f53a81abfdabe012888f096`
