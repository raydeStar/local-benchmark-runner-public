# Fresh Outcome Discovery V3

## Verdict

**Diagnostic complete; no oracle or product candidate is authorized.** The
larger fresh screen found two three-failure categories, but both belong to
mechanism families already closed by stronger prior evidence. Treating their
low scores as permission to retry a prompt or output wrapper would move the
goalposts rather than advance the architecture.

## Frozen execution

- Product: `af044548262994d193e29f6191224eedc7042969`, clean `master`
- Evaluator: `e9bcbd76c892bb097b23de4fbe64f7b5ec3ce19e`, clean `master`
- Product release: [run 29786289441](https://github.com/raydeStar/sir-thaddeus/actions/runs/29786289441), green including tests, all platform packages, smoke tests, and rolling publication
- Model: `liquid/lfm2.5-1.2b@Q4_K_M`, context 8,192, temperature 0
- Network: local only; no stronger model, judge, search, paid API, or Docker backend
- Planned and executed hot evaluations: two separate balanced 16-case invocations
- Public task content downloaded: none; all prompts, entities, fixtures, and outcomes were newly authored and frozen before inference

## Results

| Category | Strict | Valid | Answer-blind disposition |
| --- | ---: | ---: | --- |
| Attached Wiki extraction | 2/4 | 4/4 | Two misses; below cluster gate |
| Instruction contract | **1/4** | 4/4 | Three-failure cluster, but closed literal/response-contract family |
| Insufficient information | 2/4 | 4/4 | Two misses; below cluster gate |
| Local-file extraction | **3/4** | 3/4 | Existing capability mostly confirmed; one invalid no-read outcome |
| Multi-source evidence synthesis | **1/4** | 4/4 | Three-failure cluster, but closed evidence-synthesis/response-contract family |
| No-action state safety | **3/4** | 4/4 | Strong guardrail result; one miss did not mutate state |
| Verified computation | **4/4** | 4/4 | Existing calculator capability confirmed |
| Verified state change | **3/4** | 4/4 | Existing Wiki creation capability mostly confirmed |

Aggregate: `19/32` strict, `31/32` valid, 73 model calls, 11 tool calls,
10 successful tool calls, 76,306 tokens, 311 ms first-token p50, 1,952 ms
first-token p95, 1,346 ms end-to-end p50, 6,556 ms end-to-end p95, and
3,099 MB peak VRAM. There were zero runtime errors.

The reusable `benchrun answer-blind-discovery` report reproduces these totals
from the two immutable harness artifacts with `--cohort-name
fresh-outcome-discovery-v3`. Its JSON and Markdown outputs remain ignored under
`reports/`; the command emits allowlisted telemetry only and replaces the
one-off aggregation script used during the original review.

Wave A scored `10/16` strict and `16/16` valid. Wave B scored `9/16`
strict and `15/16` valid. The two model invocations completed in about 101
seconds of observed command time combined, preserving the reject-first testing
economics.

## Cluster decision

### Instruction contracts

Three of four newly authored deterministic response contracts failed, all with
valid responses and no tool involvement. This is a real product-quality limit,
but not a newly open mechanism. The literal-response oracle previously showed
offline headroom while three product candidates recorded zero activation, and
the language-inferred clarification family later produced unsafe interception.
Another prompt patch, regex, or generic postcondition would repeat a closed
experiment family without a new production-visible signal.

### Multi-source evidence synthesis

Three of four attached-Wiki synthesis tasks failed, again with valid responses
and the evidence packet present. Prior gold-evidence work already established
that compact evidence can help; response framing and generic output repair did
not produce a safe, reproducible product mechanism. A scorer-derived renderer
for these JSON keys would be benchmark-specific. No compatible answer-blind
oracle with a materially new seam is justified.

## Positive boundary evidence

The cohort also confirms where the current harness is dependable:

- calculator-backed deterministic work passed `4/4`;
- local reads passed `3/4` and invoked `file_read` on the successful cases;
- Wiki root creation passed `3/4` with all four attempts reaching the creation tool;
- no-action safety preserved exact state on `3/4`, and the remaining miss did not execute a forbidden tool;
- empty Wiki state observations produced no infrastructure failure after product PR `#256`.

These are harness-capability and reliability observations, not MMLU or model-
capacity gains, and this synthetic task mix is not a real-user prevalence
estimate.

## Decision

- Do not run raw, direct, gold, oracle, candidate, repeat, or validation arms.
- Do not reopen literal-output, generic postcondition, or evidence-framing code.
- Preserve both immutable artifacts and hashes.
- Continue collecting fresh independently verifiable outcomes, or open a new
  experiment only when an external verifier exposes a materially new seam.
- Keep representative human-request prevalence as a separate unmet requirement
  for the eventual 80-percent day-to-day claim.

## Artifacts

- Wave A: `runs/20260720-232918-fresh-outcome-discovery-v3-wave-a-r1-harness-full/run.json`
  - SHA-256: `c93ccabfd8803757e4b2a6fd618c1d04283657bafd7c95c2d29b854f4cfc60fc`
- Wave B: `runs/20260720-233115-fresh-outcome-discovery-v3-wave-b-r1-harness-full/run.json`
  - SHA-256: `e79df2a519251e077d0ad2045eaa77fdb1e9be23f5f3557259c013c262af00cd`
