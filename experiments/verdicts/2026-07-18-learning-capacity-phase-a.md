# Learning-capacity Phase A

## Verdict

**Infrastructure accepted; no model-capacity result.**

Phase A froze the answer-blind evaluator assets needed for a later scale-only
science adaptation experiment. Sir Thaddeus production code and behavior were
not changed. No model was loaded, no adapter was trained, no response was
generated, and no development, validation, transfer, mutation, or oracle
outcome was consumed.

## Frozen assets

| Role | Suite | Count | Fingerprint |
| --- | --- | ---: | --- |
| Training | `learning-capacity-train-512-v1` | 512 | `963648534ad9f56a6409cc1b6c59edc04e9960850c7f3f54ef1d0c6f4e7c34cc` |
| Development | `learning-capacity-dev-120-v1` | 120 | `0808848843921f11a5163364717ef30a2f44290cb0848d640f26c0275e1084b8` |
| Mutations | `learning-capacity-mutations-12-v1` | 12 | `9e69471aa21cfa13c900e724ffc5c66e24f19e8940663e7b1837e19baa8d2e4a` |
| Gold evidence | `learning-capacity-gold-evidence-30-v1` | 30 | `a4b26352cfccd5af7465848138d8a5d55ee77ac5569e2f0298b896dfb80f54ea` |
| Validation | `learning-capacity-validation-300-v1` | 300 | `3cb2b925e4ba5432f6173871742ffca2e87c14efbc0aeca7e3cab684b1b42ce6` |
| Transfer | `learning-capacity-cross-benchmark-60-v1` | 60 | `a6b7f521a75e8c37e03d7e310d3b47028db29bef385a61801feb6050cfce8f97` |

The real MMLU-Pro cache contained a duplicate normalized question. Selection
now deduplicates by question content as well as source identity, across both
development and validation, before freezing the balanced categories. A focused
regression test covers this case.

Before any Phase B model call, the first training-data reconstruction found an
additional infrastructure issue: the answer-free SciQ selector had not required
a nonempty human support passage. Phase A revision 2 now excludes incomplete
support rows and refreezes only the still-unconsumed training and gold-evidence
selections. Development, mutations, validation, and transfer are unchanged;
no model or holdout outcome was consumed by the correction.

## Historical aggregate

The preparation runner summarized only the already-consumed 30-item evidence:

| Arm | Strict | Correct top 3 | Mean correct rank | Mean correct margin |
| --- | ---: | ---: | ---: | ---: |
| Native base | 8/30 | 17/30 | 3.80 | -0.601 |
| Answer only | 8/30 | 17/30 | 3.77 | -0.581 |
| Full support | 10/30 | 18/30 | 3.77 | -0.418 |
| Concise evidence | 9/30 | 18/30 | 3.73 | -0.425 |

Full support had three paired wins and one loss against its v1 native control;
the exact two-sided sign-test probability was `0.625`. Concise evidence had two
wins and one loss against its v2 native control (`p = 1.0`). The two candidates
are never paired across historical cohorts. These are useful directional
diagnostics, not promotion evidence. The ignored aggregate report hash is
`c28d9c432c172e8d16f4de87e0d4b989b3b571b5c34cfa1975f54eb140e36356`.

## Timing and verification

Using the slower compatible historical per-unit rate and the frozen `1.20`
safety factor:

| Planned Phase B invocation | Estimated wall time | Cap | Result |
| --- | ---: | ---: | --- |
| Matched two-arm adapter training | 417.49 s | 600 s | Pass |
| Three-arm development scoring | 502.73 s | 600 s | Pass |

This is a dry linear estimate, not a hot benchmark. It made zero model,
generation, or training calls. Phase B must record measured timings and stop an
invocation at the frozen cap.

Verification:

- Focused tests: `19 passed`.
- Complete evaluator suite: `343 passed, 1 skipped`.
- Ruff: all changed Python files passed.
- Expected answers: absent from all six tracked selection manifests.
- Product code: unchanged and scanned for both Phase A canaries.
- Holdout outcomes consumed: zero.

Commands:

```powershell
.\.venv\Scripts\python.exe scripts\prepare_learning_capacity_phase_a.py --product-repo C:\Users\example\Source\Repos\sir-thaddeus --write-manifests
.\.venv\Scripts\python.exe -m pytest
ruff check src scripts tests
```

## Next gate

Phase B may be predeclared, but it has not begun. Its manifest must freeze the
base artifact, teacher, two matched 512-example training arms, optimizer and
LoRA topology, seed, scoring order, ten-minute stop conditions, and rollback
before either adapter is trained. A Phase A pass does not predetermine the Phase
B verdict.
