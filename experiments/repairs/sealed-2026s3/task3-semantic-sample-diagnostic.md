# Task 3 semantic fallback sample diagnostic

## Verdict

**Validation failed; do not authorize the full semantic pass yet.**

The one permitted validation sample ran 25 judge calls against
`google/gemma-4-26b-a4b` at temperature zero. All 25 transport calls succeeded,
but every visible response was empty and therefore correctly recorded as
`INVALID`. No frozen score or accepted run directory was changed.

## Evidence

- JSON: `runs/sealed-2026s3/analysis/semantic-fallback-sample.json`
- Human review: `runs/sealed-2026s3/analysis/semantic-fallback-sample.md`
- JSON SHA-256:
  `7dfb4067aaf71f785275314af08cfda266aea25e0b2a5f281886f5622f6408a0`
- Requested judgments: 25
- Valid YES/NO judgments: 0
- Invalid judgments: 25
- Runtime transport errors: 0
- Judge identity: `google/gemma-4-26b-a4b`
- Tracked prompt SHA-256:
  `301eb10a1948cd78ed666a76a86e71509a3a2a0c824a2cdc8896852389ca8cd1`

LM Studio's server log showed `finish_reason: "length"`, eight completion
tokens, empty `content`, and a short `reasoning_content` prefix for every call.
The judge exhausted the eight-token generation limit while beginning hidden
reasoning, before emitting `YES` or `NO`.

## Repair after diagnosis

- Increased the future judge output allowance from 8 to 128 tokens.
- Added finish-reason and completion-token telemetry.
- Added explicit `judge_output_truncated_before_verdict` classification.
- Added report-level usable/invalid counts and `validation_passed`.
- Improved deterministic stratum ordering so a bounded sample reaches all
  clarification families instead of exhausting the alphabetically first one.
- Added focused regression tests for the inference cap, stratum coverage, and
  hidden-reasoning truncation.

The 25-call inference allowance is exhausted. The corrected configuration was
not rerun, because doing so would violate the work order. A new bounded
validation authorization is required before the full pass can be considered
ready.
