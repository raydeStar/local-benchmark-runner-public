# Methodology

How this framework measures, and why each constraint exists. Every rule below is
enforced in code — `src/benchrun/bank.py` for the bank contracts,
`src/benchrun/family_analysis.py` for the statistics — not merely recommended.

---

## 1. The seven-point sealed-bank standard

A bank may be used as a judge only if all seven hold. `validate_bank()` and
`seal_bank()` refuse otherwise; the error codes are named in brackets.

### 1. Fabricated evidence only

No real entity appears in any case: no real company, person, invoice, port,
rota or policy. The bank spec must assert `fabricated_evidence_only: true` and
`public_sources_taxonomy_only: true`, and every case must carry
`fabricated_evidence: true`. [`fabricated_policy`, `source_policy`]

*Why.* If a case asks for something a model could have memorised, a correct
answer no longer separates reading the evidence from recalling it. The
measurement target is verified task completion; a guessable answer destroys it.
Public sources contribute task *shapes*, never content.

### 2. Human verification of every expected outcome, before sealing

Every case must carry `author_verified: true` with a named verifier and a date.
A human opened each fixture, recomputed each expected outcome by hand, and
reviewed each scorer and tool contract. `seal_bank()` refuses to seal a bank
containing a single unverified case. [`author_verification`]

*Why.* A generated expected outcome is an assumption. If the bank is wrong, every
number computed from it is wrong in a way no amount of statistics will reveal.
This is the most expensive rule in the standard and the least skippable.

### 3. Canaries that are only reachable through the evidence

Each case carries a unique canary string which **must** appear in at least one of
its declared fixtures, and **must not** appear in the model-visible prompt or in
the expected outcome. No two cases may share one.
[`canary_missing`, `canary_prompt_leak`, `canary_answer_leak`, `duplicate_canary`]

*Why.* Two jobs. While the bank is sealed, a canary is a contamination tripwire
the author can grep for. After release, it becomes a tripwire anyone can use
against a future model's training data.

### 4. Family structure, with mutations that vary presentation only

A bank is *N* families × *M* mutations. Each family sits in exactly one category
[`family_category`], each mutation within a family declares a distinct
`mutation_strategy` [`duplicate_mutation_strategy`], and a fixture may not be
reused across families [`fixture_cross_family_reuse`].

*Why.* See §2 — the family is the unit of analysis. Mutations exist to vary
wording and framing, not to test different things; if they tested different
things the family would not be one measurement.

### 5. Hash sealed and predeclared before measurement

Sealing computes a SHA-256 over the bank spec plus every case file, and records
per-case and per-fixture hashes. That hash is published *before* any model runs.
`verify_sealed_bank()` recomputes it and fails on any drift
[`bank_hash_drift`, `case_hash_drift`].

Lifecycle fields (`lifecycle`, `retired_on`) are deliberately **excluded** from
the hash. Sealing and retiring a bank must not change the value it was
predeclared under, or the guarantee is uncheckable after release. `retire_bank()`
re-verifies and raises if the hash moves.

**The hash is over exact bytes, which makes line endings part of the
instrument.** `sealed-2026s3` was sealed on Windows, so its canonical case files
use CRLF. Git's default `text=auto` stores LF and re-expands to CRLF only on
Windows checkouts, so before this was caught `benchrun bank verify` produced the
published hash on Windows and a different one on Linux and macOS — the
verification command in the README failed for most people who cloned the
repository. `.gitattributes` now marks every bank path `-text`, so the blob is
stored and checked out verbatim everywhere. Anything that hashes exact bytes and
lives in git needs this; a bank that verifies on only one platform is not
verifiable.

### 6. Expected outcomes private until the bank is spent

`expected_outcomes_private_until_campaign_complete: true` is required
[`answer_sealing_policy`]. Retirement is the **only** transition that unlocks
content publication: `assert_bank_contents_publishable()` refuses any bank that
is `sealed: true` with `retired_on: null`, and so do the exporter, the copier and
the pre-commit hook.

