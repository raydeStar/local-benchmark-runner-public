# Date-arithmetic headroom v1

**Verdict: compact gold headroom passed; one deterministic product candidate is authorized.**

## Frozen setup

- Product baseline: `41ac1abd8e036a19c814ed92365973fdd5c97eb0`
- Evaluator baseline: `d57090038347f967afd3aea6706c5be933e12532`
- Evaluator run SHA: `fc2b586`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, context `8192`, temperature `0`, parallel `1`
- Slice: eight newly authored fixed-date tasks, balanced two each across
  calendar differences, date offsets, calendar properties, and schedule/time
  arithmetic
- Invocations: raw minimal, unchanged Thaddeus, and conditional compact gold
- Docker/network/stronger model/judge: none

## Results

| Arm | Strict | Valid | Calls | Tokens | p50 / p95 end-to-end | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw minimal | `1/8` | not reported | `8` | `568` | `46 / 274 ms` | `3,044 MiB` |
| Unchanged Thaddeus | `0/8` | `8/8` | `16` | `10,083` | `251 / 7,172 ms` | `3,049 MiB` |
| Compact gold evidence | `8/8` | `8/8` | `16` | `10,450` | `236 / 3,864 ms` | `3,049 MiB` |

Gold produced seven paired wins and zero losses versus raw, and eight wins with
zero losses versus unchanged Thaddeus. Every category scored `2/2`. The arm
cleared the frozen `7/8`, `+3/8`, full-validity, and breadth gates.

## Interpretation

This is a strong oracle result, not a product win. It proves that the same 1.2B
model can use a compact verified date result and obey the final response
contract across four operation families. It does not prove that the model can
select a date tool, bind its arguments, recover errors, preserve no-action
behavior, or meet product latency limits.

One separate candidate is authorized: a narrow, read-only deterministic date
calculation capability with explicit operations and strict input validation.
The candidate must beat both frozen controls on the same prompts, exercise the
real audited tool path, pass fresh malformed/ambiguous negative controls, and
remain one model/tool round rather than adding a planner or verifier.

## Artifacts

- Raw: `runs/20260721-073457-date-arithmetic-raw-r1-raw/run.json`
  (`1964d9027f3b32cc695de4f61e8882e72205e4578d82a894ad24836c7da1b5f5`)
- Unchanged: `runs/20260721-073521-date-arithmetic-harness-r1-harness-full/run.json`
  (`28d5ee00c32adb586b3d3b3a7eb4b946c81f891badcb020d890a764f7e4a1e40`)
- Gold: `runs/20260721-073625-date-arithmetic-gold-r1-harness-full/run.json`
  (`d79e7a98547973e555e725779a5a178fdb7ef869e95819315ed19e32ba9f5977`)

Raw artifacts remain ignored. The tracked public selection contains hashes and
taxonomy but no expected answers. Expected outputs appear only in the declared
evaluator-only gold prompts.
