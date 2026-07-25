# Representative task portfolios

These portfolios measure whether the same fixed model completes more ordinary
work when it is used through Sir Thaddeus. They are evaluation instruments, not
training corpora.

## Training and evaluation firewall

Keep three data roles physically and logically separate:

| Data role | Permitted use | Must never contain |
| --- | --- | --- |
| Training or adaptation corpus | Optional future LoRA, distillation, or supervised adaptation | Development, validation, confirmation, or temporal-holdout tasks and answers |
| Visible development portfolio | Diagnose failure clusters and select one generalized mechanism | Hidden validation mutations or future real-user holdouts |
| Validation and temporal holdout | Test frozen candidates once | Items that influenced prompts, routes, training, thresholds, or implementation |

A training run must record dataset names, versions, licenses, source hashes,
deduplication policy, and overlap scans against every evaluation split. A model
trained on a benchmark item cannot be credited for generalizing to that same
item. Public availability does not make a dataset safe for unrestricted reuse.

## Pilot composition

`representative-task-pilot-v1.yaml` contains fifteen newly authored task
designs, balanced three per source family:

1. deterministic instruction constraints;
2. tool relevance and execution;
3. local evidence and multi-step synthesis;
4. policy-bound state transitions;
5. Sir Thaddeus local product workflows.

The public sources provide capability archetypes only. No source prompt or
answer is copied. GAIA gated content is explicitly excluded from redistribution.
Bulk public conversation corpora are excluded from this pilot because their
privacy filtering, licensing, provenance, quality, and benchmark-overlap
requirements need a separate data-governance decision.

The follow-on v2 source audit is recorded in
`../task-sources/public-task-source-registry-v1.yaml`. It approves OASST1 as a
future training-corpus candidate, permits Dolly-15K for taxonomy use pending a
separate share-alike review for training, and reserves IFEval, BFCL, tau-bench,
and GAIA for evaluation roles. Approval in the registry is purpose-specific;
it is not a blanket authorization to combine every accessible row.

## What this pilot can establish

After fixtures and strict scorers are reviewed and frozen, a paired raw-model,
unchanged-harness, and candidate run can identify repeated observable failure
clusters. The fifteen-task slice is suitable for rejection and diagnosis only.
It cannot establish population prevalence, an 80-percent claim, or a general
assistant-quality improvement by itself.
