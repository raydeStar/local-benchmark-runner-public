# Semantic Wiki Write Selection Validation v5

## Verdict

**Inconclusive and retained; not promoted.**

The frozen integrated candidate reproduced a 9/12 development result exactly,
but scored 7/12 on a new semantic-mutation validation slice. The frozen semantic
target parent scored 8/12 and unchanged production scored 4/12. This fails the
predeclared accuracy gate while passing validity, integrity, and resource gates.

The branch remains available under the user's step-two retention rule. It must
not be merged or tuned against the now-consumed validation slice.

## Frozen inputs

- Production baseline: `010a1a5db4c8a4096dbde85d9b27c05442a474a5`
- Semantic target parent: `78e6a47c69793720337f05684d6d45b433b1b79c`
- Integrated candidate: `628b0d40382e76a39fde1dda6ed242172f461878`
- Model: `lfm2.5-8b-a1b`, Q4_K_M, temperature 0, context 8192
- Public slice hash: `cd1f8b8ebff0858bf86d29a0c72055a0ae7fd320c44e451457daecccb6014d51`
- Suite: `everyday_state_validation_12_v3`

The unchanged arm used the legacy Wiki tool contracts available on production
master. The semantic and integrated arms used the by-name contracts introduced
by their frozen product parent. Public prompts, scorer contracts, expected final
states, provider settings, and suite identity were structurally identical.

## Results

| Arm | Correct | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged | 4/12 | 12/12 | 3145 | 7049.05 | 46 | 93713 | 6911 |
| Semantic target | 8/12 | 12/12 | 3818 | 6181.25 | 48 | 88954 | 6911 |
| Integrated selector | 7/12 | 12/12 | 3809.5 | 6012.65 | 47 | 78502 | 6911 |

Paired against the semantic parent, the integrated selector recorded one win,
two losses, and nine unchanged outcomes. Against unchanged production it
recorded five wins, two losses, and five unchanged outcomes.

## Public-trace diagnosis

The selector's one paired win was a polite root-creation request. The two paired
losses were preservation patches. In one, forcing the patch contract caused the
model to omit a numeric suffix from the root name instead of discovering the
existing root first. In the other, the model returned a clarification rather
than the forced call. The semantic parent successfully used discovery before
patching both pages.

This is generalized evidence that first-call forcing has different risk by
operation: root creation has no existing entity to resolve, while page mutation
benefits from state discovery. It supports a separately predeclared root-only
mechanism; it does not justify modifying this candidate and rerunning the same
holdout.

## Artifacts

- `runs/20260715-131408-semantic-wiki-write-selection-validation-v5-unchanged-r1-harness-full`
- `runs/20260715-131523-semantic-wiki-write-selection-validation-v5-semantic-r1-harness-full`
- `runs/20260715-131627-semantic-wiki-write-selection-validation-v5-candidate-r1-harness-full`

The initial unchanged invocation stopped at tool-manifest preflight and made no
model call. It was corrected transparently before the three recorded arms and
does not count as a benchmark failure.
