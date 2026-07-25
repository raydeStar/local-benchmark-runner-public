# Compact Wiki Prefetch v3 — Inconclusive After Evaluator Correction

Date: 2026-07-14 MDT  
Manifest: `experiments/manifests/everyday-state-compact-prefetch-v3.yaml`  
Current decision: inconclusive; compact code remains removed and validation v2 remains untouched

## Superseding correction

The development fixture used the nonexistent `wiki_page_patch_unique` tool in
two of twelve cases. The observed compact-versus-uncompact accuracy and
resource numbers are preserved, but they are not a clean mechanism verdict.
No compact run reached the untouched validation suite, and compact production
behavior remains deleted. Revalidation resumes with the stronger exact
uncompact candidate, not by restoring this weaker projection.

The remainder of this document records the original decision as made before
the infrastructure defect was discovered.

The experiment changed only the successful roots/tree payload shown to the
model. Full tool results remained in audit records and unique-root resolution,
and malformed JSON fell back to the full result.

| Cohort | Exact state | Valid | p50 ms | p95 ms | Calls | Tokens | Peak VRAM MB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Uncompact prefetch, pooled | 9/24 | 24/24 | 4,036 | 8,146.2 | 96 | 179,513 | 6,937 |
| Compact candidate, pooled | 8/24 | 24/24 | 4,021 | 6,546 | 95 | 165,665 | 6,929 |

Compact runs scored 4/12 and 4/12. Alternating uncompact controls scored 5/12
and 4/12. Paired comparison produced one compact win, two compact losses, and
twenty-one unchanged outcomes. Deterministic prefetch p95 was 55 ms.

The resource hypothesis was supported, but the capability hypothesis was not.
The model's remaining failures are not explained primarily by noisy state
metadata. Several consumed-suite traces show successful discovery followed by
failure to select the advertised patch/delete write, or extra read loops.

The next materially different candidate may deterministically select only the
explicitly requested, already-advertised Wiki write tool after successful
state discovery. It must not construct arguments or execute the write, must
preserve the permission boundary, and must use a new manifest. The untouched
`everyday_state_validation_12_v2` suite may be used only after that candidate
passes development without edits.
