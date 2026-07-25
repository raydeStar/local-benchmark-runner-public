# Private user export import preview v1

## Verdict

**Accepted as evaluator infrastructure.** This is not a product mechanism,
benchmark improvement, or harness-capability result.

## What changed

The evaluator now has an offline `everyday-import` command that requires an
explicit owner-confirmation flag and an explicitly supplied file. It supports
ChatGPT and Claude conversation JSON plus conservative generic JSON/JSONL, CSV,
HTML, and role-marked text parsing.

Only explicitly user/human-authored messages are retained. Assistant, system,
and tool messages are discarded. For ChatGPT mapping exports, only the active
path ending at `current_node` is imported, excluding abandoned branches. Raw
candidates written inside this repository must remain under ignored `runs/`.
The separate preview summary contains hashes and aggregate metadata, not
message text or the source filename.

Imported messages remain private, unreviewed, and potentially sensitive. The
command does not de-identify, approve, score, upload, or make model calls.

## Evidence

- Baseline evaluator: `9c83e9de04ab6ae901be2f5a6c67ce636eb6c1aa`
- Product baseline: `e5ffb45e3e9a142531c3e3a73b37c7c1d1866fc3`
- Focused: `.\.venv\Scripts\python.exe -m pytest tests/test_everyday_export_import.py -q`
  - `12 passed`
- Full: `.\.venv\Scripts\python.exe -m pytest -q -ra`
  - `402 passed, 1 skipped`
  - The skipped test is the explicitly gated real Sir Thaddeus integration smoke.
- Static: `ruff check src/benchrun/everyday_export_import.py src/benchrun/everyday_scorecard.py src/benchrun/cli.py tests/test_everyday_export_import.py`
  - Passed
- Model calls: `0`
- Private messages imported during development: `0` (synthetic fixtures only)

## Next gate

The owner supplies an export and authorizes local processing. The preview can
then reduce manual transcription, but a human must review and de-identify the
candidates and author deterministic outcome scorers before freezing the first
real-request development cohort.
