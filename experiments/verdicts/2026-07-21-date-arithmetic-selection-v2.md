# Date-arithmetic deterministic selection v2

**Verdict: stopped at the fresh tool-only prerequisite; no selector was implemented.**

## Frozen setup

- Current product baseline: `2aa24bd78955d889dfa10cce374133ab3269722e`
- Behavior baseline: `41ac1abd8e036a19c814ed92365973fdd5c97eb0`
- Fixed tool-only prerequisite: `6db78ae3d7f7af8e825f93f19e27fd180b283f09`
- Evaluator predeclaration: `e8f3f060da5359a14c6ae03728fe963f7d7bbf8a`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, context `8192`, temperature `0`, parallel `1`
- Fresh slice: eight disjoint positives across four date-operation families and
  six malformed, missing-input, hypothetical, negated, date-mention, and
  unsupported-natural-language controls
- Docker/network/stronger model/judge: none

## Results

| Arm | Positive strict | Control strict | Valid | Tool selection | Calls | Tokens | p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw minimal | `0/8` | n/a | `8/8` | n/a | `8` | `523` | `44 / 199 ms` |
| Unchanged Thaddeus | `0/8` | n/a | `8/8` | n/a | `16` | `10,502` | `250 / 8,649 ms` |
| Date tool only v1 | `3/8` | `3/6` | `14/14` | `6/8` positives | `35` | `32,533` | `612 / 6,610 ms` |
| Deterministic selection v2 | not run | not run | not run | not implemented | n/a | n/a | n/a |

One initial unchanged-harness attempt made zero model calls because a fresh Git
worktree lacked restored `Thaddeus.Runtime` assets. It is an infrastructure
failure, not a behavioral observation. After `dotnet restore`, the recovery arm
completed with clean provenance and full validity.

## Causal stop decision

The tool-only prerequisite already selected `date_calculate` on six of eight
positives. It correctly completed calendar-span counting, weekday counting, and
offset-aware elapsed hours. The two omitted calls were the only failures a
first-tool selector directly targeted.

The other three positive misses were not selection failures:

- a forward offset used `days_between` with an invented end date;
- a backward offset used `days_between` with identical dates and an ignored
  amount;
- a recurrence used `days_between`, omitted its required end date, and failed.

Thus a selection-only candidate could add at most two causally attributable
outcomes on this slice, below the predeclared gain of three over tool-only. It
also could not repair the three exact-response control misses, none of which
made a forbidden tool call. Writing the selector would have spent a fourth arm
on a mechanism that could not meet its own gate.

## Interpretation and next seam

This strengthens the v1 conclusion without promoting code. Tool discoverability
is inconsistent across slices (`2/8` in v1, `6/8` here), and is not the dominant
fresh bottleneck. The new repeated cluster is semantic operation and argument
binding: three valid turns selected the capability but constructed the wrong
typed call.

A future experiment may test a deterministic typed-argument oracle for explicit
ISO-date requests, one mechanism at a time, on another disjoint slice. It must
not combine first-tool selection, argument rewriting, and final-response
projection, and it must remain independent of task IDs, expected answers, exact
model identity, and benchmark labels.

## Artifacts

- Raw: `runs/20260721-080917-date-arithmetic-selection-v2-raw-r1-raw/run.json`
  (`97ce9363692b09ac0cba5b8a3f44b676df998d2f9fa16059056e51d65c0a1b9a`)
- Unchanged recovery: `runs/20260721-081042-date-arithmetic-selection-v2-unchanged-r1-recovery-harness-full/run.json`
  (`820fcbe7b289583effae04485ed6ec959ec2ce0bccd6abdf0e3e838fc7804a0f`)
- Tool-only: `runs/20260721-081204-date-arithmetic-selection-v2-tool-only-r1-harness-full/run.json`
  (`de125f3629424cb5a34210a24aa62b86c077e3818984ed7e6aca54de5bfec9f0`)
- Tool-only answer-blind report: `runs/reports/date-arithmetic-selection-v2-tool-only-r1.json`
  (`5034fde439a7e03bb839ce86af11a49b981ba2c2258da9fdc9db479e2830bb62`)

Raw artifacts remain ignored. The tracked public selection contains opaque IDs,
taxonomy, and prompt hashes but no expected answers or scoring predicates.
