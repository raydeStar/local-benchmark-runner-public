# Multi-domain capability rehearsal low-rate v1

## Verdict

**Rejected as non-reproducible. Do not run transfer or tune again against the
same development slices.**

This candidate changed exactly one variable from the preceding 64-record
rehearsal experiment: QLoRA learning rate decreased from `2e-4` to `5e-5`.
Dataset, order, adapter rank, steps, seed, model, prompts, and gates were frozen.

| Run | Native base | Adapted | Delta | Validity | Wins / losses | Wall |
|---|---:|---:|---:|---:|---:|---:|
| Development 1 | 2/12 | 5/12 | +3 | 6/12 -> 11/12 | 3 / 0 | 105.71 s |
| Exact repeat | 2/12 | 3/12 | +1 | 6/12 -> 8/12 | 2 / 1 | 104.85 s |

The first run met the manifest gate. The original runner return code was false
only because of an undeclared last-batch-versus-first-batch loss comparison;
that verdict bug was corrected without changing the model or scores. The exact
repeat then failed the actual declared gate, so the candidate is rejected and
mixed transfer is not authorized.

## Campaign stop

This is the third valid rejection in the learning sequence:

1. Science rationale adaptation reproduced a large domain gain but lost mixed
   transfer.
2. Multi-domain rehearsal reproduced a smaller domain gain but lost mixed
   transfer more severely.
3. Lower-strength rehearsal failed exact reproduction.

The earlier teacher-preparation failure was infrastructure-blocked and does not
count. The next campaign should begin with a fresh hypothesis and disjoint
validation plan rather than another hyperparameter adjustment on these slices.

No Sir Thaddeus behavior changed, and this adapter must not be merged or deployed.
