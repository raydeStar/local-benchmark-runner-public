# Explicit format contract headroom v1

## Verdict

**Rejected before product implementation.** The primary LFM 1.2B harness
cohort produced only two detectable violations across two generalized contract
kinds. The frozen gate required at least three distinct kinds, so a new repair
stage is not justified by the observed LFM evidence.

## Fixed-model result

| Arm | Applicable prompts | Contracts | Prompts violated | Violations |
|---|---:|---:|---:|---:|
| LFM raw | 9 | 16 | 2 | 2 |
| LFM same-prompt direct | 9 | 16 | 1 | 1 |
| LFM unchanged harness | 9 | 16 | 2 | 2 |

The unchanged LFM harness violations were one word-range failure and one exact
numbered-section failure. That is insufficiently broad evidence for a
general-purpose failure-triggered repair mechanism.

## Secondary control

Qwen 2B was evaluated only as a cross-model generalization control. Its
unchanged harness had four violations across four kinds. This does not count as
an improvement and did not authorize product work because LFM 1.2B was the
predeclared primary subject.

## Integrity and disposition

- The diagnostic read only public prompts and model responses.
- It did not read expected answers, correctness labels, scorer fields, or
  hidden holdouts.
- No production code or prompt was changed.
- The reusable answer-blind diagnostic remains evaluator-only.
- The next experiment must compare unchanged and candidate Thaddeus using the
  exact same LFM artifact and sampling configuration.

Artifacts are ignored under `runs/explicit-format-contract-headroom-v1/` and
are identified by hashes in the manifest.
