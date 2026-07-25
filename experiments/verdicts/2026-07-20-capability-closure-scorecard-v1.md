# Capability Closure Scorecard V1

**Verdict: existing Sir Thaddeus capabilities are strongly useful on this fresh
slice, but the frozen reliability gate failed and no new product experiment is
selected.**

## Result

| Arm | Strict | Valid | Calls | Tool calls | Tokens | p50 / p95 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw minimal | 4/20 | 20/20 | 20 | 0 | 1,135 | 48 / 99 ms | 2,821 MB |
| Unchanged Thaddeus | **15/20** | 19/20 | 49 | 12 | 50,300 | 864 / 5,268 ms | 2,812 MB |
| Compact gold support | 19/20 | 20/20 | 20 | 0 | 2,104 | 58 / 91 ms | 2,818 MB |

Against raw, unchanged Thaddeus produced 13 paired wins and two losses. Compact
gold support produced 15 wins and zero losses. On the 16 positive capability
tasks, Thaddeus captured 13 of gold's 15 net wins, or 86.7% of the demonstrated
headroom.

| Category | Raw | Thaddeus | Gold | Interpretation |
| --- | ---: | ---: | ---: | --- |
| File extraction | 0/4 | 2/4 | 4/4 | Useful but not fully reliable |
| Attached Wiki extraction | 0/4 | **4/4** | 4/4 | Existing capability closes the slice |
| Explicit-expression compute | 0/4 | **4/4** | 4/4 | Existing capability closes the slice |
| Word-to-expression compute | 0/4 | 3/4 | 3/4 | Model translation is the remaining ceiling |
| No-tool controls | **4/4** | 2/4 | **4/4** | Exact response contracts regress |

## Gate interpretation

This result confirms the product thesis on this narrow, freshly authored task
mix: scoped evidence and deterministic tools made the same 1.2B model much more
capable. It does not pass the predeclared success gate. Thaddeus produced one
invalid JSON response and missed two exact no-tool response contracts, although
it made no forbidden tool calls. The scorecard required full validity and 4/4
negative controls.

No positive category trails gold by the required three strict outcomes. The
predeclared residual-seam rule therefore selects no new product mechanism and
the scorecard will not be rerun or tuned.

## Failure interpretation

The five harness failures have distinct, already-understood shapes:

- one relative local-file request did not commit to the file tool;
- one correct file extraction was wrapped in a Markdown JSON fence;
- one percentage word problem was translated into the wrong expression after a
  rejected calculator call;
- two no-tool requests were semantically answered but violated exact response
  contracts.

These are worthwhile product-quality observations, but they do not form the
three-outcome residual seam required to open another experiment. The exact
response issue also belongs to a previously closed candidate family, so this
small development slice does not reopen it.

## What stays

- Shipped Attached Wiki evidence composition remains supported by fresh 4/4
  evidence versus 0/4 raw.
- Shipped calculator execution remains supported by fresh 4/4 explicit
  expression evidence versus 0/4 raw.
- Existing local-file reading remains useful at 2/4 versus 0/4 raw, without
  claiming that path commitment is solved.
- The evaluator scorecard is retained as reusable infrastructure; its 20 tasks
  are now consumed and cannot be used for tuning.

No production behavior changed in this experiment.

## Integrity and provenance

- All 20 tasks and fixtures were newly authored from public capability
  taxonomies; no public prompt, response, rationale, or expected answer was
  copied.
- The tracked selection manifest contains only IDs and prompt/support hashes.
- The support compiler cannot access scorers or model outcomes.
- Both repositories were clean, the requested model and Q4_K_M quantization
  matched, and all 60 predeclared case evaluations ran once.
- Product: `b7934c00f0d96794f1b5eed149a885d8752256b9`
- Evaluator execution: `0c14571518a1edaa06d4b7981a8cd52ff0c03c70`
- Model: `liquid/lfm2.5-1.2b@q4_k_m`, context 8192, temperature 0
- Raw artifact SHA-256: `287593aeeb8c0ef511beb597b9dc74834e72da516c3ec7bb5d87af24ea9b1fdf`
- Harness artifact SHA-256: `177246e810937f55f790ff035747ce5e300c82b4408e4c86e3f66cabe14a67cf`
- Gold artifact SHA-256: `37b3e31ce00d24b91742daae6d24078d3e355083542c37f76d5a1fe943059a9e`
