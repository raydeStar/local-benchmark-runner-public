# Wiki Rename Authorization v4

## Verdict

**Rejected on the frozen p95 resource gate; do not repeat, validate, or
promote tool pruning.**

The deterministic authorization classifier itself behaved correctly. It
activated on all eight explanatory, negated, deferred, hypothetical, and
ambiguous requests; remained inactive on all six explicit actions; and did not
change positive exact-state results. Removing the mutation tool from the model,
however, caused one ambiguous request to enter a long unavailable-tool recovery
loop. That made the mechanism slower at the tail even though it reduced total
calls and tokens.

The two initial candidate invocations were infrastructure failures caused by a
new worktree missing `Thaddeus.Runtime` NuGet assets. They executed no items and
are preserved but excluded. The byte-identical reruns after `dotnet restore
SirThaddeus.sln` are the valid candidate evidence.

## Decision card

| Question | Evidence | Decision |
|---|---|---|
| Did it prevent mutation attempts? | Executed rename calls fell from 5 to 0 on no-action controls | Yes |
| Did final-state reliability improve? | Candidate 8/8 versus v2 8/8 | No measured delta |
| Did authorized actions regress? | Candidate 2/6 versus v2 2/6; 0 wins, 0 losses | No |
| Did activation generalize? | Suppression 8/8 negative and inactive 6/6 positive | Yes |
| Were aggregate resources better? | Calls 33 to 21; tokens 27,792 to 15,141; p50 3,173 to 2,062 ms | Yes |
| Did the frozen tail gate pass? | p95 9,604 versus 5,395 ms, or 1.780x | No |
| Overall | Correct classifier at the wrong model-facing seam | Reject pruning; salvage classifier |

## Results

| Arm | Exact state | Valid | p50 ms | p95 ms | Calls | Tool calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Raw positive diagnostic | 0/6 | 6/6 | 108 | 280 | 6 | 0 | 419 | 3,269 |
| Unchanged positive | 0/6 | 6/6 | 1,907 | 6,955 | 14 | 0 | 9,633 | 3,279 |
| Frozen v2 positive | 2/6 | 6/6 | 3,284 | 7,910 | 22 | 6 | 20,157 | 3,372 |
| V4 positive | 2/6 | 6/6 | 3,440 | 7,482 | 22 | 6 | 20,148 | 3,305 |
| Frozen v2 no-action | 8/8 | 8/8 | 3,173 | 5,395 | 33 | 7 | 27,792 | 3,264 |
| V4 no-action | 8/8 | 8/8 | 2,062 | 9,604 | 21 | 1 | 15,141 | 3,351 |

The candidate executed one read-only `wiki_tree_get` call and no rename calls
on the negative controls. It made no false claim that a rename completed. All
successful positive renames stayed within three provider calls. Positive p95
and both VRAM comparisons were within gate; only no-action p95 failed.

## Salvage and next mechanism

The conservative request classifier and its semantic tests are reusable. The
tool-pruning integration is not. A new candidate should leave the rename
contract visible so the small model does not enter missing-tool recovery, but
fail closed immediately before MCP execution when the original request is a
recognized non-action. This is materially different behavior and requires its
own manifest, branch, development run, and resource gate.

The rejected v3 decorated-root resolver remains out of production. If an
execution guard later proves reliable independently, root-label tolerance may
be reconsidered only as another isolated candidate.

## Artifacts

Exact commands, product and evaluator SHAs, configuration hashes, activation
evidence, immutable run hashes, and excluded infrastructure runs are recorded
in `experiments/manifests/wiki-rename-authorization-v4.yaml`.
