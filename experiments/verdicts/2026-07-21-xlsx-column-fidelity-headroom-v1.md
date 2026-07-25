# XLSX column-fidelity headroom v1

**Verdict: rejected before the conditional oracle arm.**

## Claim and gate

This harness-capability diagnostic asked whether omitted middle cells in real
XLSX rows create an outcome-relevant representation failure. Open XML identifies
cells by references such as `A1` and permits a requested cell to be absent; the
current production reader enumerates only present `Cell` elements and joins them
without using those references. The fresh suite therefore contained six sparse
workbooks with physically absent middle cells and four dense controls.

The predeclared baseline gate required at least three valid sparse strict
failures after a **successful** `file_read` whose returned text had lost a cell
position. Only then could the coordinate-faithful gold-evidence arm run.

## Frozen configuration

- Product baseline: `974f1b038000f574f99ccb57750a5d3b783552f6`
- Evaluator pre-run SHA: `b0e96a835f13efc576df17b5bf60273a154d4826`
- Evaluator branch: `codex/xlsx-column-fidelity-headroom-v1`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`
- Runtime: LM Studio, context `8192`, parallel `1`, temperature `0`
- Suite fingerprint: `bb93e9d5222c7a255bb9614ea640072d735640255fa9a549e18291ae5e4a2ec2`
- Generated config hash: `f4b63cd172eac5a260a27d037e6d6a0f9886a2222ec1ce093cf2965de0800a32`
- Planned evaluations: 10 unchanged plus 10 conditional gold; only the 10
  unchanged cases ran

The full evaluator test suite passed before model calls. Both repositories were
clean and the dry run reported exactly ten case evaluations.

## Command

```powershell
.\.venv\Scripts\benchrun.exe eval run `
  --config runs\generated-configs\xlsx-column-fidelity-headroom-v1.yml `
  --suite xlsx-column-fidelity-baseline-dev-10-v1 `
  --provider lfm-1.2b-local `
  --label xlsx-column-fidelity-baseline-r1 `
  --mode harness_full `
  --max-items 10
```

## Result

| Measure | Result |
| --- | ---: |
| Strict | `0/10` |
| Valid | `7/10` |
| Sparse strict / valid | `0/6` / `3/6` |
| Dense strict / valid | `0/4` / `4/4` |
| Successful `file_read` results | `0/10` |
| Tool calls | `1` |
| Model calls | `24` |
| Input / output tokens | `15,253` / `1,122` |
| First-token p50 / p95 | `362.0` / `411.6 ms` |
| End-to-end p50 / p95 | `4,814.5` / `7,111.8 ms` |
| Peak VRAM | `3,047 MiB` |
| Recorded run time | `61.758 s` |

The one tool attempt changed the requested filename and returned an access
denial. The other nine cases did not call the sole exposed tool. Sanitized
diagnostics confirmed full production composition and a one-tool prompt on the
sampled cases, so this was not a missing-tool-manifest or incomplete-composition
artifact.

Artifact:
`runs/20260721-061932-xlsx-column-fidelity-baseline-r1-harness-full/run.json`

SHA-256:
`473df0c890b0aeb634adeae135c65caf4785b3377179123fdbb38140516b6e9e`

## Decision

The baseline eligibility gate failed with zero successful reads, so the run did
not expose model-visible XLSX text and could not test coordinate fidelity. The
conditional gold arm was not run. No product branch was created.

Static inspection still identifies a legitimate format-fidelity defect, but
fixing it from this artifact would be premature: the tested model never reached
that layer. Do not force the tool, tune these consumed prompts, or convert the
low aggregate score into a spreadsheet-agent proposal. Revisit column-faithful
rendering only after fresh ordinary outcomes establish successful XLSX reads and
at least three aligned downstream misses.

Research basis:

- [Microsoft Open XML cell-value retrieval](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/how-to-retrieve-the-values-of-cells-in-a-spreadsheet)
- [SpreadsheetBench 2](https://arxiv.org/abs/2606.29955)
- [Spreadsheet-RL](https://arxiv.org/abs/2605.22642)
