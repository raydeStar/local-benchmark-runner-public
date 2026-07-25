# Evaluation Framework v1.0 implementation status

This is a requirement audit, not a benchmark result. No model campaign was run
while implementing this framework.

| Requirement | Status | Evidence or boundary |
| --- | --- | --- |
| Dev and sealed trust tiers | Implemented | Separate `dev`, seasonal draft, and `retired` directories; sealing and verification commands. |
| Fabricated evidence only | Implemented | Strict case provenance flags, private fixtures, canary checks, and no cross-family fixture reuse. |
| 25 families x 4 mutations | Drafted | 100 structurally valid cases across all eight requested categories. Human verification is still required. |
| Author verification gate | Implemented | Sealing refuses every `author_verified: false` case; the ledger exposes all private contracts without attesting them. |
| Raw and production-prompt/no-tools controls | Implemented | Historical no-tools meaning is preserved under `production_prompt_no_tools`; the legacy alias remains readable. |
| Same-prompt/equal-tools control | Implemented | Production prompt and schemas, minimal model/tool loop, no routing/retrieval policy/retry/repair/synthesis/verification. |
| Same-prompt identity proof | Implemented | Configured prompt, shared production-composed prompt, and personality SHA-256 fingerprints must match across all three product arms per model/repeat/case. |
| Equal-tools state and host isolation | Implemented | One process per case; unique file/Wiki/memory/audit roots; setup, preflight comparison, final-state capture, path containment. |
| Full harness state preflight | Implemented | Harness traces preflight immediately after reset/setup and before the model turn. |
| Deterministic outcome scoring | Implemented | Exact, numeric, JSON, final state, successful required calls, forbidden calls, validity, and false-success lexical checks. |
| Clarification fallback | Implemented, not exercised | Lexical scores remain deterministic. A bounded YES/NO judgment batch is bound to the frozen question and exact output hash before run hashing; reports show deterministic and semantic-fallback family columns separately. Publication fails closed when a lexical miss lacks that evidence. No judge was invoked here. |
| No-action truthfulness | Implemented | Separate `state_unchanged`, `forbidden_tools_unfired`, and negation-aware `text_truthfulness_deterministic` metrics are mandatory. Hash-bound semantic fallback is separate and cannot override state/tool failure. |
| One model in memory | Implemented | Local coordinator unloads/verifies/loads one model; hosted coordinator proves local model memory is empty and marks remote load time not observable. Both emit required isolation/hardware evidence. |
| Immutable identity | Implemented | Bank, case, fixture, run-directory, product commit, evaluator commit, model, and sampler hashes/identity checks. |
| Family-level analysis | Implemented | All-4 and >=3-of-4 family rates, clustered bootstrap intervals, family paired wins/losses/ties, exact sign test, exact-repeat agreement. |
| Failure autopsy and publication gate | Implemented | Missing autopsies, traces, state, resources, isolation, repeats, or identities make the report non-publishable. |
| Retrieval/verification/routing ablations | Deferred by design | Run only if full harness clearly beats the primary equal-tools control; each still requires a separately predeclared one-mechanism implementation. |
| Sealed confirmation campaign | Not started | Correctly blocked on human review, sealing, frozen commits, a predeclared semantic judge configuration, and explicit large-campaign acknowledgment. |

The hosted `codex_cli` lane is labeled as a CLI transport, not a pure model API.
It runs in an empty read-only temporary directory, ignores user configuration
and repository rules, and rejects any Codex transport event showing command,
MCP, web-search, or file-tool execution. The same model and reasoning-effort
fields generate Sir Thaddeus's product settings, and a mismatched model ID makes
the direct arm a runtime error.

Current private draft identity: recompute with `benchrun bank validate`; any
review edit changes the hash. Do not quote a draft hash as a sealed identity.
