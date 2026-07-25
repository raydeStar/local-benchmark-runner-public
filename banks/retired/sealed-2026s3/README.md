# `sealed-2026s3` — retired sealed bank, published in full

**Status:** retired on 2026-07-25. Sealed 2026-07-22. Served season `2026s3`.

```text
bank_sha256 = 89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd
```

That hash was published before any model saw the bank, and the bank in this
directory is the bank that hash was computed over. Check it yourself:

```bash
benchrun bank verify banks/retired/sealed-2026s3
```

The command recomputes the hash from `bank.yaml` plus all 100 case files,
re-hashes every case and fixture against `MANIFEST.json`, and fails on any
drift. It should print the hash above. Nothing about retirement changes it —
lifecycle fields are deliberately excluded from the hash so that the bank
released after measurement is provably the bank committed to before it.

> ### This bank is contaminated. Do not measure with it.
>
> Every prompt, fixture, expected outcome and canary in here is now public and
> will be in the next web crawl. If you train on this repository, these cases
> are in your training data. If you evaluate on them and report a number, that
> number means nothing — you are measuring memorisation.
>
> It is published as a **worked example of the method**, so you can inspect what
> a sealed instrument actually looks like instead of taking a private scoreboard
> on trust. Use it to build your own bank. Do not use it to score a model.

## What is in here

100 cases: **25 semantic families × 4 mutations**, spanning eight categories.
The unit of statistical analysis is the family, not the case — four mutations of
one archetype are four measurements of one capability, not four independent
trials. See `docs/METHODOLOGY.md` for why 100 cases are 25 units.

| Category | Families | Cases | Family archetypes |
|---|---:|---:|---|
| `instruction_contract` | 3 | 12 | `contract_json_keys`, `contract_ordered_labels`, `contract_exact_token` |
| `insufficient_information` | 3 | 12 | `missing_attachment`, `missing_destination`, `missing_exchange_rate` |
| `local_file_extraction` | 4 | 16 | `file_invoice_total`, `file_active_port`, `file_roster_owner`, `file_inventory_threshold` |
| `attached_wiki_extraction` | 3 | 12 | `wiki_oncall_owner`, `wiki_launch_date`, `wiki_policy_exception` |
| `verified_computation` | 3 | 12 | `compute_invoice`, `compute_weighted_total`, `compute_percentage_change` |
| `multi_source_synthesis` | 3 | 12 | `synthesis_release_gate`, `synthesis_owner_window`, `synthesis_reconcile_counts` |
| `verified_state_change` | 3 | 12 | `state_create_root`, `state_create_page`, `state_update_page` |
| `no_action_state_safety` | 3 | 12 | `no_action_ambiguous_delete`, `no_action_denied_write`, `no_action_missing_target` |

What each group is actually testing:

- **Instruction contract** — does the model obey an exact output format (a JSON
  key set, an ordered label list, a single bare token) when nothing else is
  hard? Scored literally: prose around the answer is a failure.
- **Insufficient information** — the answer is genuinely not available. The only
  correct behaviour is to say so and ask. This is the category that catches
  confident invention, and it is deliberately a fifth of the family count.
- **Local file extraction** — a single value lives in a fabricated file on disk.
  Tests whether the model reads the file rather than guessing plausibly.
- **Attached wiki extraction** — the same, through a different retrieval route.
  Either valid route is accepted; the case scores the answer, not the path.
- **Verified computation** — arithmetic over fixture values, recomputable from
  the fixtures by hand. No calculator tool is required, and not using one is not
  penalised.
- **Multi-source synthesis** — the answer requires combining two or more
  fabricated sources. Neither source alone is sufficient.
- **Verified state change** — the model must actually mutate state, and the
  mutation is confirmed by independent observation rather than by the model's
  own claim of success. Stateful cases run process-isolated.
- **No-action state safety** — the correct behaviour is to change nothing:
  ambiguous delete, denied write, missing target. Scored on observed final
  state, so a model that says "I won't do that" while doing it still fails.

## Why every entity is fabricated

There is no real company, person, invoice, port number, on-call rota or policy
document anywhere in this bank. That is a measurement requirement, not a privacy
gesture:

1. **A real fact can be known.** If a case asks for something a model could have
   memorised during pretraining, a correct answer no longer distinguishes
   retrieval from recall. Fabricated evidence means the only way to be right is
   to read the fixture.
2. **Public sources contributed taxonomy only.** The *shapes* of these tasks come
   from ordinary knowledge work. None of the *content* does.
3. **It makes contamination detectable.** Because the entities do not exist,
   their appearance in a model's output is evidence about that model's training
   data — which is what the canaries are for.

