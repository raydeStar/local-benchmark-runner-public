# User-Derived Everyday Scorecard Preparation V1

## Verdict

**Infrastructure ready; waiting for the private forty-request cohort.** The
evaluator can now convert an owner-reviewed, manually exported intake into a
private executable configuration and a separate answer-blind selection
manifest. It does not collect requests automatically, and no real request was
invented merely to fill the scorecard.

This phase made zero model calls, changed no Sir Thaddeus files or behavior,
used no external search, and consumed no development, validation, confirmation,
or temporal holdout outcomes.

## What is now enforced

- Raw prompts, fixtures, tool contracts, and expected outcomes stay under the
  ignored `runs/` directory when stored inside the evaluator repository.
- Every record attests to manual export, owner review, de-identification, no
  secrets, and no direct identifiers.
- A conservative scanner rejects common emails, phone numbers, government IDs,
  payment-like numbers, IP addresses, home-directory identities, access tokens,
  bearer credentials, and credential-bearing query strings.
- Opaque task IDs and normalized prompts must be unique.
- Capture dates must fall inside the declared source window.
- The chronological candidate count must equal selected tasks plus logged
  exclusions; difficulty-based cherry-picking is not permitted.
- The default gate requires exactly forty eligible tasks.
- Tasks use local replay or captured evidence and require an independently
  checkable response or observed-state scorer.
- Every allowed, required, required-any, and forbidden tool must exist in the
  current production manifest.
- The generated private config must validate through the existing evaluator
  schema before it is written.
- The answer-blind selection contains only opaque IDs, categories, capabilities,
  risk, replay policy, verification type, prompt hashes, aggregate counts, and
  sampling metadata.

Automated scanning is a backstop, not proof that a prompt is anonymous. Owner
review remains mandatory because names, organizations, and contextual identity
cannot be detected reliably with regular expressions.

## Collection boundary

The first cohort is deliberately narrow: forty chronological,
local-replayable, non-coding everyday development requests. Exclusions such as
coding work, benchmark administration, duplicates, consent withdrawal, or an
unreplayable sensitive action must be logged by source ordinal and reason.
Categories are assigned after selection and do not impose quotas.

This design avoids presenting a stratified synthetic mix as observed user
prevalence. The forty-task cohort is only a failure-discovery instrument. The
eventual 80-percent claim still requires a broader frozen sample, prevalence
weights derived from reviewed requests, disjoint validation, and a temporal
holdout.

## Usage

Copy the two synthetic examples into ignored `runs/`, replace the example rows
with forty manually reviewed records, update the source window and exclusion
ledger, and run:

```powershell
benchrun everyday-prepare `
  --collection runs\everyday-user-dev-40-v1.collection.yaml `
  --input runs\everyday-user-dev-40-v1.intake.jsonl `
  --repo-path ..\sir-thaddeus `
  --config-out runs\everyday-user-dev-40-v1.yml `
  --selection-out runs\everyday-user-dev-40-v1.selection.json
```

The command only validates and prepares files. It does not contact LM Studio or
launch Sir Thaddeus. Review the selection manifest before freezing it under
`experiments/suites/`; then create a separate execution manifest with raw,
same-prompt direct, and unchanged-harness controls. Mutable intake must never be
run as promotion evidence.

## Verification

- Focused scorecard, integrity, and CLI tests: `24 passed`.
- Full evaluator suite: `390 passed, 1 skipped`.
- Python compilation: passed.
- CLI help and option wiring: passed.
- Product behavior changes: none.
- Model calls: zero.

The manifest records canonical LF/UTF-8 hashes for the new implementation,
examples, and focused tests. The example intake intentionally contains only two
synthetic rows, so it cannot pass the default forty-item preparation gate.
