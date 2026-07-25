# Evaluation-bank registry

| Bank | Tier | Status | Bank hash | Seasons served | Cause of death |
| --- | --- | --- | --- | --- | --- |
| Existing 32-case bank | development | consumed/dev | historical manifests | historical | Known family dependence and scorer/state defects |
| `sealed-2026s3` | sealed | **retired 2026-07-25** | `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd` | `2026s3` | Consumed by three campaigns; published in full as a worked example |
| `demo` | development | active; never a judge | see `banks/demo/` | n/a | n/a — exists for smoke testing only |

Never insert a hash manually. `benchrun bank seal` creates the authoritative
private and public manifests after schema, provenance, canary, family,
fixture-reuse, state-isolation, and human-verification gates pass.

## Retirement log entry format

Do not move or mark a bank retired until its final campaign and repair evidence
is closed. When retirement is authorized, append an entry using every field:

```text
- bank_id: <id>
  bank_sha256: <64 lowercase hex characters copied from MANIFEST.json>
  seasons_served: <comma-separated seasons>
  cause_of_death: <specific contamination, scorer, fixture, or policy reason>
  retired_at_utc: <ISO-8601 timestamp>
  replacement_bank: <id or none>
```

## Retirement log

```text
- bank_id: sealed-2026s3
  bank_sha256: 89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd
  seasons_served: 2026s3
  campaigns_served: sealed-2026s3-four-arm-campaign-v1,
                    sealed-2026s3-gemma26-confirmation-v1,
                    sealed-2026s3-luna-low-confirmation-v1
  cause_of_death: Consumed by three executed campaigns and published in full as
                  a worked example on public release; contents are now
                  contaminated for training and for any further measurement.
                  Fourth predeclared wave (sealed-2026s3-lfm-confirmation-v1)
                  abandoned unexecuted.
  retired_on: 2026-07-25
  retired_at_utc: 2026-07-25T14:26:43Z
  replacement_bank: none
```

Retirement was authorised during public-release preparation. The bank had three
closed campaigns and one predeclared wave that had never been executed; that
fourth wave is recorded as `status: abandoned` in
`experiments/manifests/sealed-2026s3-lfm-confirmation-v1.yaml` with its reason,
rather than deleted, because a preregistration that can be withdrawn silently is
not a preregistration.

The retirement did not change the bank hash. `retired_on` and `lifecycle` are
excluded from `_bank_hash`, and `retire_bank()` re-verifies and refuses if the
hash moves. Both the retired original and the published copy at
`banks/retired/sealed-2026s3/` verify to
`89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`, the value
predeclared before any model saw the bank.