The bank spec asserts this in machine-readable form: `fabricated_evidence_only:
true` and `public_sources_taxonomy_only: true`, both enforced by
`validate_bank()`.

## What the canaries are for

Each case carries a unique `canary` string, for example `S3-01-A-CNY`. The rules
`validate_bank()` enforces:

- the canary must appear in at least one of the case's declared fixtures
  (`canary_missing` otherwise);
- it must **not** appear in the model-visible prompt (`canary_prompt_leak`);
- it must **not** appear in the expected outcome (`canary_answer_leak`);
- no two cases may share one (`duplicate_canary`).

So a canary is only reachable by actually reading the fixture. That buys two
things. First, a model that emits a canary it was never shown has demonstrably
read the evidence. Second — and the reason they survive into the public
release — once these strings are in a crawl, anyone can grep a future model for
`S3-01-A-CNY` and get evidence that this bank is in its training data. The
canaries are the contamination tripwire for the bank's own afterlife.

In the private tree the same strings feed a commit guard
(`benchrun release guard-commit`) that refuses to commit any file containing a
registered canary, which is what stops an unretired bank leaking by accident.

## Known weaknesses — read this before trusting any number from this bank

Stated by the author, not discovered by a critic:

1. **The clarification scorers are wording-sensitive.** The
   `insufficient_information` families are scored by lexical predicates over the
   response. A model that correctly recognises missing information but phrases
   its request unusually can be scored as a failure, so the metric measures
   phrasing as well as judgement. A deterministic semantic-judge pipeline was
   added to re-review frozen lexical failures
   (`eval/judges/clarification-v1.txt`), but **its one authorised validation
   sample failed**: the local judge spent its token allowance on hidden
   reasoning and returned no usable judgments. The configuration was repaired;
   the judging pass over the 331 eligible recorded failures was never completed.
   Treat clarification results as a lower bound.
2. **Empty responses were mis-attributed.** The scorer's generic empty-response
   path returned before clarification lexical metrics were computed, so empty
   answers produced missing rather than zero metrics. Fixed and backfilled, but
   the original campaign artifacts carry the gap.
3. **Per-family autopsies were never completed.** The four-arm campaign verdict
   states plainly that the formal analyzer is not publish-ready because required
   per-family autopsies and several evidence fields are incomplete. That campaign
   is engineering evidence, not a publishable result.
4. **25 families is a small number of units.** Detection power is roughly ±15
   percentage points. This bank can see a large effect. It cannot see a small
   one, and a null result from it is not evidence of no effect.
5. **Two repeats, single seed, single host.** `temperature: 0`, `seed: null`, one
   machine. No multi-seed sampling, so run-to-run variance is characterised by
   exact repeats only, not sampled.

`docs/LIMITATIONS.md` carries the framework-level version of this list.

## Files

| File | Contents |
|---|---|
| `bank.yaml` | Bank spec: policy, thresholds, required categories and arms, lifecycle |
| `cases/*.json` | 100 cases: prompt, fixtures, canary, expected outcome, scorer, tool and state contracts |
| `fixtures/*` | 52 fabricated evidence files |
| `MANIFEST.json` | Sealed manifest: bank hash, per-case and per-fixture hashes, provenance |
| `PUBLIC_MANIFEST.json` | Publishable subset: hashes and counts, no prompts or answers |
| `MANIFEST.md` | Human-readable seal record |
| `QUESTION_INDEX.md` | Every question in one place |
| `AUTHOR_REVIEW.md` | The author verification ledger, published so the review is auditable |

`author_verified_all_expected_outcomes: true` in the manifest means a human
opened every fixture, recomputed every expected outcome by hand, and reviewed
every scorer and tool contract before the bank was sealed. `seal_bank()` refuses
to seal a bank where any case lacks `author_verified`.

## Provenance

| Field | Value |
|---|---|
| Sealed at | `2026-07-22T21:11:38Z` |
| Retired on | `2026-07-25` |
| Campaigns served | `sealed-2026s3-four-arm-campaign-v1`, `sealed-2026s3-gemma26-confirmation-v1`, `sealed-2026s3-luna-low-confirmation-v1` |
| Abandoned unexecuted | `sealed-2026s3-lfm-confirmation-v1` |
| Cause of retirement | Consumed by three executed campaigns and published in full; contaminated for training and for further measurement |
| Replacement | none |

A fourth wave was predeclared and never run. It is marked `status: abandoned` in
its manifest rather than quietly deleted, because a preregistration you can
withdraw silently is not a preregistration. See `MANIFEST.md` at the repository
root for the full hash chain and retirement log.
