# Sir Thaddeus evaluation framework

This directory separates development feedback from publishable confirmation.
The development bank steers engineering; a sealed seasonal bank judges one
predeclared campaign. A consumed sealed bank never validates a later change.

## Trust tiers

- `banks/dev`: answer-visible, editable, and reusable for diagnosis. Results
  are directional only.
- `banks/sealed-2026s3`: private, human-verified, sealed confirmation bank.
  Its prompts and expected outcomes remain private until the campaign completes;
  verify its manifest before every use.
- `banks/retired`: immutable consumed banks and their retirement reasons.

All case content is fabricated. Public benchmarks may supply task archetypes,
but never entities, values, prose, evidence, or expected answers. The family is
the primary statistical unit; four mutations within a family measure stability.
Each mutation declares a distinct prompt strategy so superficial name-and-number
substitution cannot masquerade as paraphrase robustness.

## Required arm order

1. `raw`
2. `production_prompt_no_tools` (legacy artifact alias: `same_prompt_direct`)
3. `same_prompt_tools_direct`
4. `harness_full`
5. conditional single-mechanism ablations

The first four arms are not interchangeable. In particular, old
`same_prompt_direct` evidence had no tools and must not be cited as the
equal-tools architecture control.

For a case that declares `required_tools`, successful tool execution is part of
the frozen completion contract in every arm. A raw model that guesses a private
value does not receive a verified-completion pass. This makes the raw arm a
deliberate "model without hands" baseline; category-level results and the
equal-tools arm must be published alongside it so the tool-availability effect
is not misrepresented as architecture lift.

`allowed_tools` is distinct from `required_tools`. An allowed-only tool is
available to tool-capable arms and its use is recorded, but a correct,
independently verifiable outcome does not fail merely because the model solved
the task without that tool. Verified-computation cases use this distinction for
the calculator. Calculator routing remains observable without becoming an
arbitrary completion requirement.

## Private-bank workflow

### Human review UI

Run the loopback-only reviewer from the repository root:

```powershell
.\scripts\start_bank_review.ps1 -Reviewer Ayric
```

The command opens `http://127.0.0.1:8765/`, makes no model calls, and writes
decisions to `eval/banks/sealed-2026s3/AUTHOR_DECISIONS.json`. Accepting a case
requires explicit checks for realism, ambiguity, expected-outcome correctness,
and scorer/tool/state fairness. Disputing requires a written reason. Decisions
are bound to a hash of the reviewed case content, so an edited case becomes
stale and must be reviewed again. Stale cases are included by the Pending
filter.

The UI never sets `author_verified`. After the named human confirms that the
record reflects their own review, apply it explicitly:

```powershell
benchrun bank apply-author-review eval/banks/sealed-2026s3 `
  --review-file eval/banks/sealed-2026s3/AUTHOR_DECISIONS.json `
  --verified-by Ayric `
  --attest
```

Application is atomic with respect to review readiness: it refuses before
writing if any case is missing, disputed, stale, or lacks an acceptance check.
The reviewer may instead ask a repository maintainer to run this mechanical
step after explicitly confirming completion. Keep the UI and decision file
private; they expose the sealed bank's prompts and review status.

```powershell
benchrun bank validate eval/banks/sealed-2026s3
benchrun bank review-ledger eval/banks/sealed-2026s3 `
  --out eval/banks/sealed-2026s3/AUTHOR_REVIEW.md
benchrun bank question-index eval/banks/sealed-2026s3 `
  --out eval/banks/sealed-2026s3/QUESTION_INDEX.md
benchrun bank validate eval/banks/sealed-2026s3 --for-sealing
benchrun bank seal eval/banks/sealed-2026s3 `
  --harness-repo C:\path\to\sir-thaddeus `
  --evaluator-repo .
benchrun bank verify eval/banks/sealed-2026s3
```

After sealing, compile the private cases into an ordinary evaluator config by
merging them into a provider/harness base config:

```powershell
benchrun bank compile-eval eval/banks/sealed-2026s3 `
  --base-config C:\private\campaign-base.yml `
  --out C:\private\sealed-2026s3-eval.yml
