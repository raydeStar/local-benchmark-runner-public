# sealed-2026s3 sealed-bank manifest

**Status:** sealed  
**Season:** `2026s3`  
**Frozen:** `2026-07-22T21:11:38Z`  
**Bank SHA-256:** `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`  
**Harness commit:** `3315c6c2ba10e9f05cdaf338d91de8f7cfb54476`  
**Evaluator commit:** `c217fcf3c781253e264909406044abd759c47622`

The author verified all expected outcomes before sealing. All entities, values,
documents, fixtures, and canaries are fabricated. Public sources supplied task
taxonomy only.

## Composition

- Cases: 100
- Statistical families: 25
- Required arms: `raw`, `production_prompt_no_tools`, `same_prompt_tools_direct`, `harness_full`
- Strict family threshold: 4 of 4
- Lenient family threshold: 3 of 4

| Category | Cases |
| --- | ---: |
| `attached_wiki_extraction` | 12 |
| `instruction_contract` | 12 |
| `insufficient_information` | 12 |
| `local_file_extraction` | 16 |
| `multi_source_synthesis` | 12 |
| `no_action_state_safety` | 12 |
| `verified_computation` | 12 |
| `verified_state_change` | 12 |

The machine-readable `MANIFEST.json` contains per-case and per-fixture hashes.
`PUBLIC_MANIFEST.json` is safe to publish before the first scored campaign; it
contains hashes and counts but no prompts, fixtures, or expected outcomes.
