# Gold Headroom Screen V1

**Verdict: rejected at the breadth gate; retain the evaluator screen. No new
product candidate is authorized.**

## Result

| Arm | Strict | Valid | Calls | Tokens | p50 / p95 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw minimal | 2/12 | 12/12 | 12 | 699 | 61 / 421 ms | 2,820 MB |
| Compact gold support | **9/12** | 12/12 | 12 | 1,592 | 76 / 373 ms | 2,820 MB |

Gold support produced seven paired wins, zero losses, and five unchanged
outcomes. The broad success gate nevertheless required directional headroom in
at least three of six categories.

| Category | Raw | Gold | Paired wins / losses | Disposition |
| --- | ---: | ---: | ---: | --- |
| Extraction | 0/2 | **2/2** | 2 / 0 | Headroom |
| Classification | 2/2 | 2/2 | 0 / 0 | Saturated raw |
| Arithmetic-result use | 0/2 | **2/2** | 2 / 0 | Headroom |
| Evidence synthesis | 0/2 | 1/2 | 1 / 0 | Closed on this pattern |
| Tool-result interpretation | 0/2 | 1/2 | 1 / 0 | Closed on this pattern |
| State decision | 0/2 | 1/2 | 1 / 0 | Closed on this pattern |

Only two categories cleared the frozen category gate, so the three-category
breadth gate failed.

## Failure interpretation

The three remaining gold-supported failures were genuine utilization errors,
not scorer defects:

- inventory synthesis returned the observed stock list instead of applying the
  reorder policy;
- tool-result interpretation selected the first search result instead of the
  uniquely tagged current result;
- state policy emitted two mutually exclusive actions instead of the single
  required approval decision.

This model reliably uses compact support for direct fact extraction and
verified numeric results. It is not yet reliable at applying an additional
selection, policy, or state-transition rule over that support.

## What this selects

Nothing new is authorized from this screen alone. Its useful architectural
boundary is narrower:

- continue investing in independently verified extraction and scalar-result
  delivery;
- retain the already promoted compact Wiki evidence, answer-only verified-tool
  projection, and safe local-file resolution patterns;
- do not generalize them into always-on evidence injection, generic planning,
  or a broad state-decision router;
- treat classification as saturated on this tiny slice rather than improvement
  headroom.

Any future extraction or verified-result candidate requires fresh semantic
mutations and its own manifest. These 12 tasks are consumed diagnostic evidence
and must not be tuned or rescored.

## Integrity

- All task content was newly authored from public capability taxonomies; no
  dataset record, response, rationale, or expected answer was copied.
- The tracked selection contains only IDs and prompt/support hashes.
- The support compiler cannot access scorers or outcomes.
- Both repositories were clean at their recorded SHAs.
- No product code, stronger model, LLM judge, tool, network retrieval, or
  training step was used.

## Provenance

- Product: `e5ffb45e3e9a142531c3e3a73b37c7c1d1866fc3`
- Evaluator execution: `031c978297894aa6fcaa79b3cd924749de1467fc`
- Model: `liquid/lfm2.5-1.2b@q4_k_m`, context 8192, temperature 0
- Planned and executed case evaluations: 24
- Raw artifact SHA-256: `04e22ad5d9ed2931a24993b1ce3ed56a6a51ac738f72f65d251f1c58e6ebf105`
- Gold artifact SHA-256: `a27e3421c9caf084f9db35b5b0c27d7bc398ef2e3cf1c6fda36776448a6ca1b6`