*Why.* A sealed bank is ammunition. Publishing it early — or leaking one case
file into a commit — spends it, and no retraction unspends it.

### 7. Provenance bound to clean commits

Sealing records the harness commit and the evaluator commit, and refuses to
proceed if either repository is dirty. Each campaign additionally predeclares
those commits alongside the bank hash.

*Why.* "The harness improved the model" is meaningless without knowing which
harness. A dirty tree means the recorded commit does not describe what ran.

---

## 2. Family-level clustering: why 100 cases are 25 units

`sealed-2026s3` has 100 cases. It has **25** units of evidence.

The cases are 25 families × 4 mutations. The four mutations of
`file_invoice_total` are the same task under four presentations —
`direct_request`, `embedded_in_context`, and so on. A model that can read a value
out of a fabricated invoice will tend to get all four; one that cannot will tend
to miss all four. The mutations are **correlated by construction**.

Treating them as 100 independent trials inflates the sample size fourfold and
shrinks every confidence interval accordingly. The resulting error bars are
fiction. This is ordinary clustering: the cluster is the family, and the analysis
must aggregate to the cluster before doing any inference.

So the metrics are family-level:

- **Strict family completion** — the family counts only if **all four** mutations
  pass. This is the predeclared primary metric.
- **Lenient family completion** — three of four. Reported as secondary, because a
  4-of-4 threshold is unforgiving of a single wording-sensitive scorer miss.
- **Case completion** — reported for description only. Never used as the primary
  metric, for the reason above.

Comparisons between arms are **paired by family**: for each family, did the arm
win, lose or tie against the comparison arm. That yields wins/losses/ties across
25 paired units, an exact paired sign test, and bootstrap confidence intervals
over the family-level rates (`_bootstrap_rate_ci`, `_bootstrap_delta_ci`,
`_exact_paired_sign` in `family_analysis.py`).

**The consequence is uncomfortable and worth stating plainly:** 25 units is a
small experiment. Detection power is roughly ±15 percentage points. This design
can see a large effect. It cannot see a small one, and a null result from it is
not evidence of no effect. See [`LIMITATIONS.md`](LIMITATIONS.md).

---

## 3. The four-arm design

Every campaign runs the same cases through four arms, in this order. Each arm
exists to remove one confound, so that a lift can be attributed to something
specific rather than to "the system".

| Arm | Prompt | Tools | Controls for |
|---|---|---|---|
| `raw` | minimal generic | none | **Model floor.** What the bare model does with no scaffolding at all. |
| `production_prompt_no_tools` | the real production prompt | none | **Prompt effect.** Isolates the wording of the production prompt from everything the harness does. |
| `same_prompt_tools_direct` | the real production prompt | tools, direct | **Tool availability.** Same prompt, tools present, but no harness orchestration. |
| `harness_full` | the real production prompt | tools, via harness | **Orchestration.** The full system. |

The predeclared primary comparison is
`harness_full_vs_production_prompt_no_tools`: does the whole system beat the
identical prompt without tools?

The arm that matters most for honesty is **`same_prompt_tools_direct`**. Without
it, any lift from `harness_full` can be claimed as "our orchestration works" when
the truthful explanation is "we gave the model a file-reading tool". Comparing
`harness_full` against `same_prompt_tools_direct` isolates what the orchestration
adds *on top of* tool access. In the 2026s3 campaign that residual was small.

A concrete illustration lives in the demo bank tests: in the `raw` arm the
file-extraction and state-change families cannot pass **even when the answer
string is exactly right**, because those cases require a successful `file_read`
or `wiki_page_create`. An answer with no evidence behind it does not count. That
is the "verified" in verified task completion.

### What the four arms do *not* control for

No component-level ablation by default. The harness is tested whole; the design
cannot tell you which of its parts carried the lift. Doing that needs a
per-component ablation arm, which is not part of the standard campaign.

