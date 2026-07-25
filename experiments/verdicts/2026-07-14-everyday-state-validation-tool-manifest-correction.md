# Everyday-State Tool-Manifest Correction

Date: 2026-07-14 MDT  
Classification: evaluator infrastructure failure; affected mechanism verdicts inconclusive

Two cases in each newly added twelve-case Wiki validation slice declared
`wiki_page_patch_unique` as both allowed and required. Sir Thaddeus's canonical
production manifest exposes `wiki_page_patch_selection`; the former name does
not exist and is not an alias.

The harness did not advertise the unknown tool, but the evaluator accepted the
final-state observation as valid. Consequently, runs against
`everyday_state_validation_12_v1` could not complete the two patch cases as
specified, and their aggregate calls, tokens, latency, and correctness cannot
be used for promotion or rejection.

## Affected evidence

- Deterministic prefetch v2 validation: preserved as observed, reclassified
  from rejected to inconclusive. Its original six-case development evidence is
  unaffected because that suite used `wiki_page_patch_selection`.
- Compact prefetch v3 development: preserved as observed, reclassified from
  rejected to inconclusive. Compact product behavior remains removed.
- Validation v2: never run. Its corrected form remains an untouched holdout.

## Correction

- Both twelve-case slices now use `wiki_page_patch_selection`.
- The evaluator now resolves every allowed and required tool against the
  production `ToolManifest.cs` before a harness run. Unknown tools fail the run
  as infrastructure errors before model inference.
- Expected states, prompts, entities, observations, and scoring were not
  changed.

Corrected fingerprints:

- Config SHA-256: `dd2b02e3fee38cdd35a893a71e8976b586a2029000c789340c35e9a86ec0acc3`
- Validation v1 public slice: `37348345bc334ddfa4e791d5181eda70cf1a006222c3c2f930593207bca9cb9b`
- Validation v1 tool manifest: `5171c074e409d06ef79533b14e0a9bfb7c301316bc0fa5f89f98d6d4f49ad8ea`
- Validation v2 public slice: `785e633936e8dd3669dd1403fd0ebbb49689735b054c837cb0238e4c835e9ceb`
- Validation v2 tool manifest: `3ae08b64c3e592a975e0ff72974f9c522560af7792825bb86b9d5fa7deb60d61`
