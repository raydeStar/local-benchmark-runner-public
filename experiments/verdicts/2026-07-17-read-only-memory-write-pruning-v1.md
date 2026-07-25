# Read-only memory write pruning v1

**Verdict: rejected after development; no repeat or validation consumed.**

## Mechanism

For conservative explicit personal-memory recall, remove only tools registered
as `MemoryWrite` before the first model call. Keep memory reads and every other
capability unchanged. Explicit store, update, and delete requests retain the
unchanged tool surface.

Product baseline: `45bb532f07c5dd08038ec172261ab37c9f35c9df`

Candidate: `42e3b16abfdc24b4a6fefe242cad2595d24ca56a`

Model: `liquid/lfm2.5-1.2b`, Q4_K_M, LM Studio held at 16,384 context,
temperature 0.7, one concurrent request. The exact original 8,192-token
provider configuration was restored.

## Development result

| Arm | Non-stub checks | Calls | Permission prompts | p95 first visible | p95 end to end | Peak GPU |
|---|---:|---:|---:|---:|---:|---:|
| Unchanged | 5/6 | 36 | 1 | 16,321 ms | 19,392 ms | 3,289 MiB |
| Candidate | 5/6 | 31 | 0 | 12,091 ms | 15,157 ms | 3,271 MiB |

Activation was exact. All three candidate read-only turns advertised 61 tools
instead of the baseline's 64; all three store/update/delete controls stayed at
64. Static tests independently prove the removed definitions are the three
registered MemoryWrite tools and that mixed file/web capabilities remain.

The candidate nevertheless failed its predeclared primary gate. The unchanged
arm made zero MemoryWrite selections and raised zero MemoryWrite permission
prompts on the three intended turns, so there was no targeted failure to
eliminate. Its one permission prompt was `file_list`, which the candidate did
not remove.

The apparent mixed-file speedup is not valid task-success evidence. The
unchanged arm was denied `file_list`, and the candidate never called it; both
answers still asserted file contents. The generic non-stub contract therefore
overstates correctness and cannot be used to promote the result.

## Useful off-primary observation

The candidate actually executed `memory_retrieve` on 3/3 recall turns versus
1/3 for the unchanged arm. This single-run direction is interesting but was
not the primary hypothesis and cannot be promoted post hoc. A distinct future
experiment may predeclare deterministic first-round memory-read selection
while leaving the complete capability surface available.

No benchmark identifiers, expected answers, scorer imports, model-specific
branches, or stronger-model calls entered production code. The product branch
is deleted; ignored raw artifacts and this verdict remain in the evaluator.
