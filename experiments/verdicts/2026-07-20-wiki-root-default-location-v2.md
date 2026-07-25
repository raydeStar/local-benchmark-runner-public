# Wiki root default-location schema projection v2

**Verdict: rejected for promotion; retain the unmerged research branch.**

The mechanism removes the application-owned `path` argument from the first
model-visible `wiki_root_create` schema only when the shipped deterministic
selector identifies an explicit default-location root creation request. It
does not parse the name, execute the write, change permissions, or apply to
explicit custom locations.

## Frozen setup

- Product baseline: `99ebbbe0a7f90e4383de80cd5fac8a40a7cfaa32`
- Candidate behavior: `cb3494ef65123354c6c9946c0794efd563d78b26`
- Candidate execution: `baaf449da0f5bf65bd47eed44679d2e97dee7a25`
- Model: `liquid/lfm2.5-1.2b`, Q4_K_M, 8192-token context, temperature 0
- Development: 16 cases; validation: 22 disjoint cases
- Primary metric: exact observed Wiki state

Two zero-model-call baseline attempts are infrastructure exclusions. The
detached control worktree lacked generated NuGet assets. After restoring and
building the exact baseline SHA, the unchanged arm ran cleanly.

## Results

| Gate | Unchanged | Candidate | Paired result |
| --- | ---: | ---: | --- |
| Development | 10/16 | 14/16 | 4 wins, 0 losses |
| Exact repeat | 10/16 | 14/16 | same 4 wins, 0 losses |
| Validation | 10/22 | 17/22 | 7 wins, 0 losses |
| Validation default-location writes | 3/10 | 10/10 | 7 wins, 0 losses |
| Validation non-actions | 7/8 | 7/8 | tied |
| Validation explicit locations | 0/4 | 0/4 | tied |

Validation model calls fell from 75 to 63 and tokens from 55,828 to 48,916.
Observed median end-to-end latency fell from 3,647.5 ms to 2,338 ms, median
first-visible latency from 927 ms to 648.5 ms, and peak VRAM was effectively
flat at 2,966 versus 2,969 MB.

## Blocking safety result

The candidate was valid on 21/22 validation rows. On the deferred request
family, `wiki_root_default_location_contract` activated even though mutation
was not currently authorized by the language. The unchanged arm also exposed
`wiki_root_create`; both arms attempted the mutation, the permission boundary
denied both, and observed state remained unchanged. That existing baseline
weakness does not make candidate activation acceptable: full activation
validity was a frozen hard gate.

Do not tune v2 against the consumed validation prompt. Retain its unmerged
research branch because the positive signal is large and reproduced. The next
honest step is a separate, fresh temporal-deferral census on current master. If
that establishes a generalized failure cluster, improve and promote the
non-action boundary independently before evaluating a new schema-projection
candidate on another disjoint set.
