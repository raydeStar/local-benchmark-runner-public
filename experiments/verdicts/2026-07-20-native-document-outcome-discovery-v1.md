# Native Document Outcome Discovery V1

## Verdict

**Completed with no open actionable cluster. No oracle or product candidate is
authorized.**

The one frozen unchanged-harness invocation scored `6/12` strict and `10/12`
valid. No predeclared four-item category contained at least three aligned valid
failures, so the experiment stops at discovery.

## Frozen contract

- Primary lane: harness capability diagnostic
- Product baseline: `5e9447eaaa1eb834853b981299d55582b16fa529`
- Evaluator execution: `ff559358eda986cbebc6876db601ab0cbe13cbe6`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`
- Context: `8192`; temperature: `0`; output cap: `512`
- Loaded instance: parallel `1`, flash attention enabled
- Suite: `native-document-outcome-discovery-dev-12-v1`
- Planned and executed case evaluations: `12`
- Formats: four newly authored PDF, four DOCX, and four XLSX fixtures
- Network: local only; Docker: not required
- Public sources: taxonomy only; no benchmark documents, prompts, answers, or
  scorers were copied or downloaded

Before inference, the generated fixtures passed all 12 checks through the real
production `PdfPig` and OpenXML readers. That disposable smoke test was removed
and never entered product history. Both repositories were clean at execution.

The exact run command was:

```powershell
.\.venv\Scripts\benchrun.exe eval run `
  --config runs\native-document-outcome-discovery-v1.yml `
  --suite native-document-outcome-discovery-dev-12-v1 `
  --provider lfm-1.2b-local `
  --label native-document-outcome-discovery-v1-r1 `
  --mode harness_full `
  --max-case-evals 12
```

The evaluator orchestration completed with exit code `0`. The captured harness
run records exit code `1`, which denotes the expected benchmark-threshold miss,
not a runtime failure.

## Results

| Category | Strict | Valid | Answer-blind disposition |
| --- | ---: | ---: | --- |
| Native field extraction | 3/4 | 4/4 | One adjacent-column interpretation miss |
| Native row selection | 2/4 | 4/4 | One answer-entity omission and one missing read |
| Native table aggregation | 1/4 | 2/4 | Two invalid path mutations and one counting miss |
| **Overall** | **6/12** | **10/12** | **Stop without oracle or product code** |

| Format | Strict | Valid | Note |
| --- | ---: | ---: | --- |
| PDF | 2/4 | 4/4 | One response named the date, one count was wrong |
| DOCX | 3/4 | 4/4 | One turn failed to call the reader |
| XLSX | 1/4 | 2/4 | Two path mutations plus one adjacent-column miss |

The XLSX score is notable but does not pass the frozen category gate. Format was
recorded as a balance dimension, not declared as an oracle trigger, and its
three misses do not share one valid causal layer. Reinterpreting the gate after
seeing the result would be moving the goalposts.

Resource totals:

- Wall time: `83.035 s`
- Model calls: `35`
- `file_read` calls: `11`, with `9` successful evidence returns
- Tokens: `33,577`
- First-token p50/p95: `589/1,424 ms`
- End-to-end p50/p95: `5,128/11,700 ms`
- Peak VRAM: `3,074 MB`
- Runtime errors: `0`

## Failure attribution

Content review occurred only after the frozen answer-blind aggregate failed its
gate. The six misses were:

1. A successful XLSX read followed by selecting the adjacent team column rather
   than the requested cost center.
2. A successful PDF read followed by returning the earliest date but omitting
   the requested shipment label.
3. A DOCX row-selection request that did not call `file_read`.
4. Two XLSX aggregation requests that mutated `documents/` to a different path
   and received access-denied results.
5. A successful PDF read followed by counting five `ready` rows instead of four.

This is useful boundary evidence, but it is not a coherent new mechanism. Path
binding, tool commitment, and literal response-contract families already have
closed or rejected evidence in the campaign. The single semantic count and
adjacent-column misses do not justify a new product branch.

## Integrity and artifacts

- Immutable run: `runs/20260721-041123-native-document-outcome-discovery-v1-r1-harness-full/run.json`
- Run SHA-256: `55eef5aafe8e375e7fc3701ea78765fc997180e0689089e4e6ab3c4dae58d990`
- Answer-blind JSON: `reports/native-document-outcome-discovery-v1-r1.json`
- Answer-blind JSON SHA-256: `bfa7b95fff20e9f48f09f6fe62002bc9144d0cc7be0deea216be1ee54633ecde`
- Answer-blind Markdown SHA-256: `b59876758eac32e1093e94d11c8471499454125ca4370293a78caac75ee73f27`

Expected answers and fixture bytes remain outside production assemblies. The
public selection manifest contains only task metadata and hashes. No stronger
model, web search, repeat, validation, oracle, or product candidate ran.

## Next action

Land the reusable binary-fixture evaluator support and this consumed diagnostic
evidence. Do not tune another XLSX prompt, path classifier, or response renderer
against this suite. Select a fresh, under-sampled outcome seam only if its
failure mechanism is materially different from the closed families.
