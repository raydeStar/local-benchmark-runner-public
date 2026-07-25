# General Capability Headroom v1 — selective evidence selected

## Verdict

**Promote the frozen battery as evaluation infrastructure. Select a new,
separately predeclared selective-evidence experiment. Reject forced calculator
routing. Do not change production in this branch.**

The same 8B model used relevant supplied evidence reliably enough to clear the
headroom gate in both raw and production-equivalent paths. Calculator forcing
did the opposite: it increased calls and tokens while converting no baseline
misses.

## Frozen environment

- Product baseline: `3b44c1b92c7be4d97d2f36806cb1289eb2ee6bcd`
- Evaluator baseline: `cc36917f85ef11e7afc17542b5371386d27113ec`
- Model: `lfm2.5-8b-a1b`, Q4_K_M
- LM Studio: context 8192, parallel 1, temperature 0
- Output budget: 2048 tokens
- GPU: NVIDIA GeForce RTX 4090, 24,564 MiB
- Suite: `general-capability-dev-50-v1`
- Suite fingerprint:
  `22164d16d3206462351a60799c64f70e536fad022336123027c7400dda9cae82`

Each invocation completed in less than ten minutes. Raw took about 136 seconds,
same-prompt direct 149 seconds, and full harness 237 seconds. Harness exit code
1 records strict task failures; all 50 cases were captured and no case had a
runtime error.

## Four-arm attribution baseline

| Arm | Strict | Valid | Calls | Tokens | p50 | p95 | Peak VRAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw | 37/50 | 47/50 | 50 | 44,512 | 1,714 ms | 7,443 ms | 7,040 MB |
| Same-prompt direct | 34/50 | 48/50 | 50 | 98,984 | 1,832 ms | 6,896 ms | 7,157 MB |
| Unchanged harness | 36/50 | 47/50 | 96 | 110,278 | 3,086 ms | 11,409 ms | 7,211 MB |

| Category | Raw | Same-prompt direct | Harness |
| --- | ---: | ---: | ---: |
| MMLU-Pro | 5/10 | 4/10 | 5/10 |
| GSM1k | 8/10 | 9/10 | 8/10 |
| ARC-Challenge | 10/10 | 10/10 | 10/10 |
| DROP | 6/10 | 3/10 | 5/10 |
| IFEval | 8/10 | 8/10 | 8/10 |

Raw and unchanged-harness category scores reproduced exactly. Harness versus
raw produced one paired win, two losses, and 47 unchanged items. Same-prompt
direct versus raw produced two wins and five losses. The baseline therefore
does not support a general routing or prompt-expansion candidate.

## Diagnostic oracles

### Supplied evidence — passed and reproduced

The normal DROP prompt supplies the benchmark source passage. The diagnostic
ablation removes only that passage while retaining the question and scorer.

| Path | With passage | Question only | Paired wins/losses | Repeat |
| --- | ---: | ---: | ---: | ---: |
| Raw | 6/10 | 0/10 | 6 / 0 | 6/10 vs 0/10 |
| Unchanged harness | 5/10 | 0/10 | 5 / 0 | 5/10 vs 0/10 |

All question-only observations were valid. The evidence effect exceeded the
predeclared three-net-win gate, had no paired loss, and reproduced exactly.
This establishes model headroom for a selective retrieval experiment. It does
not prove that the current retriever can find equally useful evidence.

### Forced calculator — rejected

The calculator oracle required an actual calculator call. It scored 3/10 versus
raw GSM1k at 8/10, with zero paired wins, five paired losses, and five unchanged
items. Nine cases called the calculator; one case made two calls. The failures
showed that tool availability does not fix incorrect translation from a word
problem into an expression.

| Arm | Strict | Valid | Model calls | Tool calls | Tokens | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw GSM1k | 8/10 | 10/10 | 10 | 0 | 7,977 | 4,096 ms |
| Calculator oracle | 3/10 | 9/10 | 29 | 10 | 37,023 | 8,032 ms |

No calculator product candidate is authorized from this evidence.

## Integrity

- Dataset revisions and the 50 public inputs were frozen before model runs.
- The tracked selection manifest contains IDs and public prompt hashes, not
  expected answers.
- Answer-bearing generated YAML and raw outputs remain ignored under `runs/`.
- Production integrity and tool-manifest scans passed for all three suites.
- Production code received no suite IDs, expected answers, scoring predicates,
  dataset categories, or benchmark-aware routing.
- Existing MMLU validation and confirmation holdouts were not consumed.
- The product repository was not changed.

## Next experiment

Create a new `codex/experiment-selective-evidence` product branch and a new
manifest. Test one-shot retrieval only when deterministic signals show that the
request needs external or supplied evidence. Include:

1. unchanged harness and raw/same-prompt controls;
2. a gold-evidence upper bound;
3. actual retrieval;
4. irrelevant-evidence and unknown-answer negative controls;
5. a no-retrieval path for ordinary conversation;
6. strict accuracy, paired outcomes, evidence-use rate, calls, tokens, p50/p95,
   first-token latency, and VRAM.

The next candidate must prove that retrieval quality approaches the gold-
evidence headroom without becoming always-on. This verdict selects that
hypothesis; it does not promote retrieval behavior into production.
