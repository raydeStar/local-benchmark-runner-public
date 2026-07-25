# Release blockers

> **ALL RESOLVED — 2026-07-25.** Kept as the record of what was found and how it
> was decided, not as an open list. Resolutions:
>
> * **Blocker 1 (Task 4 would burn an open campaign)** — resolved by option 2.
>   `sealed-2026s3-lfm-confirmation-v1` is now `status: abandoned` with its reason
>   and zero arms executed; the bank was then retired and published. See
>   `MANIFEST.md` and `docs/RELEASE_READINESS.md` §6.
> * **Blocker 2 (release base undecided)** — resolved: the codex tree is the base,
>   published as a fresh single-commit repository.
> * **Blocker 3 (two PRIVATE files behind PUBLIC-looking paths)** — resolved: both
>   are excluded by `scripts/build_release_candidate.py`, and the guards now check
>   file *contents* against the canary registry rather than trusting paths.
>
> Original text follows.

---


**Date:** 2026-07-25
**Raised by:** release-prep Task 1/2 audit.

Nothing has been published, pushed, moved, retired, or run. Bank hashes verified
unchanged.

---

## BLOCKER 1 — Task 4 would burn an open campaign. Do not execute as written.

**Severity: high. This is the one that would cause irreversible damage.**

Task 4 instructs: retire `sealed-2026s3`, publish its full contents — cases,
fixtures, expected outcomes, canaries — on the premise that the bank is
*"consumed (two campaigns, changed product commit)."*

The premise is wrong. The bank has **four predeclared campaigns and three
verdicts**:

| Campaign manifest | Verdict recorded? | Status field |
|---|---|---|
| `sealed-2026s3-four-arm-campaign-v1` | yes | closed |
| `sealed-2026s3-gemma26-confirmation-v1` | yes | closed |
| `sealed-2026s3-luna-low-confirmation-v1` | yes | closed |
| **`sealed-2026s3-lfm-confirmation-v1`** | **no** | **`status: predeclared`** |

`experiments/manifests/sealed-2026s3-lfm-confirmation-v1.yaml` is predeclared and
unexecuted — it names models (`liquid/lfm2.5-1.2b` and a second LFM), binds
`bank.sha256`, and asserts `bank_changes_allowed: false` and
`expected_outcomes_hidden_from_models: true`. Publishing the bank now would
contaminate a measurement that has been committed to but not yet taken. That is
precisely the ammunition the work order's guiding principle exists to protect.

The project's own governance rule says the same thing. `eval/MANIFEST.md`, in the
repo, states:

> Do not move or mark a bank retired until its final campaign and repair evidence
> is closed.
>
> `sealed-2026s3` is intentionally not in the retirement log yet.

`eval/banks/sealed-2026s3/bank.yaml` also still reads
`description: ... pending repair review`, and `lifecycle: sealed` (not `retired`).

Executing Task 4 would therefore violate a written project invariant, void the
open LFM campaign, and do so irreversibly — once the expected outcomes are
public, no later retraction restores them.

**Options for the human, in preference order:**

1. **Run the LFM confirmation wave first, record its verdict, then retire.** Keeps
   the credibility play fully intact and costs one campaign. Out of scope here:
   the work order forbids running any model campaign or arm.
2. **Formally abandon the LFM wave** — mark the manifest `status: abandoned` with
   a stated reason, so the retirement log has a truthful cause of death — then
   retire and publish.
3. **Retire and publish now anyway**, accepting that the LFM wave is dead and
   saying so explicitly in `MANIFEST.md`. Defensible, but it should be a recorded
   decision rather than a side effect of a work order written on a stale premise.
4. **Ship the release without a worked-example bank**, publishing hashes only, and
   package `sealed-2026s3` in a follow-up once closed. Weakest for credibility —
   it is the "trust my private numbers" position the work order rightly criticises.

**Recommendation: option 2 or 3.** Both unblock the release today and preserve an
honest audit trail. Option 1 is better science but needs a campaign run, which
this work order prohibits.

The good news: the credibility play itself is sound. The bank verifies to its
pre-measurement hash exactly, with zero validation issues:

```text
computed = 89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd
manifest = 89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd
```

Whenever retirement is authorised, Task 4 step 3 will pass.

---

