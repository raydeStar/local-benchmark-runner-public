# Native model-load current-baseline eligibility v2

**Verdict: rejected before product implementation. Do not rebase the retained
native lifecycle candidate onto current master.**

This evaluator-only diagnostic ran the identical current product SHA twice on
one continuously loaded, provider-verified 16,384-token LFM 1.2B instance. It
asked whether the product behavior that blocked v1 had become stable enough to
justify rebasing the large lifecycle implementation.

| Arm | Completed | Public contracts | Permission prompts | Provider calls | p95 | Peak GPU |
|---|---:|---:|---:|---:|---:|---:|
| Current master R1 | 3/3 | 2/3 | 1 | 13 | 2,990.962 ms | 4,028 MiB |
| Current master R2 | 3/3 | 2/3 | 1 | 13 | 2,696.251 ms | 4,028 MiB |

Both runs avoided context overflow, observed the exact 16,384-token provider
configuration, and stayed well inside the stability resource bounds. Both also
made the same irrelevant `memory_store_facts` request during a read-only empty-
memory turn, causing a production permission prompt. The evaluator denied it;
the final empty-memory response remained correct.

That repeatability makes the decision clearer, not closer: loading the intended
context reliably would expose a permission regression already known from v1.
The separately tested prepermission no-op guard made the model choose worse
write attempts and was rejected, so it cannot be silently combined with v2.

No product branch was created, no product code changed, and the unconsumed
lifecycle validation set remains untouched. The sole original 8,192-token
instance was restored with every native configuration field matching.

Artifact:
`runs/native-model-load-current-baseline-eligibility-v2/development/report.json`
(`2ad03370edbfd97438e0eeb558d469f2181e31e471b5dc348ffba8d3dbc6edb2`)

Product: `5898a0bfdafa5ff8605d30a1201d47301bc78d92`  
Evaluator: `366c2c617d9fc2f568a276815992167b3a262ea7`

Command:

```powershell
.\scripts\run_prepermission_noop_campaign.ps1 -BaselineProductRoot C:\Users\example\Source\Repos\sir-thaddeus -CandidateProductRoot C:\Users\example\Source\Repos\sir-thaddeus -BaselineProductSha 5898a0bfdafa5ff8605d30a1201d47301bc78d92 -CandidateProductSha 5898a0bfdafa5ff8605d30a1201d47301bc78d92 -Phase development -CampaignId native-model-load-current-baseline-eligibility-v2 -DevelopmentCaseSet development
```
