# Explicit memory precedence v2

**Verdict: rejected.**

## Question

Could an already-recognized explicit personal-memory read safely outrank
incidental web and local-business signals while explicit actions retained their
normal routes?

Product baseline: `22e0e344c4db4985053bef20d7182c9cf5793fce`

Candidate: `02698a466286e0fd68d2c74aad851ab26f34abab`

Model: `liquid/lfm2.5-1.2b`, Q4_K_M, LM Studio context 8,192,
temperature 0.7, one concurrent request.

## Development and repeat

| Run | Public checks | Fully attributed | Calls | Overflows | Memory tools | p95 first visible | p95 end to end |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged development | 13/15 | 14/15 | 42 | 1 | 60 | 2,138 ms | 3,990 ms |
| Candidate development | 14/15 | 15/15 | 46 | 0 | 9 | 2,159 ms | 3,940 ms |
| Unchanged repeat | 13/15 | 14/15 | 42 | 1 | 60 | 1,252 ms | 3,939 ms |
| Candidate repeat | 14/15 | 15/15 | 44 | 0 | 9 | 1,249 ms | 3,907 ms |

The candidate cleared both early gates with one paired win, zero losses, no
overflow, and no p95 end-to-end regression.

## Fresh semantic validation

The consumed v2 set mixed eight personal-recall requests containing incidental
business/web words with ten fresh negative controls. Negatives combined recall
language with memory writes, explicit research, browse, news, file, screen, and
system actions, plus ordinary conversation, general knowledge, and ambiguity.

- 6/8 intended prompts activated the 9-tool memory route.
- 4/10 negative prompts incorrectly activated the memory route.
- Browse, file, research, and system requests lost their explicitly requested
  capability surface.
- One intended closing-times prompt still took the 21-tool deep-dive route.
- No provider context-overflow marker appeared.

The first validation launch hit its outer 180-second process timeout after 17
threads and is infrastructure-only evidence. The second launch exited normally,
although three heavy controls did not produce a final assistant response before
their per-turn deadline and one positive exposed an interim runtime stub. None
of those incomplete responses is needed for the verdict: four complete
`chat.footman.decision` traces independently violate the predeclared hard gate.

## Interpretation

V2 demonstrates why simple precedence is unsafe for overlapping intent. The
memory detector was exact, but its action vetoes depended on separate heuristic
recall. Combined natural-language requests escaped those vetoes, so prioritizing
memory removed tools the user explicitly asked to use.

Do not create a holdout-tuned v3 by enumerating the failed phrases. Retain the
more conservative v1 as unmerged research, stop this precedence mechanism
family, delete the v2 product branch, and preserve only this evaluator evidence.

No suite identifiers, expected answers, scorer imports, model IDs, or
benchmark-aware conditions were added to runtime code.