## BLOCKER 2 — the release base is undecided, and it gates Tasks 3–9.

**Severity: high — structural.**

The work order assumes one repository. There are two working trees on one object
database:

- `local-benchmark-runner` @ `master` — 708 files. The runner, scorers, CLI,
  tests, configs, experiments. **No sealed banks, in any commit.** This is the
  branch already on GitHub (private).
- `local-benchmark-runner-airtight` @ `codex/airtight-benchmark-framework` — 918
  files. Master plus the entire `eval/` apparatus: the sealed bank, `eval/MANIFEST.md`,
  the dev/retired bank tiers, sealing tests, run analysis. **Unmerged and never
  pushed anywhere.**

Almost everything Tasks 3–8 ask for already exists — but only on the codex branch:

| Work order asks for | Already on codex branch |
|---|---|
| T3: `sealed`/`retired_on` in manifests | `lifecycle: draft\|sealed\|retired` + `trust_tier`, and `seal_bank()` writes `"sealed": true` |
| T3: export refusal for unretired sealed banks | `write_publishable_bank_export(...)` guards on `_is_sealed_manifest(...) and include_contents` |
| T3: canary-string blocking | `validate_bank()` already errors on `canary_prompt_leak`, `canary_answer_leak`, `canary_missing`, `duplicate_canary` |
| T6: MANIFEST as public hash chain | `eval/MANIFEST.md` exists with the registry table and a retirement-log format |
| T8: sealing tests | `tests/test_sealed_bank_authoring.py`, `test_bank.py`, `test_bank_eval.py`, `test_bank_review.py` |

So the answer changes the work substantially:

- **Base = master only** → Tasks 3–8 mean *building* the bank apparatus, sealing
  tooling, manifest chain and demo bank from scratch, discarding working code that
  already exists one branch over. History is clean; publish as-is.
- **Base = codex content** → Tasks 3–8 mean *verifying, adapting and hardening*
  what exists (e.g. reconciling the requested `sealed:`/`retired_on` fields with
  the existing `lifecycle`/`trust_tier` vocabulary rather than bolting on a
  parallel one). History is contaminated → fresh squashed repo required.

I did not guess. Tasks 1 and 2 are complete because they are pure investigation;
Tasks 3–9 wait on this decision.

---

## BLOCKER 3 — two PRIVATE files hide behind PUBLIC-looking paths.

**Severity: medium. Fixed by classification, but it must not be re-lost.**

Under the work order's path-based rules both of these would be published:

1. `scripts/build_sealed_2026s3_draft.py` — the work order classifies
   "sealing/hashing tooling" as PUBLIC. This is the *bank generator*: 14 verbatim
   sealed prompts, 13 expected-outcome literals. Publishing `scripts/` wholesale
   leaks a seventh of the bank.
2. `runs/sealed-2026s3/analysis/semantic-fallback-sample.md` — contains
   `### Case prompt` blocks quoting sealed prompts verbatim, plus raw model
   responses. It is **tracked** despite `runs/` being in `.gitignore`, i.e. it was
   force-added.

Implications for Task 3's guard rails: an ignore-rule-based guard is insufficient,
because the ignore rule was already defeated once. The pre-commit hook and
`release-check` must (a) test tracked status rather than trusting `.gitignore`,
and (b) scan file *contents* against the canary registry and against sealed prompt
and expected-outcome text — not just match paths.

---

## Non-blockers, recorded for completeness

- **No current exposure.** GitHub reports `"visibility": "PRIVATE"`, and
  `git ls-remote origin` lists only `master` — the branch with no sealed content.
- **No credentials anywhere.** 2,197 blobs scanned across all refs and dangling
  objects: zero real API keys, `.env` never committed, zero employer/customer
  system names.
- `gitleaks`/`trufflehog` are not installed; a documented manual regex scan was
  used instead. Installing gitleaks before `release-check` ships is recommended.
- `C:\Users\example` absolute paths in 90 blobs, including the current `README.md`
  and the publishable `PUBLIC_MANIFEST.json`. Scrub required before release;
  details in `docs/HISTORY_AUDIT.md`.
- Personal email `<maintainer personal address, redacted>` on all 319 commits' metadata (never
  in file content) — a disclosure choice for the human, not a defect.
