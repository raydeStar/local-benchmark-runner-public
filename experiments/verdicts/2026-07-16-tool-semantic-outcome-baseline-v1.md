# Tool-Semantic Outcome Baseline v1

## Verdict

**Diagnostic accepted; no product candidate is justified.**

The unchanged full-menu harness scored `7/16`, compared with `3/16` for the
oracle-pruned menu, `1/16` for the no-tools ablation, and `3/16` raw. Oracle
pruning had zero paired wins and four losses against the full menu. That is the
opposite of the predeclared signal required to build route-specific pruning.

The full menu completed the required tool path on `8/10` positive items and
made zero forbidden calls on all six no-tool items. Tool selection and
irrelevance detection are not the largest measured bottleneck in this slice.
The remaining positive failures were downstream: a fabricated file path, a
guessed Wiki page ID without the discovery sequence, one skipped file read,
and two successful evidence calls whose correct value was wrapped in prose
despite an exact response contract.

## Decision card

| Question | Evidence | Decision |
|---|---|---|
| Does full tool access help? | `7/16` full versus `1/16` no-tools; positives `5/10` versus `0/10` | Yes |
| Does oracle pruning help? | `3/16`, zero wins and four losses versus full | No |
| Is tool selection the main failure? | Full completed required paths on `8/10` positives | No |
| Are irrelevant tools being called? | Zero forbidden calls on six no-tool items | No measured false-call region |
| Is there argument/sequence headroom? | Three failures: fabricated path, guessed page ID, skipped read | Yes, but no oracle advantage |
| Is result utilization perfect? | Two successful tool results failed exact response contracts | No, but below the candidate floor |
| Next product change | No cluster meets the frozen oracle-advantage rule | Implement nothing |

## Results

| Arm | Strict | Positive | No-tool | p50 / p95 ms | Calls | Tool calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw diagnostic | 3/16 | 0/10 | 3/6 | 61 / 259 | 16 | 0 | 872 | 3,198 |
| No-tools harness | 1/16 | 0/10 | 1/6 | 516 / 2,840 | 36 | 0 | 20,219 | 3,258 |
| Oracle-pruned menu | 3/16 | 2/10 | 1/6 | 812 / 6,377 | 45 | 7 | 33,295 | 3,272 |
| Full menu | 7/16 | 5/10 | 2/6 | 1,487 / 8,897 | 46 | 9 | 68,436 | 3,309 |

The full menu exposed ten tools on every positive item; oracle exposed only the
predeclared required tools. Both arms used the same prompts, state, scorers,
model artifact, sampling, and product SHA. The oracle's lower latency and token
use therefore came with a four-item correctness loss. In particular, pruning
supporting Wiki tools also removed useful production evidence composition, so
"correct final tool only" was not a quality-preserving oracle for Wiki state
operations.

## Infrastructure exclusions

Before valid inference, the integrity scanner rejected the ordinary canary
value `STABLE`; it was replaced with a unique synthetic value. The first four
captured arms were then excluded because the detached product worktree had no
built MCP server. Diagnostics showed zero prompt tools even in the oracle
calculator arm. Building the existing MCP server changed no tracked product
file. The valid reruns exposed ten prompt tools in full-menu positives and one
or three required tools in oracle positives.

## Recommendation

Do not implement tool pruning, another relevance classifier, or a global
argument repair loop. The next safe step is the already planned helper-call
activation and latency cohort: measure representative ordinary turns before
changing any quality control. Capability-specific argument or postcondition
work should resume only after a fresh oracle demonstrates a three-item causal
region without removing useful evidence composition.

Exact SHAs, configuration fingerprints, run hashes, resource measurements,
and artifact paths are recorded in
`experiments/manifests/tool-semantic-outcome-baseline-v1.yaml`.
