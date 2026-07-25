# Prepermission no-op validation v1

**Verdict: rejected at development; delete the product candidate.**

## Mechanism

Move fatal schema validation before direct permission checks and recognize an
empty JSON array encoded inside a required string only when that parameter's
own schema explicitly describes a JSON array. Return the existing structured
`invalid_arguments` result without calling the permission gate, interceptor, or
MCP server.

Product baseline: `45bb532f07c5dd08038ec172261ab37c9f35c9df`

Frozen candidate: `6bb0b3e159a9efe6169217d0c529d0c36a804822`

Both live arms used the same continuously loaded 16,384-token
`liquid/lfm2.5-1.2b` Q4_K_M instance. The exact original 8,192-token provider
configuration was restored afterward.

## Development result

| Arm | Public contracts | Permission prompts | Provider calls | p95 end to end | Peak GPU |
|---|---:|---:|---:|---:|---:|
| Unchanged baseline | 2/3 | 0 | 14 | 2,998.085 ms | 3,197 MiB |
| Candidate | 1/3 | 1 | 15 | 4,262.168 ms | 3,178 MiB |

The narrow static behavior worked: `memory_store_facts` with `factsJson=[]`
returned `invalid_arguments` before permission or MCP execution, while a
nonempty encoded array still reached the permission gate.

The end-to-end behavior failed. After seeing the retriable error, the 1.2B
model tried `memory_update_fact` twice, eventually invented a nonexistent
preferred-language fact, raised a permission prompt, and answered with a
permission complaint instead of the required empty-memory response. The
unchanged baseline recovered through a read-only `memory_retrieve` call and
answered correctly without a permission prompt.

## Integrity and disposition

No model IDs, suite IDs, expected answers, scorer imports, or benchmark-aware
conditions were added to product code. The candidate used only tool-schema
metadata and the existing structured error contract.

This is a clear loss on the predeclared primary metric, public correctness,
provider calls, and latency. No exact repeat or validation was consumed. Do not
tune v1 against this run. Delete the product branch and retain only the
manifest, ignored raw artifact, hash, and verdict.
