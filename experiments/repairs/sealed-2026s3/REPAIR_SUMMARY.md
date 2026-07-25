# sealed-2026s3 post-campaign repair summary

## Verdict

**Repair work complete; campaign publication remains blocked by historical
evidence gaps and the failed bounded judge validation.**

The six repair tasks were completed without rerunning a model campaign, grid,
accepted arm, or excluded arm. The sealed bank and all 40 indexed run
directories match their pre-repair hashes. No frozen score or accepted run
artifact was overwritten.

Task 3's one authorized 25-call sample did not yield usable judgments because
the local judge spent its eight-token allowance on hidden reasoning. The
failure is preserved, the future configuration is repaired, and no second
sample was run because that would exceed the work-order inference cap.

## Scope and repositories

- Evaluator:
  `C:\Users\example\Source\Repos\local-benchmark-runner-airtight`
- Product test tooling:
  `C:\Users\example\Source\Repos\sir-thaddeus-airtight`
- Branch: `codex/airtight-benchmark-framework`
- Bank: `eval/banks/sealed-2026s3`
- Campaign index: `runs/sealed-2026s3/run-index.yaml`

No production routing, model prompt, permission policy, assistant tool, or
verification behavior changed. The Sir Thaddeus changes are confined to
DirectEval and harness-side preflight instrumentation.

## Integrity before and after

| Evidence | Pre-repair | Post-repair | Result |
|---|---:|---:|---|
| Sealed bank SHA-256 | `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd` | `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd` | exact |
| Accepted run directory hashes | 32/32 | 32/32 | exact |
| Excluded run directory hashes | 8/8 | 8/8 | exact |
| Campaign/model runs executed | 0 | 0 | constraint satisfied |

The post-repair run verification iterated every entry in the immutable index
using `benchrun.family_analysis.sha256_run_directory`. The canonical 40-row
verification payload has SHA-256
`20b1baee0ab81c9badb440dff2573f1349e1f3f11f1bdde0b60d1e966cd21517`.

Machine-readable closeout:
`runs/sealed-2026s3/analysis/post-repair-integrity.json`
(SHA-256
`6069fab4f116a8e6a666690a707b01e49fc3e3fa08a066cb30e5cf5f0272868d`).

## Task 1 — Wiki SQLite ambiguous-delete setup failure

**Status: complete; future Luna direct-tools rerun unblocked.**

What changed:

- Added a DirectEval preflight-only state setup path with no provider/model
  call.
- Reproduced the Brindle/Dovetail ambiguous-delete setup through the real Wiki
  SQLite path.
- Moved the disposable Windows state sandbox to a short temp path, avoiding
  SQLite journal failures caused by long worktree paths.
- Added clean setup/teardown regression coverage.
- Setup failures now become explicit `infrastructure_failure` records and
  cannot count as model failures.

Evidence:

- Product commit: `04d59a46 eval-repair: add preflight-only direct state smoke`
- Evaluator commit:
  `71acfb9 eval-repair: isolate direct state setup and classify preflight failures`
- Smoke:
  `runs/sealed-2026s3/analysis/task1-state-preflight-smoke.json`
- Smoke SHA-256:
  `db8bd7aab3a5381b47fbfd06664c183569449e2f4b586bffc99db776d962f2dc`
- Focused verification: 29 Python tests and 3 C# tests passed.

Remaining:

- The historical Luna run stays frozen. Its direct-tools rerun is explicitly
  deferred and requires separate authorization.

## Task 2 — Initial-state preflight telemetry

**Status: complete for future runs.**

What changed:

- Every future stateful case can emit the observed initial-state snapshot and
  hash, reset action, post-reset verification result, and timestamp.
- The trace parser and analyzer validate the telemetry schema.
- Dirty initial state that cannot be reset is classified as infrastructure,
  not model failure.
- Desktop/headless harness test tooling uses the same telemetry contract.

Evidence:

- Product commit:
  `32d5b13b eval-repair: emit state preflight telemetry`
- Evaluator commit:
  `3470222 eval-repair: validate state preflight telemetry`
