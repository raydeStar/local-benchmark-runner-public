# Tool-integrated contract verification V2 verdict

**Verdict: rejected.**

V2 changed one variable: the forced verification round's maximum output was
reduced from the normal 2,048-token budget to 384 tokens. On a fresh ten-item
slice excluding all 30 prior development items, it was behaviorally identical
to uncapped V1:

| Arm | Strict | Paired vs unchanged | Tokens | p50 | p95 |
|---|---:|---:|---:|---:|---:|
| Unchanged | 2/10 | - | 15,142 | 558 ms | 11,881 ms |
| Uncapped V1 | 4/10 | 2-0-8 | 20,694 | 1,170 ms | 14,887 ms |
| Capped V2 | 4/10 | 2-0-8 | 20,688 | 1,154 ms | 14,970 ms |

V2 and V1 had zero paired differences. V2 saved six aggregate tokens, not the
predeclared 20%, and p95 was slightly worse rather than 30% better. Both made
zero executable tool calls. The evidence indicates LFM's ignored forced-tool
response was already below 384 tokens, so this cap did not target the actual
tail-latency source.

Delete V2 after preserving this ledger. Keep V1 unmerged as the reproducible
accuracy signal. Do not repeat V2, run Qwen, or touch holdouts. The next
candidate should be a distinct single-pass arithmetic reasoning scaffold, not
another token-limit adjustment.
