# Baseline MMLU Attribution v1 Verdict

Status: completed on 2026-07-14  
Decision: no candidate; preserve unchanged production behavior  
Evaluator control: `25874f88b27a1c14dd29ba1a5020e49cf82d2a78`  
Product control: `860aa14dfe7739548251673b91d7fade404a115e`

## Verdict

No model met the predeclared threshold for orchestration loss or production-prompt
burden. A direct-language MMLU fast path is therefore not justified. Validation
and confirmation remain untouched, and no candidate failure is counted.

The unchanged harness reproducibly exceeded raw on the lower-bound, compact, and
upper-sparse development runs. It trailed raw by one item on the practical sparse
model, below the two-item trigger. The honest next step is a separately manifested
generalized capability experiment, not routing code targeted at these questions.

## Strict results

Each cell is repeat 1 / repeat 2 correct out of 20. Strict evaluator correctness,
not the Sir harness rubric, is authoritative.

| Model | Raw | Same-prompt direct | Harness full | Classification |
|---|---:|---:|---:|---|
| `liquid/lfm2.5-1.2b` Q4_K_M | 10 / 10 | 10 / 11 | 13 / 13 | Harness gain; no routing loss |
| `gemma-4-e4b-it` Q4_K_S | 10 / 11 | 12 / 13 | 12 / 13 | Prompt gain retained by harness |
| `lfm2.5-8b-a1b` Q4_K_M | 7 / 7 | 6 / 6 | 6 / 6 | One-item prompt cost; below trigger |
| `unsloth/gemma-4-26b-a4b-it` Q4_K_S | 15 / 15 | 16 / 16 | 16 / 16 | Prompt gain retained by harness |

Paired mean-over-repeat flips versus raw:

| Model | Same-prompt W/L/T | Harness W/L/T |
|---|---:|---:|
| `liquid/lfm2.5-1.2b` | 2 / 2 / 16 | 4 / 1 / 15 |
| `gemma-4-e4b-it` | 4 / 2 / 14 | 3 / 0 / 17 |
| `lfm2.5-8b-a1b` | 1 / 2 / 17 | 1 / 2 / 17 |
| `unsloth/gemma-4-26b-a4b-it` | 1 / 0 / 19 | 1 / 0 / 19 |

## Resources across both repeats

| Model | Mode | Strict | Valid | P50 ms | P95 ms | Calls | Peak VRAM MB | Total tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `liquid/lfm2.5-1.2b` | raw | 20/40 | 36/40 | 1,063 | 4,918 | 40 | 3,089 | 90,486 |
|  | same-prompt | 21/40 | 40/40 | 1,346 | 3,804 | 40 | 3,168 | 133,191 |
|  | harness | 26/40 | 38/40 | 1,764 | 5,367 | 120 | 3,262 | 208,008 |
| `gemma-4-e4b-it` | raw | 21/40 | 37/40 | 5,076 | 18,322 | 40 | 7,393 | 88,243 |
|  | same-prompt | 25/40 | 36/40 | 3,510 | 13,627 | 40 | 7,388 | 128,097 |
|  | harness | 25/40 | 40/40 | 6,760 | 19,149 | 178 | 7,389 | 308,970 |
| `lfm2.5-8b-a1b` | raw | 14/40 | 22/40 | 5,425 | 7,919 | 40 | 7,324 | 111,968 |
|  | same-prompt | 12/40 | 25/40 | 5,827 | 7,741 | 40 | 7,296 | 159,710 |
|  | harness | 12/40 | 26/40 | 6,085 | 7,800 | 106 | 7,290 | 204,696 |
| `unsloth/gemma-4-26b-a4b-it` | raw | 30/40 | 40/40 | 4,557 | 12,120 | 40 | 20,927 | 81,276 |
|  | same-prompt | 32/40 | 40/40 | 2,790 | 10,707 | 40 | 20,937 | 121,644 |
|  | harness | 32/40 | 40/40 | 6,878 | 12,106 | 152 | 21,029 | 253,065 |

Harness token totals were recovered from the immutable Sir summary artifacts
after the evaluator adapter was found to drop parsed token fields. The scoring,
validity, call, latency, and VRAM fields were unaffected. The adapter regression
is fixed separately before any future benchmark execution.