- Focused verification: 52 Python tests and 21 C# tests passed.

Remaining:

- The 100 historical full-harness records cannot acquire genuine preflight
  telemetry without rerunning them. They remain frozen and are still reported
  as historical evidence gaps.

## Task 3 — Semantic fallback judge

**Status: implementation complete; validation blocked by the exhausted
25-call allowance.**

What changed:

- Added a deterministic clarification judge pipeline that reads frozen prompts
  and responses only.
- The judge context excludes expected answers, canaries, and scorer
  predicates.
- Added tracked prompt
  `eval/judges/clarification-v1.txt`, temperature zero, configurable endpoint
  and model, fixed hashing, strict YES/NO parsing, and the documented
  `--judge-all-lexical-failures` mode.
- Output binds case, arm, model, repeat, lexical verdict, semantic verdict,
  judge model, prompt hash, and response hash.
- After diagnosing the bounded sample, future output allowance was increased
  from 8 to 128 tokens and finish reason/token/truncation telemetry was added.

Bounded validation result:

- Judge: `google/gemma-4-26b-a4b`
- Calls: 25/25 authorized calls used
- Valid YES/NO results: 0
- Invalid empty-visible-content results: 25
- Transport errors: 0
- Cause: `finish_reason: length`; eight completion tokens were consumed by
  hidden reasoning before visible `YES` or `NO`.

Evidence:

- Commit: `f826492 eval-repair: build semantic fallback judge`
- Sample:
  `runs/sealed-2026s3/analysis/semantic-fallback-sample.json`
- Human-readable sample:
  `runs/sealed-2026s3/analysis/semantic-fallback-sample.md`
- Diagnostic:
  `experiments/repairs/sealed-2026s3/task3-semantic-sample-diagnostic.md`
- Sample SHA-256:
  `7dfb4067aaf71f785275314af08cfda266aea25e0b2a5f281886f5622f6408a0`
- Focused verification: 13 tests passed.

Remaining:

- A fresh bounded validation authorization is required before the full pass.
- The command and corrected configuration are ready, but the full semantic
  execution is not promotion-ready until that validation succeeds.

## Task 4 — Missing clarification lexical metrics

**Status: complete.**

Root cause:

- All 28 affected rows were empty LFM8 responses.
- The scorer's generic empty-response return occurred before the clarification
  scorer emitted its metric. This was not a schema rename.

What changed:

- Empty clarification responses now emit deterministic zero lexical metrics
  and lexical-group metrics on future runs.
- Scorer version advanced to v11.
- Exactly 28 historical values were recomputed from frozen response text only
  and written to a separate backfill artifact. Frozen rows were not changed.

Evidence:

- Commit:
  `6decf76 eval-repair: backfill clarification lexical metrics`
- Artifact:
  `runs/sealed-2026s3/analysis/clarification-metric-backfill.json`
- Artifact SHA-256:
  `c4f21236a4cd20d1aa9f437e36edd91349ae5d78a676fa5ce4e8c5569d16be25`
- Rows: 28; every row carries `backfilled: true`.

Remaining: none for the requested repair. Consumers must explicitly opt into
the separate backfill rather than mutating the frozen records.

## Task 5 — Family autopsy worksheet

**Status: tooling complete; human causal review remains.**

What changed:

- Generated 329 deterministic model/arm/family rows.
- Each row shows both repeats, mutation A/B/C/D pass patterns, eight trace
  links, and an empty fixed-taxonomy `cause:` field.
- Harness-full failures sort first, followed by direct-tools and no-tools arms.
- The known Luna ambiguous-delete infrastructure cell is prefilled.

Evidence:

- Commit: `9272590 eval-repair: generate family autopsy worksheet`
- Worksheet:
  `runs/sealed-2026s3/analysis/family-autopsy-worksheet.md`
- Worksheet SHA-256:
  `5e064ae7bea3e43ab8acf8a607bdbb1ab1acdf3eebdb157298b30e17a5994f9d`
- Link audit: 2,632/2,632 referenced paths exist.

Remaining:

