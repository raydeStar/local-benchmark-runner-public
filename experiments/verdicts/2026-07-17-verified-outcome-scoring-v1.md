# Verified outcome scoring v1

**Verdict: evaluator infrastructure accepted; no product behavior changed.**

## Why this was necessary

The read-only memory-pruning experiment exposed a measurement failure: a
generic non-stub response could look successful even when no successful tool
result grounded the assistant's claim. That did not change the experiment's
rejection, but it made the score unsuitable for choosing another product
mechanism.

This evaluator-only change separates four layers:

1. the model selected the required tool and avoided forbidden tools;
2. every required tool produced at least one observed successful result;
3. the response contract or independently observed final state matched; and
4. all required layers jointly establish a verified outcome.

A tool call without a paired result is unresolved, not successful. Sir's rubric
metrics remain visible diagnostics, but they no longer replace deterministic
outcome metrics in a harness run record.

## Verification

- Focused tests: `38 passed`.
- Full evaluator suite: `270 collected`, all runnable tests passed, with two
  intentional integration skips.
- Ruff: all checks passed.
- Frozen artifact replay preserved a successful calculator control as
  selection `1`, execution `1`, response `1`, verified outcome `1`.
- The same replay identified failed `wiki_page_create_by_name` and
  `wiki_page_update_by_name` calls as selected but not successfully executed.

The replay source is the immutable run recorded at
`runs/20260716-232249-phase3-tool-semantic-baseline-v1-oracle-menu-valid-r1-harness-full/run.json`
with SHA-256
`57382789e0e152465977c0ef20c670fca182e1eef131f7031bf92f26c423239f`.

## Scope and next decision

No Sir Thaddeus source, prompt, route, permission policy, memory behavior, or
user-visible response changed. This change does not improve a benchmark score;
it prevents future capability experiments from earning credit for plausible
claims that lack execution evidence.

The next product candidate must be selected from a repeatable failure cluster
under these stricter layers. Do not resume phrase-level memory heuristics or
tool pruning merely because they reduce calls.

## Revision 2 correction

The first frozen replay also exposed a parser gap after v1 merged: Sir's file
tool can report a documented plain-text `Error: ...` result while leaving the
separate transport-error field null. V1 therefore still labeled one access-
denied file result successful. Revision 2 adds fail-closed recognition for that
product contract and structured `ok`, `success`, `status`, and `error` fields.
An `Error:` line embedded later in valid file content remains successful.
The corrected suite collected `275` tests; all runnable tests passed with two
intentional integration skips, and all `35` focused parser/contract tests passed.
Frozen replay now classifies the successful file read as `true` and the access-
denied file read as `false`.
