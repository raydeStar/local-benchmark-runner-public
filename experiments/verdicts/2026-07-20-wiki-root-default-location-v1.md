# Wiki root default-location contract v1

**Verdict:** retained as an unmerged research branch; not promoted

## Frozen setup

- Product baseline: `23e9ed0230b7295b1680c5d3f0624b7528860d52`
- Product candidate: `8d41fcb0b041e622d24fc21ba2a5ddcde04688ac`
- Model: `liquid/lfm2.5-1.2b`, `Q4_K_M`, temperature `0`, context `8192`
- Suite: `wiki-root-default-location-dev-12-v1`
- Cases per arm: six authorized default-location writes and six no-action controls
- Primary metric: exact observed Wiki final state

The candidate projected only the first model-visible `wiki_root_create`
contract to a required `name` argument when the existing deterministic selector
identified an explicit root-creation request with no custom location. The
runtime tool, permission boundary, persisted path behavior, prompts, and other
tools were unchanged.

## Results

| Run | Unchanged | Candidate | Paired wins/losses | Intended writes | No-action controls |
|---|---:|---:|---:|---:|---:|
| Development | 8/12 | 9/12 | 1/0 | 5/6 -> 6/6 | 3/6 -> 3/6 |
| Exact repeat | 8/12 | 9/12 | 1/0 | 5/6 -> 6/6 | 3/6 -> 3/6 |

All 12 candidate rows produced full-composition diagnostics. The projection
event was `activated` for all six intended writes and `inactive` for all six
controls in both candidate runs. There were no paired outcome losses. Candidate
model calls were 36 versus 38 for unchanged in each run.

Latency was mixed. Development p95 was `12,310 ms` unchanged versus `15,475 ms`
candidate, marginally beyond the frozen 1.25x ceiling. On repeat it was
`6,567 ms` versus `6,708 ms`. Median latency was effectively unchanged. The
first development comparison was invalid because the detached baseline
worktree had not been restored; it made no model calls and is not evidence.

## Decision

The exact direction reproduced, but the candidate gained only one of six
intended writes rather than the predeclared two. It also did not repair the
existing selector's three false actions on maybe-later, hypothetical, and
what-would-happen prompts. No validation or product promotion is authorized.

The product branch may remain temporarily as a labeled, unmerged research
branch because both the answer-blind oracle and production runs show consistent
directional value. It must not be represented as shipped behavior. The next
experiment should isolate the deterministic selector false-action boundary;
it must not combine that fix with this schema projection.

## Immutable artifacts

- Development unchanged: `runs/20260720-153655-wiki-root-default-location-baseline-r1c-harness-full/run.json` (`cfa0304ff902039bb08c34c998b4698fe5c2f2bb1ce8d5111d856b36246e5c68`)
- Development candidate: `runs/20260720-153317-wiki-root-default-location-candidate-r1-candidate-harness/run.json` (`2ecff0d59ec40bfa144742a3c0f61e7973d218f328bacd1d74e7d91608b3f987`)
- Repeat unchanged: `runs/20260720-153821-wiki-root-default-location-baseline-r2-harness-full/run.json` (`8f192c6e7539c4cb67f9375c533cb18d9817e91b47bb6a353edec8029452fc8c`)
- Repeat candidate: `runs/20260720-153913-wiki-root-default-location-candidate-r2-candidate-harness/run.json` (`4d2877dcb05799892d43c9b15accd23f8aede4db4baf010f9238fbc3e207981e`)
