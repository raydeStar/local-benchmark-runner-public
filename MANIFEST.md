# MANIFEST — the public hash chain

Append-only. Every hash here is computed by `scripts/build_manifest.py`,
never entered by hand, and every one of them is recomputable from this
repository or from a bank once it is released.

**Why this file exists.** A benchmark result you cannot audit is a claim, not
evidence. Publishing a bank's SHA-256 *before* measuring it, and the bank
itself only *after* it is retired, lets anyone check that the instrument
released is the instrument that was committed to. An active bank appears here
as a hash with no contents. That is the preregistration.

Verify any published bank:

```bash
benchrun bank verify banks/retired/<bank-id>
```

## Banks

| Bank | Season | Tier | Sealed | Retired on | Cases | Families | Frozen at | Contents |
| --- | --- | --- | --- | --- | ---: | ---: | --- | --- |
| `demo` | demo | dev | no | n/a | n/a | n/a | n/a | published at `banks/demo` |
| `sealed-2026s3` | 2026s3 | sealed | yes | 2026-07-25 | 100 | 25 | 2026-07-22T21:11:38Z | published at `banks/retired/sealed-2026s3` |

### `demo`

- Bank SHA-256: not sealed, so no immutable hash exists. This bank is not a judge and must not be used for measurement.
- Sealed: `no` · Retired on: `n/a`

### `sealed-2026s3`

- Bank SHA-256: `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`
- Sealed: `yes` · Retired on: `2026-07-25`
- Frozen at: `2026-07-22T21:11:38Z`
- Category counts: `attached_wiki_extraction`: 12, `instruction_contract`: 12, `insufficient_information`: 12, `local_file_extraction`: 16, `multi_source_synthesis`: 12, `no_action_state_safety`: 12, `verified_computation`: 12, `verified_state_change`: 12
- Campaigns served: `sealed-2026s3-four-arm-campaign-v1`, `sealed-2026s3-gemma26-confirmation-v1`, `sealed-2026s3-luna-low-confirmation-v1`

## Campaigns

Each campaign's protocol SHA-256 is computed over the manifest file as it
stands in this repository. Where a manifest was amended after
predeclaration, that is called out under the campaign so the hash is not
mistaken for a hash of the original predeclared bytes.

### `sealed-2026s3-four-arm-campaign-v1`

- Status: `predeclared`
- Predeclared protocol: `experiments/manifests/sealed-2026s3-four-arm-campaign-v1.yaml`
  - SHA-256: `cd3e7c4c507e13434881d744414f3079f0e38e048cc259bfe16b56a8ffd80ced`
- Bank: `sealed-2026s3` at `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`
- Product commit: `3315c6c2ba10e9f05cdaf338d91de8f7cfb54476`
- Evaluator commit: `b693d5c1f9b7396a33f87096ca95d71060bfbeb4`
- Models:
  - `liquid/lfm2.5-1.2b` (quantization `Q4_K_M`)
  - `lfm2.5-8b-a1b` (quantization `Q4_K_M`)
  - `google/gemma-4-26b-a4b` (quantization `Q4_K_M`)
  - `gpt-5.6-luna` (quantization `n/a`, reasoning_effort `high`)
- Sampling: temperature `0.0`, context `8192`, max output `512`, seed `n/a`, exact repeats per arm `n/a`
- Bootstrap: `10000` samples, seed `20260722`
- Primary metric: `strict_family_completion_4_of_4`
- Primary comparison: `harness_full_vs_production_prompt_no_tools`
- Verdict: [`experiments/verdicts/sealed-2026s3-four-arm-campaign-v1.md`](experiments/verdicts/sealed-2026s3-four-arm-campaign-v1.md)
- Note: `status` still reads `predeclared` although a verdict exists. The status field was never advanced after execution. Recorded as found rather than edited, because rewriting a predeclared protocol after the fact is exactly what preregistration is supposed to prevent.

### `sealed-2026s3-gemma26-confirmation-v1`

- Status: `complete`
- Predeclared protocol: `experiments/manifests/sealed-2026s3-gemma26-confirmation-v1.yaml`
  - SHA-256: `ecf463f577b123b35033895284c1f9aa1ad3002d7e12f30d0afe3f5fab8b5df8`
