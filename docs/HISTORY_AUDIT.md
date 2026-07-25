# Git history audit

**Date:** 2026-07-25
**Scope:** all refs, all 319 commits, and all 2,197 blobs in the shared object
database (both worktrees share one `.git/objects`, so a single scan covers both
branches plus unreachable objects).

## Recommendation

> **`master`'s history is clean. The codex branch's history is not.**
>
> - If the release base is **`master` only** → **existing history is clean.** Publish
>   `master` as-is with its full 319-commit history. No scrub, no squash needed.
> - If the release base includes the **codex branch** → **fresh repo, single squashed
>   commit.** Its history contains the sealed bank permanently.

The deciding factor is which tree ships, which is still an open human decision
(see `RELEASE_INVENTORY.md`). Both paths are documented below so the decision can
be made without re-running the audit.

## Current exposure: none

`gh repo view raydeStar/local-benchmark-runner` reports:

```json
{"visibility": "PRIVATE", "isPrivate": true, "defaultBranchRef": {"name": "master"},
 "pushedAt": "2026-07-21T14:24:03Z"}
```

`git ls-remote --heads origin` returns exactly one ref:

```text
bbe68d937dd4d3f7e58892de0eb67ce3d6bed7d5  refs/heads/master
```

So: the repository is private, and the only branch that has ever left this
machine is `master` — the branch with no sealed-bank content in any commit. **No
private data is currently exposed.** The work order's stop-and-escalate condition
for exposure is not met.

## Finding 1 — `master` has never contained sealed-bank content

Every path ever added on `master`, across its full history:

```text
$ git log master --diff-filter=A --name-only --format='' | sort -u | awk -F/ '{print $1}' | uniq -c
    360 experiments      120 tests        108 src          63 scripts
     50 configs            2 examples      + 9 root files
```

713 distinct paths, zero under `eval/`, `runs/`, `logs/`, or `reports/`, and zero
matching `2026s3`. Direct checks:

```text
$ git log master --diff-filter=A --name-only --format='' | grep -c 'eval/banks/'      → 0
$ git ls-tree -r master --name-only | grep -c '^eval/'                               → 0
$ git grep -l 89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd master → (none)
```

The bank hash does not even appear on `master`. Deleting-from-HEAD is not what
happened here; the content was never on this branch.

## Finding 2 — the codex branch history contains the full sealed bank

`codex/airtight-benchmark-framework` is local-only, unmerged
(`git merge-base --is-ancestor` → not an ancestor of master), and adds 210 files.
Its history includes, as additions:

| Commit | Adds |
|---|---|
| `3467a64` "Reseal corrected 2026s3 benchmark bank" | `eval/banks/sealed-2026s3/` — 100 cases, 52 fixtures, `bank.yaml`, `MANIFEST.json` |
| `d20c95d` "Bind campaign to corrected sealed bank" | `experiments/manifests/sealed-2026s3-four-arm-campaign-v1.yaml` |
| `eb39c04` "Record sealed four-model harness verdict" | `experiments/verdicts/sealed-2026s3-four-arm-campaign-v1.md` |
| `c845d1b` "harden sealed publish and analyzer guards" | `eval/MANIFEST.md`, `runs/.../sealed-bank-public-export.json` |
| `6decf76`, `2fef2fd` (repairs) | `runs/sealed-2026s3/analysis/*` |
| `4da8419`, `8e85bb5`, `5dc2283` (predeclarations) | the three confirmation-wave manifests |

166 PRIVATE-class paths are reachable from that branch tip. Two of them are
especially damaging because their paths do not advertise their contents:

- `scripts/build_sealed_2026s3_draft.py` — 14 verbatim sealed prompts, 13
  expected-outcome literals.
- `runs/sealed-2026s3/analysis/semantic-fallback-sample.md` — 2 verbatim sealed
  prompts plus raw model responses. Force-added past the `runs/` ignore rule.

Rewriting this history to remove them is the error-prone option the work order
warns against, and it would touch nearly every commit on the branch. If codex
content ships, **squash into a fresh single commit containing only
PUBLIC-classified files.** The codex branch keeps its full history and stays
local/private.

## Finding 3 — secrets scan

`gitleaks` and `trufflehog` are **not installed** on this machine
(`command -v` → not found), so a manual scan was used. This is a documented
deviation from the work order's preferred tooling.

