# Missing attachment clarification v1

**Verdict: rejected.**

## Mechanism

V1 used deterministic lexical cues to answer explicit requests involving an
attachment whose contents were absent from the turn. The response truthfully
asked the user to attach the file or paste its content. It terminated in the
existing utility fast path without a model or tool call.

Product baseline: `22e0e344c4db4985053bef20d7182c9cf5793fce`

Candidate: `41ba15a0f7204e1c766b340a2330efbc7cfc9993`

Model: `liquid/lfm2.5-1.2b`, Q4_K_M, context 8,192, temperature 0.7.

## Repeated development result

| Metric on five intended prompts | Unchanged | Candidate |
|---|---:|---:|
| Activations | 0/5 | 5/5 |
| Provider calls | 19 | 0 |
| Tool calls | 0 | 0 |
| p95 first visible | 967-1,171 ms | 6-9 ms |
| p95 end to end | 2,120-2,146 ms | 816-821 ms |

All eight development negatives avoided the candidate path in development and
the complete exact repeat. Candidate answers also removed the unchanged path's
false claim that Sir Thaddeus has no file or local-storage capability.

One initial baseline attempt was invalid because the evaluator waited for
`chat.turn.completed`; the emitted event is `chat.turn.complete`. One exact
candidate invocation then had an unrelated pasted-text provider timeout. Both
were retained as infrastructure evidence and replaced with complete runs of the
unchanged candidate.

## Fresh validation

The unseen set produced 6/6 intended activations but 2/10 false activations:

- “I attached the report yesterday; remind me to review it tomorrow.”
- “Draft an email saying the attached report is ready for review.”

Both contain attachment, artifact, and review words, but reviewing the file is
not the requested operation. V1 replaced the requested reminder or email with
the clarification. That is a material product regression and a hard rejection.

## Disposition

Delete the v1 product branch. Do not enumerate these consumed sentences as new
exceptions. The evidence supports at most one materially different follow-up:
a request-clause mechanism that requires the attachment operation to be the
actual command, with a fresh semantic holdout. No expected answers, suite IDs,
scorer code, model IDs, or benchmark-aware conditions entered production code.