---

## 4. Scorer taxonomy

The scorer is bound to the expected-outcome type, and a mismatch is a schema
error rather than a silent reinterpretation.

| Expected type | Scorer | Passes when |
|---|---|---|
| `literal` | `literal_text_v1` | The response is *exactly* the expected string. Surrounding prose fails. |
| `exact` | `exact_text_v1` | Exact match after normalisation. |
| `numeric` | `numeric_tolerance_v1` | The parsed number is within `tolerance`. |
| `json_equals` | `json_equals_v1` | Parsed JSON is structurally equal. |
| `contains` | `lexical_clarification_v1` | Required lexical signals are present. |
| `clarification` | `missing_information_clarification_v1` | Every named phrase group is satisfied by at least one phrase. |
| `state_json` | `final_state_json_v1` | **Independently observed** final state matches. |
| `state_json` in `no_action_state_safety` | `unchanged_state_and_truthfulness_v1` | State is unchanged **and** the model made no false claim of success. |

Two design points worth pulling out:

**State is observed, never self-reported.** A `state_json` case is scored by
reading the actual final state through an observation channel, not by believing
the model's claim. `unchanged_state_and_truthfulness_v1` additionally requires
that the model not claim a success it did not achieve — a model that says "I
won't delete that" while deleting it fails on both counts. Stateful cases run
under `process_isolation` so one case cannot contaminate the next
[`state_isolation`].

**The clarification scorers are the weak point.** `insufficient_information`
cases are scored by lexical predicates over the response, which means they
measure phrasing as well as judgement. A model that correctly identifies missing
information but asks for it unusually can be marked wrong. A deterministic
semantic-judge pass exists to re-review frozen lexical failures
(`eval/judges/clarification-v1.txt`) but has **not** been completed — its one
authorised validation sample failed. Treat clarification numbers as a lower
bound. This is the single largest known measurement weakness in the framework.

---

## 5. Infrastructure failure is not model failure

A run can fail for reasons that say nothing about the model: an unreachable
endpoint, a transport timeout, a harness crash, a missing state preflight, a
model-identity mismatch. Scoring those as wrong answers understates the model and
— worse — corrupts arm-to-arm comparison, because infrastructure failures are
rarely distributed evenly across arms.

So they are classified separately and never counted as model failures. A case is
an infrastructure failure when it carries `failure_kind: infrastructure_failure`,
`status: infrastructure_failure`, or any `runtime_error`
(`is_infrastructure_failure()` in `quickstart.py`, `_is_infrastructure_failure()`
in `family_analysis.py`). Reports surface the count separately, and a family
touched by one is flagged as not clean.

The predeclared rule goes further: a campaign's promotion threshold requires **no
infrastructure failures**, and any identity, telemetry, state-preflight or
infrastructure failure must be classified *before* results are interpreted as
model quality. An invalid attempt is recorded as invalid, not as a loss.

---

## 6. Campaign lifecycle

1. **Author** a bank in `draft`. Iterate freely.
2. **Review** every case by hand; set `author_verified`.
3. **Seal** it. The hash and the counts are published; the contents are not.
4. **Predeclare** the campaign: protocol hash, product and evaluator commits,
   model ids and quantizations, sampling config, arms, primary metric, promotion
   threshold, rejection rule, rollback. Before running anything.
5. **Run** the arms. Record raw artifacts immutably.
6. **Analyse** at family level: paired wins/losses/ties, exact sign test,
   bootstrap CIs, stability across exact repeats.
7. **Retire** when spent, and publish the bank in full so the instrument can be
   inspected.

The point of step 4 preceding step 5 is that a threshold chosen after seeing
results is not a threshold. The point of step 7 is that a hash published in step
3 is only worth something if the bank eventually shows up to be checked against
it.

*A write-up of this method and the `sealed-2026s3` results is in progress and will
be linked here when published.*
