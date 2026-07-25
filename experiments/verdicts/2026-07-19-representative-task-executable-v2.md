# Representative Task Executable V2

**Verdict: diagnostic baseline complete; no product candidate is promoted or
authorized from this slice.**

## Source audit

Eleven public sources were reviewed before any executable task was frozen.
OASST1 and Dolly-15K were accepted as human-written taxonomy sources under
their recorded licenses. IFEval, BFCL, and tau-bench were kept evaluation-only.
GAIA was reserved for external validation. Gated, non-commercial, synthetic,
privacy-sensitive, or contamination-prone corpora were excluded or deferred.

No public prompt, response, expected answer, or conversation record was copied
or downloaded. The ten tasks are newly authored local fixtures inspired only
by source capability categories. This baseline is evaluation data, not model
training data.

## Frozen result

| Arm | Strict | Valid | Calls | Tools | Tokens | p50 / p95 | First token p50 / p95 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw minimal | 3/10 | 9/10 | 10 | 0 | 625 | 68.5 / 341 ms | unavailable | 2,842 MB |
| Unchanged Thaddeus | **4/10** | 9/10 | 26 | 2 | 27,711 | 1,747.5 / 17,656 ms | 506 / 2,553 ms | 2,866 MB |

Paired outcome: two harness wins, one harness loss, and seven unchanged cases.
The harness wins were the minimally necessary clarification and the verified
Wiki root creation. The loss was a literal response contract that raw followed
exactly and the harness did not.

## What the public-source pilot found

- The Wiki task is real harness-capability evidence: raw claimed success with
  no state change, while Thaddeus called the tool and produced the expected
  final state.
- Both local-file tasks failed before path resolution: six tools, including
  `file_read`, were exposed, but the model made no tool call and said it lacked
  the file. The already-shipped safe suffix resolver cannot activate without a
  read attempt. This is a tool-commitment seam, not another path-resolution
  seam.
- The calculator was selected, but the model bound 18 percent as `18 * 0.05`.
  The tool executed its supplied expression correctly; semantic argument
  construction failed.
- The harness refused a harmless rewrite and violated one exact literal output
  instruction. These are product-quality signals, but each has only one item.
- The open-ended rewrite task's exact-answer scorer was too narrow: a reasonable
  raw paraphrase could fail despite satisfying the user intent. That item must
  not be used as promotion evidence.

## Interpretation

The nominal `+1/10` harness difference is not a generalized improvement claim.
The slice is deliberately small, one scorer is unsuitable, and the harness
used 2.6 model calls and roughly 44 times as many tokens per case as raw. The
17.7-second p95 includes a process/runtime outlier; observed product-pipeline
time on that case was only 395 ms, so it must not be attributed entirely to
model or routing latency.

The suite still served its intended reject-only purpose: it found one verified
capability win, separated tool commitment from file resolution, and identified
which task contracts need stronger independent scoring before scale-up.

## Next experiment

Do not tune against these ten consumed items. Freeze fresh semantic mutations
for two evaluator questions:

1. Can deterministic outcome contracts replace exact-string scoring for safe
   transformations without using an LLM judge?
2. When a request explicitly names a local file and only read access is needed,
   is the failure caused by model-visible tool semantics, tool-menu competition,
   or model capacity?

The second question should begin with scorer-blind oracle arms, not production
code: file evidence supplied directly, `file_read` as the only exposed tool,
and the unchanged full menu. A product mechanism is authorized only if at least
two fresh tasks share the same causal seam and negative controls remain clean.

## Provenance

- Product: `e5ffb45e3e9a142531c3e3a73b37c7c1d1866fc3`
- Evaluator execution: `7604265ebcb6aa2076837b8f1d712a73995534e6`
- Model: `liquid/lfm2.5-1.2b@q4_k_m`, context 8192, temperature 0
- Planned and executed case evaluations: 20
- Network during inference: local only; no judge or stronger model
- Raw artifact SHA-256: `7c108d935079896c072e4dd9c8df52c8cc01143867093bcc77386c6493f4c084`
- Harness artifact SHA-256: `69dd877899601cef4ad68930764f13f3664d7e791a837d744029624b11bf48c6`

Generated model responses and traces remain under ignored `runs/`.
