# Audited local-read recovery v3

**Verdict: rejected by the frozen development gate, retained unmerged for
review. Do not rescore the consumed suite.**

V3 executed one deterministic corrective read through the existing permission,
audit, argument-validation, and MCP boundary. It gained one strictly verified
case over unchanged Thaddeus, lost none, activated on exactly the two intended
positives, and stayed inactive on all eight other cases.

| Arm | Strict | Valid | Activations | Model calls | Tool calls | Tokens | p50 | p95 | Peak VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Unchanged Thaddeus | 0/10 | 10/10 | n/a | 36 | 3 | 30,124 | 1,678 ms | 2,849 ms | 3,513 MiB |
| Candidate V3 | 1/10 | 10/10 | 2 positive, 0 negative | 32 | 6 | 29,880 | 1,095 ms | 5,255 ms | 3,497 MiB |

The overall p95 gate failed because one **inactive** exact-missing-path negative
took 5,255 ms. The active file case fell from 1,851 to 600 ms and the active
Wiki case from 755 to 641 ms; each also used two rather than three model calls.
Those diagnostics do not override the frozen overall gate.

## Outcome details

- File: the model-added `local/files/` path failed; the audited recovery read
  the one explicit safe relative path and returned `Nadia Quill`. This case was
  fully verified and is the one strict paired win.
- Wiki: the guessed page ID failed; the audited recovery searched the unique
  public page label, received one successful local result, and returned the
  exact expected `ORCHID-731` answer.

The Wiki case still failed the frozen verified-outcome score because that item
required `wiki_roots_list`, `wiki_tree_get`, and a successful `wiki_page_read`.
The candidate used `wiki_search`, which was allowed and returned the correct
local evidence, but did not satisfy that prescribed sequence.

Changing the consumed scorer now would be benchmaxxing. The honest next choice
is either to delete the candidate under the frozen gate or retain it while a
separate, predeclared, fresh route-agnostic local-evidence validation is designed.
Such validation must use new paths, labels, entities, and answers and must never
reinterpret this 1/10 run as a 2/10 pass.

Artifact:
`runs/20260718-025458-local-read-recovery-v3-dev-r1-candidate-candidate-harness/run.json`

Product baseline: `e3a1d17f1a1cd1a119b4c2d919572ff61c9c5aa6`  
Product candidate: `91665d3c228e8a82271ed5f2ac341697cbc8fc3b`  
Evaluator execution: `88bce27`

## Final adjudication

The later fresh, predeclared route-agnostic validation rejected V3. It confirmed
four verified positive gains with no paired losses, but V3 also activated on an
exact-missing-file negative and reduced validity to 11/12. The product branch
was therefore removed under the frozen rollback rule. See
`experiments/verdicts/2026-07-17-local-read-route-agnostic-validation-v1.md`.
