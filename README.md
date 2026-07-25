# local-benchmark-runner

A local evaluation harness for measuring whether an agent framework actually
makes a model better at real work — built so the measurement can be audited by
someone who does not trust the person who ran it.

The problem it addresses is not "how do I score a model". It is: **why should
anyone believe your benchmark?** If you wrote the cases, chose the metric, ran
the runs and reported the winner, you have produced a press release. This
repository is the machinery for producing something closer to evidence:
fabricated evidence banks that no model can have memorised, hashes published
before measurement, a preregistered protocol, and a bank that gets released in
full afterwards so the instrument can be inspected.

> **Status:** the method and machinery are public. Campaign results in this
> repository are engineering evidence, not publishable science — the four-arm
> campaign's own verdict says so, and `docs/LIMITATIONS.md` says why.

## The two-tier bank model

A benchmark you keep re-running against the same public cases stops measuring
capability and starts measuring memorisation. So banks come in two tiers with
different lifespans:

| | **Dev banks** | **Sealed banks** |
|---|---|---|
| Purpose | iterate, debug, burn freely | judge, once |
| Reuse | unlimited | one season |
| Contents | public | private until retirement |
| Hash published in advance | no | **yes** |
| Human-verified expected outcomes | not required | **required before sealing** |
| Lifecycle | `draft` | `draft` → `sealed` → `retired` |

**Dev banks are for burning.** You look at failures, change the harness, run
again. That feedback loop is necessary and it destroys the bank as a measuring
instrument, because you are now fitting to it.

**Sealed banks are judges.** A sealed bank's SHA-256 is published *before* any
model touches it. Its prompts, fixtures, expected outcomes and canaries stay
private while it judges. When it is spent, it is **retired** — and retirement is
what makes its contents publishable. At that point anyone can check that the
bank released matches the hash committed to beforehand.

That is the whole credibility play, and it is why "a public sealed bank" is a
contradiction: it has a shelf life of one crawl cycle.

Guard rails enforce this rather than relying on discipline:

- export and copy tooling **refuses** any bank where `sealed: true` and
  `retired_on: null` — hashes only;
- a pre-commit hook blocks commits touching an unretired sealed bank, or
  containing a registered canary string;
- `make release-check` fails on any of the above, plus a secrets scan.

## Quickstart

Runs the demo bank end to end against any OpenAI-compatible endpoint — LM
Studio, llama.cpp's server, vLLM, Ollama's OpenAI shim, or a hosted endpoint.

```bash
pip install -e ".[dev]"
```

```bash
benchrun quickstart --bank banks/demo --base-url http://127.0.0.1:1234/v1 --model your-model-id
```

You get a family-clustered report: per family how many mutations passed, whether
the family completed strictly (all four) or leniently (three of four), and
infrastructure failures counted **separately** from wrong answers.

`banks/demo` is 3 families × 4 mutations and is explicitly **not** a measurement
instrument — with three families it has no statistical power at all. It exists so
you can confirm the pipeline runs and read a real case file. See
[`banks/demo/README.md`](banks/demo/README.md).

Install the guard rails if you are going to author banks of your own:

```bash
make install-hooks
```

## Verify the released bank

`sealed-2026s3` is retired and published in full: 100 cases, 52 fixtures,
expected outcomes and canaries. Its hash was published before measurement.
Check it:

```bash
benchrun bank verify banks/retired/sealed-2026s3
```

That recomputes the bank hash from `bank.yaml` plus all 100 case files,
re-hashes every case and fixture against `MANIFEST.json`, and fails on any
drift. It should print:

```text
89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd
```

Retiring a bank cannot change that value — lifecycle fields are excluded from
the hash by design, and `retire_bank()` re-verifies and refuses if the hash
moves. [`MANIFEST.md`](MANIFEST.md) is the full hash chain: every bank, every
campaign's predeclared protocol hash, product and evaluator commits, sampling
config, and the retirement log.

**That bank is contaminated now.** It is published as a worked example of the
method. Do not evaluate on it and report the number — you would be measuring
memorisation. See [`banks/retired/sealed-2026s3/README.md`](banks/retired/sealed-2026s3/README.md).

## Why fabricated entities and canaries

Every entity in every bank is invented. No real company, person, invoice, port
number, on-call rota or policy document. This is a measurement requirement, not a
privacy gesture:

**A real fact can be known.** If a case asks about something the model could have
memorised during pretraining, a correct answer no longer distinguishes *reading
the evidence* from *recalling it*. The framework is trying to measure verified
task completion — did the model actually consult the file and get the right
value — and that measurement collapses the moment the answer is guessable.
Fabricated evidence means the only route to a correct answer is the evidence.

Public sources contributed **task taxonomy only**: the shapes of these tasks come
from ordinary knowledge work. None of the content does.

**Canaries** are unique strings that live in a case's fixture but never in its
prompt and never in its expected answer. `validate_bank()` enforces all three
conditions plus uniqueness. Two consequences:

1. A canary is only reachable by actually reading the fixture, so emitting one is
   evidence the model consulted the evidence.
2. Once a retired bank is public, its canaries become contamination tripwires for
   the bank's own afterlife — grep a future model for `S3-01-A-CNY` and you have
   evidence about its training data.

While a bank is sealed, the same strings feed the commit guard that refuses to
commit any file containing one. The public repository ships the scanner; the
registry of strings stays private and git-ignored.

## Documentation

| Document | Contents |
|---|---|
| [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md) | The seven-point sealed-bank standard, family-level clustering and why 100 cases are 25 units, the four-arm design, the scorer taxonomy, infrastructure vs model failure |
| [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) | What this framework cannot do, stated by the author |
| [`docs/OPERATIONS.md`](docs/OPERATIONS.md) | Operating the runner: scorecards, comparison lanes, leaderboard-style benchmarks, raw model reference lane |
| [`MANIFEST.md`](MANIFEST.md) | The public hash chain and retirement log |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | How to contribute, and the bank rules a PR must not break |
| [`SECURITY.md`](SECURITY.md) | Reporting a vulnerability, and reporting a leaked sealed bank |

<!-- ARTICLE-LINK: replace when the write-up is published.
     The article explaining the sealed-bank standard and the 2026s3 results is
     not published yet. Link it here and in docs/METHODOLOGY.md when it is. -->

*A write-up of the method and the `sealed-2026s3` campaign is in progress; this
section will link it when it is published.*

## Repository layout

```text
src/benchrun/          runner, CLI, scorers, bank schema and validators,
                       sealing and hashing, family analysis with bootstrap CIs
banks/demo/            runnable demo bank (not a measurement instrument)
banks/retired/         retired sealed banks, published in full
eval/                  bank tier documentation, judge prompts, examples
scripts/               bank generators, release-check, hooks
tests/                 test suite
docs/                  methodology, limitations, operations
MANIFEST.md            public hash chain
```

Key commands:

```bash
benchrun bank validate <bank>          # schema, families, fixtures, canaries
benchrun bank verify <bank>            # verify a sealed bank against its manifest
benchrun bank seal <bank> ...          # seal a reviewed bank; refuses unverified cases
benchrun bank retire <bank> ...        # retire, unlocking publication; asserts hash stability
benchrun release guard-commit          # the pre-commit gate
make release-check                     # full pre-publication gate
```

## Licence

Apache 2.0. See [`LICENSE`](LICENSE).
