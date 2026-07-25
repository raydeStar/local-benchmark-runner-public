# Response-contract-aware search evidence framing v1

## Verdict

Rejected after the first valid development run. The candidate produced a real
strict gain, from 1/4 to 2/4, but it did not satisfy the frozen promotion gate.

## Frozen comparison

| Arm | Strict | Valid | Model calls | Web calls | Tokens | p50 | p95 | Peak VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Unchanged Thaddeus | 1/4 | 4/4 | 14 | 6 | 43,134 | 8,314 ms | 20,658.8 ms | 7,240 MB |
| Candidate | 2/4 | 4/4 | 16 | 8 | 56,860 | 10,240.5 ms | 25,429.45 ms | 7,248 MB |

Paired result: two wins, one loss, one unchanged.

The candidate recovered the Grand Egyptian Museum and 3I/ATLAS answers. It lost
the previously correct Leo XIV item under the frozen scorer because the candidate
used a narrow no-break space between the words. That output is semantically
correct, but the scorer was not changed after results were observed. Granting it
semantic credit would not rescue the candidate because model calls, web calls,
tokens, p50, and p95 all increased.

## Interpretation

Telling the small model to honor the user's response contract can help answer
selection, but wording alone is not a reliable or efficient mechanism. The longer
tool payload still appears to compete with the user request and encouraged repeated
searches in this sample.

The next distinct experiment should compact the evidence visible to the model while
preserving full source metadata for the UI. It must be frozen on new development
mutations; these four cases are now consumed diagnostic data.

## Rollback

The product experiment commit was `290b6448979f84ad4fbbf6353ee97434a1613b20`.
Delete its short-lived product branch. Preserve this manifest, verdict, and ignored
raw artifacts. No exact repeat or holdout was consumed.