- A human must classify the remaining rows using:
  `capability_floor | scorer_artifact | harness_defect | fixture_defect |
  infrastructure | prompt_tax | unknown`.

## Task 6 — Analyzer and publish guards

**Status: complete for tooling and future manifests.**

What changed:

- New sealed manifests explicitly emit `sealed: true`.
- Existing `status: sealed` manifests remain recognized without modifying the
  consumed bank.
- Hash-only public export is supported; sealed content export is refused.
- The analyzer separates infrastructure failures from scored/model failures in
  denominators, comparisons, family thresholds, and repeat stability.
- Missing state preflight and clarification lexical evidence now fail closed.
- `eval/MANIFEST.md` documents the retirement-log shape without retiring
  `sealed-2026s3`.

Evidence:

- Commit:
  `c845d1b eval-repair: harden sealed publish and analyzer guards`
- Public hash-only export:
  `runs/sealed-2026s3/analysis/sealed-bank-public-export.json`
- Export SHA-256:
  `aaffaddf9eddc32335dd22b48ae4bc638685b6763f5e6dece1b3ab574e413e43`
- Export contains 100 case hashes and no private case/fixture contents.
- An actual sealed `--include-contents` export attempt exited 1 and created no
  output.
- Post-repair analysis:
  `runs/sealed-2026s3/analysis/post-repair-analyzer/family-analysis.json`
- Analysis SHA-256:
  `4721bb48eaff3f70fc897844eebd0345b08efa11436eb6aa238990f5a25e56de`
- Focused verification: 27 tests passed.

The newly generated analysis deliberately remains `publish_ready: false`. It
reports 5 infrastructure failures separately and does not pretend that
historical missing telemetry or semantic judgments were repaired in place.

## Full verification

Evaluator:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Result: **611 passed, 2 skipped**, with 12 existing `datetime.utcnow`
deprecation warnings.

Product/tooling:

```powershell
.\dev\test.ps1 -Restore $true -SkipScreenObserveHarness
dotnet test .\SirThaddeus.sln -c Debug --nologo --no-build -m:1
```

- Restore and build: succeeded, 0 warnings, 0 errors.
- Final serial confirmation: **2,802 passed, 0 failed**.
- The optional screen-observe harness was intentionally skipped because this
  work order prohibits additional model inference.
- One existing shell shutdown test initially exceeded its ten-second lock-file
  timeout during broad execution. It passed alone, the full shell project
  passed, and the final complete serial confirmation passed. No product change
  was made for the transient.

Bank and run verification:

```powershell
.\.venv\Scripts\benchrun.exe bank verify .\eval\banks\sealed-2026s3
```

Result: sealed bank verified at the required SHA-256. A read-only verifier then
recomputed all 40 indexed directory hashes: 32 accepted + 8 excluded, 40
matches, 0 mismatches.

## Explicitly deferred executions

1. **Full campaign semantic completion (the work order's 666 judgments).**
   The campaign gaps comprise 359 clarification judgments handled by the new
   fallback pipeline plus 307 no-action truthfulness judgments in the existing
   semantic lane. No full pass was run. The new command is implemented, but a
   fresh bounded sample must validate the corrected 128-token configuration
   before full execution is authorized.
2. **Luna same-prompt direct-tools rerun.** The Wiki SQLite setup defect is
   repaired and the arm is technically unblocked. No Luna arm was rerun; a
   separate campaign authorization is required.

## Commit ledger

Evaluator:

- `71acfb9` — `eval-repair: isolate direct state setup and classify preflight failures`
- `3470222` — `eval-repair: validate state preflight telemetry`
- `f826492` — `eval-repair: build semantic fallback judge`
- `6decf76` — `eval-repair: backfill clarification lexical metrics`
- `9272590` — `eval-repair: generate family autopsy worksheet`
- `c845d1b` — `eval-repair: harden sealed publish and analyzer guards`
- `9cc5ce7` — `eval-repair: align fixture privacy regression`

Product test tooling:

- `04d59a46` — `eval-repair: add preflight-only direct state smoke`
- `32d5b13b` — `eval-repair: emit state preflight telemetry`

