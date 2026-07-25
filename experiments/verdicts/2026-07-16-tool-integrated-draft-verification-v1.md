# Tool-integrated draft verification v1

## Verdict

**Rejected as a valid no-op.** LFM 1.2B scored 6/10 in both the unchanged and
candidate harness arms, while the candidate executed zero `python_eval` calls.
The narrow detector required the unsanitized draft's last line to be a bare
number or exact labeled numeric result, and none of the ten drafts activated it.

| LFM arm | Strict | Valid | Model calls | Tool calls | P50/P95 ms |
|---|---:|---:|---:|---:|---:|
| Raw | 0/10 | 10/10 | 10 | 0 | 77.5/346 |
| Unchanged harness | 6/10 | 10/10 | 20 | 0 | 652/4,304 |
| Candidate harness | 6/10 | 10/10 | 20 | 0 | 1,302.5/15,763 |

Paired candidate-versus-unchanged outcomes were two wins, two losses, and six
unchanged. With no mechanism activation, those changes are output variance and
cannot be attributed to tool verification.

The first candidate invocation was an infrastructure failure caused by a
missing runtime restore. It made zero model calls and does not count as a
behavioral rejection.

No expected answers, scorer predicates, or hidden holdouts were inspected while
implementing the candidate. A v2 candidate may change only the generalized
pre-sanitized draft-shape detector and must be predeclared before execution.
