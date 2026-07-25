# Explicit memory tool budget v3

**Verdict: rejected at development. The precision signal repeated, but provider
calls increased; no exact repeat or validation.**

V3 replayed the original conservative memory-read tool budget on current
master. It did not include the rejected precedence expansion. The fresh
development suite contained four high-confidence personal recalls and six
writes, actions, general-knowledge, personal-chat, and ambiguity controls.

| Arm | Public | Positive activations | Negative activations | Permission prompts | Calls | p95 | Peak GPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged | 8/10 | n/a | n/a | 5 | 45 | 18,999.082 ms | 3,928 MiB |
| Candidate | 8/10 | 3/4 | 0/6 | 3 | 50 | 17,283.758 ms | 3,982 MiB |

The candidate kept nine of 60 tools on each activation, retained memory-read
capability, removed the irrelevant write permission prompts from two recalls,
and caused zero paired public losses. All six negative cases stayed off the
memory route and their per-case provider calls were unchanged.

The four intended recalls used 23 provider calls versus 18 unchanged, making
aggregate calls 50 versus 45. That is an 11% causal call regression. The lower
aggregate p95 is not contrary evidence: both arms' tail was an inactive web-
research control, so it does not measure the candidate's active-case cost.

The frozen gate forbade an aggregate call increase. No repeat or validation was
run, no thresholds were changed, and the product branch was deleted. The
useful result is narrower: the conservative route has good precision and
reduces permission noise, but it does not yet improve the complete read-only
recall workflow economically.

Artifact: `runs/explicit-memory-tool-budget-v3/development/report.json`
(`7ee7338c216fb60ccbdb7d1aa6f4b220a6d6707e8459d1dd7c14ea91dda82601`)

Product baseline: `50dde076abc33b5c5256b209036eaa3d30abe138`  
Product candidate: `7bfc6f00a9fe3ee98fcc056efefc98037f15eb92`  
Evaluator execution: `4c748e5f24dc0be014a7157b613814af039c9683`