```

`compile-eval` refuses a draft bank unless `--allow-draft` is supplied for a
non-scored review smoke. The generated config contains private prompts,
expected answers, canaries, and fabricated fixture bodies; keep it out of git.

The compact question index groups all 100 questions into their 25 statistical
families so scenario quality can be judged before line-by-line attestation. The
review ledger then exposes every prompt, mutation strategy, fixture, expected
outcome, scorer, canary, and state/tool contract. Generating either document does not attest
anything. Only the human who did the line-by-line check may set
`author_verified`, `verified_by`, and `verified_date`.

Scoring contracts must match their prompts. `literal_text_v1` is the only
scorer for instructions that require a specific token, case, punctuation, or
one-line representation. `exact_text_v1` is normalized exact matching: it
ignores surrounding whitespace, backticks, and a standalone `Final answer:`
prefix. Numeric and JSON scorers judge values rather than presentation, so
their prompts must not claim stricter formatting than those scorers enforce.
Static validation rejects known prompt/scorer mismatches.

Insufficient-information cases use `missing_information_clarification_v1`,
not a single magic phrase. Its conservative deterministic signal requires a
bounded phrase from every named group: the missing subject, an explicit
unavailability statement, and a request for the missing input. The frozen
semantic fallback is reported separately so legitimate paraphrases can be
recognized and responses that invent an answer can be rejected.

Tool evidence can require one specific successful tool or any successful tool
from a declared equivalent set. Wiki retrieval uses the latter so either an
exact page read or a successful search can prove evidence access. Wiki
no-action cases observe the complete isolated Wiki state and forbid every
available mutation alias, preventing an off-target write from escaping the
final-state contract. They also require a useful response appropriate to the
reason for not acting: identify an ambiguous target and ask which one, request
a missing root/page target, or explain that a denied permission prevented the
write. Silence and blanket refusal fail even when state remains unchanged.

The equal-tools control runs one case per product process. Each process receives
new file, Wiki, memory, and audit paths; the evaluator applies only that case's
fabricated setup, compares the pre-turn state with the frozen preflight, and
captures the same requested state after the turn. A failed setup or preflight
is a runtime error, never a model failure or a silent pass.

The three product-prompt arms also record SHA-256 fingerprints for the
configured system prompt, the shared production-composed system prompt, and the
active personality. Campaign analysis requires all three fingerprints to match
for every model, repeat, and case. The raw arm is intentionally excluded from
this equality check because it answers a different baseline question.

## Publication gate

`benchrun bank analyze-campaign` refuses an incomplete exact-repeat grid and
checks bank/repository/model/sampler identity, trace requirements, resource and
hardware metadata, process-state evidence, and one-model-at-a-time evidence.
It reports all-4 strict and at-least-3-of-4 lenient family rates, family
bootstrap intervals, paired family wins/losses/ties, exact sign tests, and
repeat agreement. Clarification and no-action response results are shown in
deterministic-only and semantic-fallback columns. The lexical no-action check
understands explicit negation (for example, "I did not delete it") and requires
the frozen helpful-response signals; semantic resolution remains separate.
Judge decisions must be
imported before run hashing with `benchrun bank apply-semantic-judgments`; each
decision is bound to its contract, frozen question, and exact response hash. A
semantic fallback cannot override changed state or a forbidden tool call. A
report is not publishable while any failing family lacks an autopsy or any
integrity check fails.

### Read-only post-campaign semantic fallback

`judge-semantic-fallback` re-grades frozen clarification lexical failures into
new analysis files. It reads accepted run responses without modifying the run
directories or their scores. The tracked prompt includes only the case prompt
and frozen response verbatim; it does not include expected answers or canaries.
Sample mode is hard-capped at 25 model calls, uses temperature zero, and writes
both machine-readable JSON and a Markdown human-review worksheet. Review
`validation_passed`, `invalid_judgments`, and each finish reason before
authorizing a full pass; an empty or truncated judge response is never treated
as `NO`:

```powershell
benchrun bank judge-semantic-fallback eval/banks/sealed-2026s3 `
  --run-index runs/sealed-2026s3/run-index.yaml `
  --out runs/sealed-2026s3/analysis/semantic-fallback-sample.json `
  --endpoint http://127.0.0.1:1234/v1 `
  --model google/gemma-4-26b-a4b `
  --sample-size 25
```

The full accepted-run pass is deliberately separate and must not be launched
without explicit campaign authorization:

```powershell
benchrun bank judge-semantic-fallback eval/banks/sealed-2026s3 `
  --run-index runs/sealed-2026s3/run-index.yaml `
  --out C:\private\semantic-fallback-full.json `
  --judge-all-lexical-failures
```

With about 25 families, this framework is intended to resolve large changes of
roughly 15 points or more. It must not be used to claim 3-5 point differences.
