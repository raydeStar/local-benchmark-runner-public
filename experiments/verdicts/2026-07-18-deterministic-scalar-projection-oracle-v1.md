# Deterministic Scalar Projection Oracle V1

**Verdict: rejected; zero corrections; implementation removed.**

The evaluator-only oracle tested whether one unambiguous numeric scalar already
returned by a successful `calculator` or `python_eval` call could repair the
four deterministic-compute failures in the frozen everyday-outcome discovery
run. It made no model or tool calls and read no expected answer, scorer, task
identifier, tool argument, or model-draft content when selecting a scalar.

| Run | Source | Oracle | Compute | Wins/losses | Activations |
|---|---:|---:|---:|---:|---:|
| Development | 9/20 | 9/20 | 0/4 | 0/0 | 1 compute, 0 non-compute |
| Exact repeat | 9/20 | 9/20 | 0/4 | 0/0 | 1 compute, 0 non-compute |

Both runs preserved 20/20 validity and were identical in case outputs,
activation decisions, and correctness. Incremental model and tool calls were
zero. Focused fail-closed mutations passed 4/4.

## Interpretation

This falsifies the simple finalization hypothesis. One scalar was projected but
did not become correct. A second case already exactly matched its successful
tool scalar and still failed. The other two cases had, respectively, a
non-scalar result and no successful tool. Therefore the cluster includes
upstream expression/program construction, wrong-but-successful results, result
shape, and tool selection—not merely verbosity around a correct answer.

The earlier forced-calculator oracle already showed the same broader boundary:
forcing the tool reduced GSM1k from 8/10 raw to 3/10, because tool availability
does not solve translation into the correct expression. Do not weaken the
promoted answer-only evidence projection, add blind numeric extraction, or
retry forced calculator routing from this evidence.

## Integrity and rollback

- The immutable source and both derivations were preserved by SHA-256.
- The oracle generated and inferred no answer; it only projected a tool scalar.
- It activated on zero of sixteen non-compute controls.
- Production code and behavior were never changed.
- The rejected evaluator implementation and its CLI/tests were removed; only
  this manifest, verdict, and ignored immutable artifacts remain.

Artifacts:

- Development: `runs/20260718-232254-deterministic-scalar-oracle-r1/run.json`
  (`a0d18f025d8d8513b573a01770d168f1b930a3b7b2dba471ff27f60df6cec4e0`)
- Repeat: `runs/20260718-232255-deterministic-scalar-oracle-r2/run.json`
  (`961cc900195114777f7dc87d5f22accac4b7001e8875d5d02ca99e52f509fcc2`)