First-token latency is unavailable because the current LM Studio transport is
non-streaming. Reported latency is request-to-complete latency; the UI's simulated
chunk streaming is not included.

## Run artifact hashes

All paths are under `runs/` and remain ignored. Hashes cover each `run.json`.

```text
20260714-182638-baseline-lower-r1-raw e7e5374997b1143b8e3b1105a4f1a480361acab202cb8990675ac5bd8c712832
20260714-182734-baseline-lower-r1-same-prompt-direct 3390071e7ec7ce1f0328fb0daad7b6bb235646d7f6af878fd2ebda33ac248977
20260714-182832-baseline-lower-r1-harness-full 9319b1361b2930af28341cd09dd593cfa5205a24a0ec72629c446e9f48f09d3a
20260714-182950-baseline-lower-r2-harness-full f7fbccd2d2b23806707f0f2c211eb3a11a8fc3ad763b54e483289cdaafbc7738
20260714-183047-baseline-lower-r2-same-prompt-direct ccecd0c0c42535ae446e4f5ee679d964f60fecdcc35abe66507d166b5240f7cb
20260714-183132-baseline-lower-r2-raw ba73e9c824f8d485baf766749cb7808a0138c4edd6541b84c24c0fcfdb2ace74
20260714-183240-baseline-compact-r1-raw 52f5476c7dde7b9fafcda8e0b8e577acaac85453f17bced1eca5ebf75feedddc
20260714-183509-baseline-compact-r1-same-prompt-direct 8544478f2940cd9aecb6d7884fbff933977e22f69944fb835b964a16b8f3733e
20260714-183711-baseline-compact-r1-harness-full e7a8f73b4bf5fda5d399ea6c42b41da41a44384ad14eeb6a6c41c793983ba567
20260714-184023-baseline-compact-r2-harness-full 54f2cba199e3a6d6f3616fe6bff5fd0a2b9ecc5b1629d76156eb6b6b5224f2cc
20260714-184319-baseline-compact-r2-same-prompt-direct e29497ed4e3e209de58b9d1807ac99d99d1afeef84bfbe393b9ad04fbcfafb54
20260714-184510-baseline-compact-r2-raw d7935b70f090ef151e3caecb6636e922faf7f749ddfd7702182d028f4a3645d2
20260714-184748-baseline-practical-r1-raw 4fa2e73180cb26cecadbe55eb859cb35c2cd9e2d4ec9f11af409c45f2bbf1f09
20260714-184948-baseline-practical-r1-same-prompt-direct 29207478074489b0eeb7ae05f2f974242b2e71cea3455ad6ca52bdb3c3083935
20260714-185153-baseline-practical-r1-harness-full d744c3c67cbcb2337e6dc5baffd95dd1445622b481128e93e2314663d29af0f1
20260714-185409-baseline-practical-r2-harness-full 9c57ca561dd06e651aa96c79d915fd07c00f71cd302ffc51f0c89c24519a48ad
20260714-185616-baseline-practical-r2-same-prompt-direct aefc09be5fb9ab57c9f25258a563a5682522e81a7d5863595f885ab2d3808016
20260714-185811-baseline-practical-r2-raw 3587e1561986aa8da9b99912ec6405dc54ac832f105fa7ac921795edd2e141e4
20260714-190045-baseline-upper-r1-raw d0ed37f4b53940a9a7fcdf9571ecd2aca9137a83622301731cfa8931554546f1
20260714-190256-baseline-upper-r1-same-prompt-direct cadc65f23f47041fcc246a6eacef72987505775111de437b6772bd2b192b322d
20260714-190435-baseline-upper-r1-harness-full eb7e40058629a36a9346ebaadd25a5c906f7ce5c123f4cf4e7d0a2250b52ed54
20260714-195036-baseline-upper-r2-harness-full 22863ba8deb877d92ebce6b08c88a0d5a4b3297ec1f11990539565fbe6f8ceb3
20260714-195320-baseline-upper-r2-same-prompt-direct 5ee86b1f503673be0770c07e1284f85f16d2a4f1cf661494de00674475613bb5
20260714-195458-baseline-upper-r2-raw df09a88fad36fbbf7aa473eeb27c1f45ba950d32a6f32006ba952dcaa899a127
```