**Method:** `git cat-file --batch-all-objects --batch` streamed every object in
the shared database — **2,197 blobs**, including unreachable/dangling ones —
matched against 15 regex families, with hits mapped back to paths via
`git rev-list --objects --all`. Script:
`scratchpad/scan_history.py` (see "Reproducing" below).

**Patterns checked:** OpenAI `sk-…`, Anthropic `sk-ant-…`, OpenRouter
`sk-or-v1-…`, HuggingFace `hf_…`, GitHub PATs (`ghp_/gho_/ghu_/ghs_/ghr_/github_pat_`),
AWS `AKIA…`, Slack `xox[baprs]-…`, Google `AIza…`, PEM private-key blocks,
`Bearer <token>`, SQL connection strings with `Password=`, generic
`api_key|secret|token|password = <16+ chars>` assignments, absolute
`C:\Users\<name>` paths, employer domains, and non-fabricated email addresses.

**Results:**

| Pattern family | Blobs | Verdict |
|---|---:|---|
| Real provider credentials (all key formats) | **0** | **clean** |
| `.env` committed on any branch | **0** | **clean** — only `.env.example`, all values empty |
| Employer/customer system names (checked against a private 4-name list) | **0** | **clean** |
| Private-key blocks, AWS, Slack, Google, connection strings | **0** | **clean** |
| `github_pat` | 1 | **false positive** — `ghp_abcdefghijklmnopqrstuvwxyz123456` in `tests/test_everyday_scorecard.py`; sequential alphabet, not a real token. Will still trip scanners and GitHub push protection — recommend replacing with an obviously-synthetic form. |
| `assigned_secret` | 1 | **false positive** — `secret = "response-secret-81fa"`, a test fixture in `tests/test_memory_surface_oracle.py`. |
| `personal_email` | 10 | **false positives** — all fabricated (`priya@example.test` and similar) in `tests/test_bank.py`, `tests/test_integrity.py`, `tests/test_provenance.py`, `experiments/suites/structured-output-dev-10-v1.json`. |
| `abs_user_path` | **90** | **real finding, medium severity** — see below. |

### The one real finding: absolute local paths

`C:\Users\example\...` appears in 90 blobs, including 10 unreachable objects.
Highest-value locations:

- `README.md` — 32 historical versions, including the current one.
- `eval/banks/sealed-2026s3/PUBLIC_MANIFEST.json` — the file explicitly designed
  to be published, which currently ships
  `"path": "C:\\Users\\example\\Source\\Repos\\sir-thaddeus-airtight"` and the
  evaluator equivalent.
- `eval/banks/sealed-2026s3/MANIFEST.json`, several `configs/*.yml`, several
  `experiments/verdicts/*.md`, `src/benchrun/repair_validation.py`,
  `.env.example` (in a comment).

This is not a credential leak; it discloses the OS username and local repo
layout. It must be scrubbed from any file that ships. Note that because it is
spread across 32 README versions, **scrubbing it from history is another argument
for the squashed-fresh-repo route** if codex content ships. If `master` ships
with history, the human should decide whether 90 blobs' worth of
`C:\Users\example` in old revisions is acceptable — the current-revision scrub is
mandatory either way.

### Commit authorship

Every commit on both branches is authored by:

```text
    183  Mark <<maintainer personal address, redacted>>
    136  Mark Hall <<maintainer personal address, redacted>>
```

The address appears **only in commit metadata, never in file content**
(`git grep` across all revisions → no matches). Publishing with history
discloses this personal address on 319 commits; a squashed fresh repo lets the
author choose the identity on the single initial commit. Flagging as a
disclosure decision, not a defect.

## Finding 4 — bank integrity unchanged

Verified read-only, before and after all audit work, using the project's own
`verify_sealed_bank`:

```text
computed bank_sha256: 89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd
manifest bank_sha256: 89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd
MATCH: True     validation issues: 0
```

No drift. No accepted run directory or bank case content was modified.

## Reproducing this audit

The scan scripts were kept out of the repository deliberately, because Task 1
mandates changing nothing and the release base is undecided. They live in the
session scratchpad:

- `scan_history.py` — all-object secrets/PII scan.
- `leak_scan.py` — tests every tracked file against live canaries, prompt
  prefixes, and expected-outcome literals.
- `classify.py` — the ordered classification rules with a coverage assertion.

They should be promoted into `scripts/release/` as part of Task 3's
`release-check` target once the base is chosen. Installing `gitleaks` and wiring
it into that target is recommended, so CI does not depend on hand-rolled regexes.
