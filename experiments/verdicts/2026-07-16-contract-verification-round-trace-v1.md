# Contract-verification round trace V1 verdict

**Verdict: diagnostic confirmed non-activation.**

Baseline product SHA: `633dbca11b17e05a3ada1ba28e62fff7df8a6aad`  
Final diagnostic product SHA: `68afd66540c565c7e541a206505ca647f545395e`  
Evaluator SHA before the final run: `afccd137db922ccb82ec99d02dba5861d12137ad`

Model and configuration:

- `liquid/lfm2.5-1.2b`, Q4_K_M
- temperature 0, context 8192, output budget 2048
- `tool-integrated-contract-verification-dev-10-v1`
- `harness_full`, hybrid v2 production-equivalent route

Final command:

```powershell
$env:ST_ROUTING_LATENCY_TRACE='1'
eval-harness eval run `
  --config runs\contract-triggered-verification-v1\lfm-1.2b-candidate.yml `
  --suite tool-integrated-contract-verification-dev-10-v1 `
  --provider local-primary `
  --label contract-verification-round-trace-v1-lfm12-r6 `
  --mode harness_full `
  --runs-dir runs
```

Final immutable artifact:

- `runs/20260716-144800-contract-verification-round-trace-v1-lfm12-r6-harness-full/run.json`
- SHA-256 `08f9e67f832ca19e7f1187b59960fc251c00069992bf6a29c308e5e06486a2fb`

## Finding

The run reproduced 5/10 strict correctness, 10/10 validity, 20 total model
calls, 21,058 tokens, and zero visible tools. The ten scored ToolLoop traces
contained exactly ten initial generations and no verification generations.

Every scored case reported:

- strict numeric contract: true
- Python advertised: true
- arithmetic signal: true
- explanation requested: false
- prior tool calls: one
- verification decision: not eligible

The extra ten model calls were completion-validation helper calls. They passed
all ten drafts, requested no repairs, and had p95 duration of 218 ms. The
ToolLoop itself dominated product latency at p95 3,797 ms. Product-pipeline p95
was 4,029 ms; the evaluator's 35,227 ms p95 included runtime/harness startup.

## Integrity and cleanup

Telemetry was opt-in and recorded only phases, normalized finish reasons,
counts, booleans, token usage, and durations. Tests proved prompt, output,
reasoning, tool-argument, and tool-result content were absent. The diagnostic
product code is disposable and must not be merged.

The scorer-answer exposure described in the corrected V1 verdict occurred only
after the first diagnostic commit. It was recorded in the manifest and no
behavior was optimized afterward.
