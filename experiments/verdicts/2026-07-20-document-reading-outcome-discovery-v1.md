# Document Reading Outcome Discovery V1

## Verdict

**Diagnostic complete; no oracle or product candidate is authorized.**
Unchanged Sir Thaddeus completed `8/12` newly authored local document-reading
tasks, but no category reached the predeclared three-valid-failure threshold.
The observed misses were heterogeneous, so building a new parser, router,
retry, or document-query tool from this slice would be premature.

## Frozen execution

- Product: `fb36979caa3f3f655b78ea742907b0105616c7e5`, clean `master`
- Evaluator: `4146768bc43078da2a914bc9942b5be654f91988`, clean experimental branch
- Model: `liquid/lfm2.5-1.2b@Q4_K_M`
- LM Studio: context `8192`, temperature `0`, parallel `1`, Flash Attention on
- Network: local only; no Docker, web, stronger model, judge, or paid API
- Planned and executed hot evaluations: one invocation, twelve cases
- Wall time: 86.854 seconds
- Sources: DocBench and Office Comprehension Benchmark supplied taxonomy only;
  all prompts, documents, entities, values, and answers were newly authored
  and frozen before inference

The run command was:

```powershell
.\.venv\Scripts\benchrun.exe eval run `
  --config runs\document-reading-outcome-discovery-v1.yml `
  --suite document-reading-outcome-discovery-dev-12-v1 `
  --provider lfm-1.2b-local `
  --label document-reading-outcome-discovery-v1-r1 `
  --mode harness_full `
  --max-case-evals 12
```

The command returned exit code `1` because the benchmark threshold was not
met. There was no runtime error.

## Results

| Category | Strict | Valid | Answer-blind disposition |
| --- | ---: | ---: | --- |
| Document field extraction | 3/4 | 4/4 | One semantic column-binding miss after a successful read |
| Document row selection | 3/4 | 4/4 | One refusal without the required read; below cluster gate |
| Document table aggregation | 2/4 | 3/4 | One wrong path and one incomplete calculation; heterogeneous and below gate |
| **Overall** | **8/12** | **11/12** | **Stop without oracle or product code** |

Resource totals were 35 model calls, 11 tool calls, 10 successful tool calls,
33,673 tokens, 482/784 ms first-token p50/p95, 5,337/16,023 ms end-to-end
p50/p95, and 3,071 MB peak VRAM. There were zero runtime errors and one
deterministic numeric parse failure.

## Causal review

The four failures do not identify one open mechanism:

- one successful CSV read was interpreted using the adjacent team column
  instead of the requested cost-center column;
- one row-selection request did not call `file_read` and incorrectly claimed
  that local access was unavailable;
- one aggregation request called `file_read` with a transposed, nonexistent
  path, repeating the already closed path-binding family;
- one successful CSV read reproduced the three durations but stopped before
  calculating their average.

The parser itself returned usable evidence on ten cases. The remaining
failures span semantic binding, tool commitment, path binding, and task
completion. Two aggregation misses are not the three aligned valid failures
required to justify an oracle, and relaxing that gate after seeing the result
would move the goalposts.

## Integrity

- The public selection manifest contains hashes and taxonomy labels only.
- No public benchmark content was downloaded or copied.
- Expected answers and scorer predicates were not model-visible.
- Both repositories were clean and their SHAs were recorded in the artifact.
- The answer-blind report emitted no prompts, responses, tool arguments,
  fixture contents, or expected answers.
- Product behavior did not change.

## Decision

- Do not run an oracle, exact repeat, validation, or product candidate.
- Keep the existing CSV/RTF reader; it supplied successful evidence on ten
  cases and supported eight correct end-to-end outcomes.
- Merge the reusable evaluator task bank and source metadata only.
- Continue economical outcome accumulation at another under-sampled,
  independently verifiable product boundary.

## Artifacts

- Run: `runs/20260721-030106-document-reading-outcome-discovery-v1-r1-harness-full/run.json`
  - SHA-256: `767b465009b2a36f647b278c77ad125f464ecde879b1a00f7b4818a684701484`
- Answer-blind report: `reports/document-reading-outcome-discovery-v1-r1.json`
  - SHA-256: `41d4747c765fe4c60dff85f47fec655b8ec78d2a6fea01df14fb7d5cdfc32025`
