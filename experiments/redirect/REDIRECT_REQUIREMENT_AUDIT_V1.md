# Harness Redirect Requirement Audit V1

Verdict: **complete with no product behavior candidate or promotion.**

This audit maps the redirect brief to current, independently checkable evidence.
The fixed product model remained `liquid/lfm2.5-1.2b` Q4_K_M throughout the
scored redirect work. No stronger-model answer was credited to it.

| Requirement | Status | Evidence |
|---|---|---|
| Correct the thesis | Complete | `FROZEN_END_TO_END_BENCHMARK_V1.yaml` separates model capacity from harness capability and makes MMLU capacity-only. Product PR `#230` records the same boundary. |
| Inventory and retire prior work | Complete | `RESEARCH_RETIREMENT_MANIFEST.yaml` records preserve, rebaseline, archive, and remove dispositions. PR `#74` is closed. Retired branches and worktrees are removed. |
| Preserve raw evidence before deletion | Complete | `RETIREMENT_ARCHIVE_INDEX_V1.yaml` records 22 verified external directories and two verified Git bundles. Recursive counts, byte totals, bundle verification, and SHA-256 hashes were rechecked after transfer. |
| Freeze a trustworthy primary scorecard | Complete | The 32-item local-only development suite has explicit task-family counts, research-prior weights, deterministic v4 scorers, verified tool/final-state contracts, and a documented provisional-population limitation. It is consumed development evidence, not the 80% claim. |
| Establish current controls | Complete | Raw `9/32` and 26.75% weighted; same-prompt direct `6/32` and 15.50%; unchanged harness `9/32` and 24.75%. All were 32/32 valid and used the same model/configuration. |
| Measure a progressive oracle ceiling | Complete | `FAILURE_TAXONOMY_ORACLE_CEILING_V1.md` records counts, frozen family mass, recoverability, and disposition for route, compute, state, local evidence, failure generation, projection, and safety stages. |
| Limit product experiments | Complete | The scorer-blind capability-route oracle reached `13/32` twice. Its compact product-invariant form reached `11/32`, below the frozen `12/32` and `+3` gate. The structured failure-evidence oracle reached `0/3`. Zero product candidates were implemented. |
| Preserve product invariants | Complete | Product SHA `5d8b50a` remained unchanged during all scored runs. The only product deliveries were documentation PRs `#230` and `#231`, ending at `3580ad4`; no personality, memory, safety, permission, tool, streaming, or continuity behavior changed. |
| Remove dead experimental machinery | Complete | The closed literal-response evaluator implementation and tests were removed in evaluator PR `#78`. A product source scan found none of the retired `RouterV2`, `TurnPlan`, voting, literal-candidate, or disabled rejected feature symbols. Active test diagnostics and supported gatekeeper behavior were not misclassified as rejected code. |
| Consolidate the ledger | Complete | `REDIRECT_CAMPAIGN_VERDICT_V1.md`, the manifests, findings, archive index, product README, calibrated plan, current evidence, and experiment catalog distinguish model capacity, harness capability, evaluator-only ceilings, and shipped product behavior. |
| Verify release readiness | Complete | Product local release gate: 2,719 tests passed. Product PRs `#230` and `#231`, final post-merge `master` CI `29671632657`, its package smoke jobs, and the final synchronized `dev` CI recorded in the retirement manifest are green. Evaluator PR `#78` and post-merge CI `29670148793` are green; the final canonical Windows worktree passes 374 tests with one intentional skip. |

## Definition-of-done conclusion

- MMLU is no longer an active harness-optimization target.
- The clean fixed-model baseline and scorer contracts are explicit.
- The highest measured ceiling is capability-route selection, but it does not
  survive the compact product-invariant prompt strongly enough to justify a
  production router.
- Verified tool-failure metadata is not the missing mechanism for the observed
  recovery cluster.
- No dormant rejected product behavior remains, and no threshold was weakened.
- The next experiment must use a fresh predeclared evidence-to-outcome cluster
  with independently verifiable success; it must not retune this consumed
  routing slice.
