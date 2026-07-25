# Selective science adapter cross-benchmark v1

## Verdict

**Reproduced positive diagnostic; inconclusive for production promotion.**

The unchanged optional science adapter was evaluated on 30 candidate-unseen
MMLU-Pro natural-science questions: ten each from biology, chemistry, and
physics. The entire suite used one explicit specialist mode. There was no
automatic classifier, item-level route change, stronger model, retraining, or
Sir Thaddeus production modification.

MMLU-Pro has historical aggregate runs in this repository. These exact adapter
outputs were new, but this is not an untouched benchmark or leaderboard claim.

## Repeated results

| Run | Native base | Specialist | Delta | Validity | Wins / losses | Wall | Peak reserved |
|---|---:|---:|---:|---:|---:|---:|---:|
| First | 0/30 | 4/30 | +4 | 3/30 -> 8/30 | 4 / 0 | 192.95 s | 1172 MB |
| Exact repeat | 0/30 | 4/30 | +4 | 3/30 -> 8/30 | 4 / 0 | 176.06 s | 1172 MB |

The category result reproduced exactly:

| Category | Native base | Specialist | Delta |
|---|---:|---:|---:|
| Biology | 0/10 | 2/10 | +2 |
| Chemistry | 0/10 | 0/10 | 0 |
| Physics | 0/10 | 2/10 | +2 |

Both runs cleared the predeclared positive-signal gate of at least +3/30, four
wins, no more than two losses, non-decreasing validity, mutation non-regression,
and bounded resources.

## Integrity and limitations

Six deterministically selected items received option-order rotation with the
expected answer index moved to follow the same option text. Both base and
specialist scored 0/6 strict and 0/6 valid twice. This satisfies the frozen
non-regression gate, but it provides no positive robustness evidence.

The absolute specialist result is 4/30 with only 8/30 parse-valid answers. The
adapter was trained to produce a declared final-answer format, so the gain may
combine better response-contract compliance with changed answer selection. The
aggregate evidence cannot attribute how much is knowledge rather than format.

The parent OpenBookQA experiment remains rejected for promotion because it
missed its fresh +6/40 and paired-loss gates. This diagnostic shows that its
directional signal is not wholly OpenBookQA-local; it does not retroactively
change that verdict or authorize deployment.

## Next decision

Do not consume a larger benchmark or tune against these questions. The next
informative experiment is a separately predeclared, format-independent
answer-selection control using the unchanged base and adapter. Its purpose
would be attribution—knowledge selection versus final-answer formatting—not a
new route or another attempt to pass this consumed gate.

Preserve both summary hashes and this verdict. No Sir Thaddeus or LM Studio
behavior changed.
