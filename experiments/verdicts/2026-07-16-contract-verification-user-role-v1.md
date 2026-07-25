# Contract verification user-role V1 verdict

**Verdict: rejected; campaign pause triggered.**

The candidate changed only the verifier follow-up role from `system` to `user`
after the assistant draft. The first candidate invocation was excluded as an
infrastructure failure because runtime restore assets were absent; it made zero
model calls. After restoring and rebuilding, the valid result was:

| Arm | Strict | Valid | Tool calls | Tokens | p50 | p95 |
|---|---:|---:|---:|---:|---:|---:|
| Unchanged | 3/10 | 9/10 | 0 | 13,783 | 436 ms | 2,795 ms |
| System-role V1 | 4/10 | 10/10 | 0 | 16,876 | 595 ms | 4,291 ms |
| User-role candidate | 4/10 | 10/10 | 0 | 16,876 | 615 ms | 6,235 ms |

User-role and system-role V1 were correctness-identical on all ten items and
both executed zero tools. The role change therefore missed the 6/10 activation
gate, did not improve V1 accuracy, and worsened tail latency.

Delete the user-role branch and preserve retained V1 unmerged. This is the
third consecutive valid follow-up rejection after V1 (token cap, one-pass
scaffold, role correction), so the current campaign pauses for review. No
holdout, validation, confirmation, or stronger-model escalation is authorized.
Expected answers were not inspected.