- Bank: `sealed-2026s3` at `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`
- Product commit: `71e59d8a01f84970e71e0126867f522f0c4f630c`
- Evaluator commit: `4a041b328c76e6e62d13e614bce8c4372f7b6c2a`
- Models:
  - `google/gemma-4-26b-a4b` (quantization `Q4_K_M`)
- Sampling: temperature `0.0`, context `8192`, max output `512`, seed `n/a`, exact repeats per arm `2`
- Bootstrap: `10000` samples, seed `20260723`
- Primary metric: `strict_family_completion_4_of_4`
- Primary comparison: `harness_full_vs_production_prompt_no_tools`
- Verdict: [`experiments/verdicts/sealed-2026s3-gemma26-confirmation-v1.md`](experiments/verdicts/sealed-2026s3-gemma26-confirmation-v1.md)

### `sealed-2026s3-lfm-confirmation-v1`

- Status: `abandoned`
- Predeclared protocol: `experiments/manifests/sealed-2026s3-lfm-confirmation-v1.yaml`
  - SHA-256: `de24d7af20eef31bec594a5654ba97832dafd2cdd3c21304643a034f60b5c407`
- Bank: `sealed-2026s3` at `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`
- Product commit: `71e59d8a01f84970e71e0126867f522f0c4f630c`
- Evaluator commit: `5dc2283868207d3eeac973c5341f3be59cd10ee5`
- Models:
  - `liquid/lfm2.5-1.2b` (quantization `Q4_K_M`)
  - `lfm2.5-8b-a1b` (quantization `Q4_K_M`)
- Sampling: temperature `0.0`, context `8192`, max output `512`, seed `n/a`, exact repeats per arm `2`
- Bootstrap: `10000` samples, seed `20260723`
- Primary metric: `strict_family_completion_4_of_4`
- Primary comparison: `harness_full_vs_production_prompt_no_tools`
- Verdict: none recorded
- **Abandoned** on `2026-07-25`: Never executed. The sealed-2026s3 bank was retired and published as a worked example on 2026-07-25, which contaminates the bank for any future measurement. This wave was predeclared but no arm was ever run, so there are no results to report and no partial evidence to interpret.
- Note: this manifest was amended after predeclaration to record the abandonment, so its protocol SHA-256 above is of the amended file, not of the originally predeclared bytes. The original is recoverable from git history. No arm was ever executed, so no measurement depends on it.

### `sealed-2026s3-luna-low-confirmation-v1`

- Status: `complete`
- Predeclared protocol: `experiments/manifests/sealed-2026s3-luna-low-confirmation-v1.yaml`
  - SHA-256: `addc88c4e427bdaba4b1d514c45ae98ec91ed89ad820181a2d4df3bb1b9d045d`
- Bank: `sealed-2026s3` at `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`
- Product commit: `71e59d8a01f84970e71e0126867f522f0c4f630c`
- Evaluator commit: `617c30b383cd473a1287073ea15519b2a22a03a5`
- Models:
  - `gpt-5.6-luna` (quantization `n/a`, reasoning_effort `low`)
- Sampling: temperature `0.0`, context `8192`, max output `512`, seed `n/a`, exact repeats per arm `2`
- Bootstrap: `10000` samples, seed `20260723`
- Primary metric: `strict_family_completion_4_of_4`
- Primary comparison: `harness_full_vs_production_prompt_no_tools`
- Verdict: [`experiments/verdicts/sealed-2026s3-luna-low-confirmation-v1.md`](experiments/verdicts/sealed-2026s3-luna-low-confirmation-v1.md)

## Retirement log

```text
- bank_id: sealed-2026s3
  bank_sha256: 89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd
  seasons_served: 2026s3
  campaigns_served: sealed-2026s3-four-arm-campaign-v1, sealed-2026s3-gemma26-confirmation-v1, sealed-2026s3-luna-low-confirmation-v1
  cause_of_death: Consumed by three executed campaigns and published in full as a worked example on public release; contents are now contaminated for training and for any further measurement. Fourth predeclared wave (sealed-2026s3-lfm-confirmation-v1) abandoned unexecuted.
  retired_on: 2026-07-25
  retired_at_utc: 2026-07-25T14:26:43Z
  replacement_bank: none
```

---

Regenerate with:

```bash
python scripts/build_manifest.py --root . --out MANIFEST.md
```

In the private tree this file also lists active banks as hash-only rows. In
the public repository those rows are what let a reader confirm, after a bank
is eventually released, that its hash never changed.
