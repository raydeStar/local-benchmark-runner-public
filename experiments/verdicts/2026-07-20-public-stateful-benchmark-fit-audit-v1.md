# Public Stateful Benchmark Fit Audit V1

## Verdict

**Use the public systems as task-taxonomy and verification-design references;
do not adopt one as Sir Thaddeus's next official benchmark.** None is currently
a clean, free, local, sub-ten-minute measure of the fixed-model harness.

This was a metadata and protocol audit. No task content was downloaded, no
gated terms were accepted, and no model call or product mutation occurred.
Pinned revisions and use boundaries are recorded in
`experiments/task-sources/public-task-source-registry-v2.yaml`.

## Fit assessment

| Source | Useful design signal | Why it is not the immediate scorecard |
| --- | --- | --- |
| [STATE-Bench](https://github.com/microsoft/STATE-Bench) | 450 stateful enterprise tasks, task-local databases, multi-turn procedures, deterministic final-state assertions, efficiency and reliability reporting | Official runs lock the simulator and judge to paid GPT-5.4 calls and require five runs per task. Its tasks are synthetic, so even an official score would not establish real-user prevalence. |
| [ToolSandbox](https://github.com/apple/ToolSandbox) | Stateful dependencies, canonicalization, insufficient information, distractor tools, and trajectory milestones | Its simulated world and tool schema are not Sir Thaddeus capabilities. Porting source scenarios would test an adapter and invite benchmark-shaped product code. |
| [AppWorld](https://github.com/StonyBrookNLP/appworld) | Programmatic final-state tests that permit multiple valid trajectories and detect collateral changes | It is oriented toward interactive coding over 457 APIs. Protected bundles carry redistribution restrictions and the environment is much heavier than a reject-first local slice. |
| [WorkArena](https://github.com/ServiceNow/WorkArena) | Routine knowledge-work actions and compositional enterprise workflows | Official execution requires gated ServiceNow instances plus BrowserGym. It would primarily measure browser-control integration that Sir Thaddeus does not currently expose. |
| [tau-bench](https://github.com/sierra-research/tau2-bench) | Policy-aware tool-agent-user interaction and stateful customer-service domains | Official trajectories require a user simulator, provider configuration, and strict upstream protocol. The benchmark is also actively revised, so results require an exact version pin. |

## Decision boundary

The next local discovery cohort may reuse only generalized archetypes:

- deterministic final-state and collateral-change checks;
- insufficient-information and safe non-action cases;
- canonicalization and distractor-capability cases;
- multi-source information synthesis;
- explicit cost, call, token, latency, and reliability accounting.

All prompts, entities, fixtures, and expected outcomes remain newly authored and
hash-frozen before inference. The resulting score is a synthetic
failure-discovery instrument, not a STATE-Bench, ToolSandbox, AppWorld,
WorkArena, tau-bench, or real-user-prevalence result.

## Revisit triggers

- Adopt an external benchmark only when Sir Thaddeus exposes a compatible
  capability surface and the official protocol can run locally without a paid
  evaluator dependency or hidden product mutation.
- Reconsider STATE-Bench first if its simulator/judge protocol gains a
  validated local option; its deterministic state assertions and enterprise
  task structure are the closest conceptual fit.
- Preserve the separate requirement for representative, consented human
  requests before making the eventual weighted 80-percent day-to-day claim.
