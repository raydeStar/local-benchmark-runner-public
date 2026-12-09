# local-benchmark-runner

[![CI](https://github.com/raydeStar/local-benchmark-runner-public/actions/workflows/ci.yml/badge.svg)](https://github.com/raydeStar/local-benchmark-runner-public/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python 3.11 | 3.12](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)](pyproject.toml)

**A contamination-resistant LLM evaluation harness for local models and agent
frameworks.** Runs against any OpenAI-compatible endpoint, scores verified task
completion instead of text similarity, and publishes benchmark hashes *before*
measuring so the results can be audited afterwards.

- **Fabricated evidence banks** — every entity is invented, so a correct answer
  means the model read the file rather than recalled it from pretraining.
- **Sealed and preregistered** — a bank's SHA-256 is published before any model
  sees it, and the whole bank is released once it is spent.
- **Verified completion, not vibes** — file reads and state changes are confirmed
  by independent observation, not by the model claiming success.
- **Family-level statistics** — bootstrap CIs and an exact paired sign test over
  correlated case clusters, because 100 cases are usually 25 units.
- **One real instrument included** — `banks/retired/sealed-2026s3`: 100 cases, 25
  families, published in full with the hash it was measured under.

## Install

```bash
git clone https://github.com/raydeStar/local-benchmark-runner-public.git
cd local-benchmark-runner-public
pip install -e ".[dev]"
```

## Quickstart

Point it at any OpenAI-compatible server — LM Studio, llama.cpp, vLLM, Ollama's
OpenAI shim, or a hosted endpoint:

```bash
benchrun quickstart --bank banks/demo --base-url http://127.0.0.1:1234/v1 --model your-model-id
```

```text
Quickstart: bank `demo` against http://127.0.0.1:1234/v1
Model: your-model-id

--- arm: raw ---

family                   category                   cases  strict  lenient
--------------------------------------------------------------------------
demo_contract_token      instruction_contract         4/4     yes      yes
demo_file_total          local_file_extraction        0/4      no       no
demo_state_page          verified_state_change        0/4      no       no

  strict family completion : 1/3 (all mutations correct)
  lenient family completion: 1/3
  case completion          : 4/12
```

Note the two zeros. In the `raw` arm the model has no tools, so the file and
state families cannot pass **even with the right answer string** — they require a
successful `file_read` or `wiki_page_create`. That is what "verified" means here,
and it is why runs are split across arms.

`banks/demo` is 3 families × 4 mutations and is **not** a measurement instrument;
with three families it has no statistical power. It exists so you can check the
pipeline runs and read a real case file.

## Verify the published bank

`sealed-2026s3` is retired and published in full — cases, fixtures, expected
outcomes, canaries. Its hash was published before any model touched it:

```bash
benchrun bank verify banks/retired/sealed-2026s3
# 89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd
```

That recomputes the hash from the bank spec plus all 100 case files and re-checks
every case and fixture against the manifest. Retirement cannot change it —
lifecycle fields are excluded from the hash by design.

> **That bank is contaminated now.** It is published as a worked example of the
> method. Don't evaluate on it and report the number; you would be measuring
> memorisation. See [its README](banks/retired/sealed-2026s3/README.md).

## Why sealed banks

A benchmark you re-run against the same public cases stops measuring capability
and starts measuring memorisation. So banks come in two tiers:

| | **Dev banks** | **Sealed banks** |
|---|---|---|
| Purpose | iterate and debug | judge, once |
| Reuse | unlimited | one season |
| Contents | public | private until retirement |
| Hash published in advance | no | **yes** |
| Expected outcomes human-verified | no | **required before sealing** |

Dev banks are for burning: you look at failures and change the harness, which is
necessary and which destroys the bank as an instrument. Sealed banks are never
looked at until they are spent, then they are retired and released so the
instrument itself can be inspected.

Guard rails enforce this rather than relying on discipline — export tooling
refuses any bank that is sealed and unretired, a pre-commit hook blocks
sealed-bank paths and canary strings, and `make release-check` fails on either,
plus a secrets scan.

Full reasoning, the seven-point sealed-bank standard, the four-arm design and the
scorer taxonomy: **[docs/METHODOLOGY.md](docs/METHODOLOGY.md)**.

## Documentation

| | |
|---|---|
| [docs/METHODOLOGY.md](docs/METHODOLOGY.md) | Sealed-bank standard, family clustering, four-arm design, scorers, infrastructure vs model failure |
| [docs/LIMITATIONS.md](docs/LIMITATIONS.md) | What this can't do, stated by the author |
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | Running the wider harness: scorecards, comparison lanes, leaderboard benchmarks |
| [MANIFEST.md](MANIFEST.md) | Public hash chain and retirement log |
| [CONTRIBUTING.md](CONTRIBUTING.md) | The bank rules a PR must not break |
| [SECURITY.md](SECURITY.md) | Reporting a vulnerability, or a leaked sealed bank |

## Commands

```bash
benchrun quickstart --bank banks/demo ...   # end-to-end smoke run
benchrun bank validate <bank>               # schema, families, fixtures, canaries
benchrun bank verify <bank>                 # check a sealed bank against its manifest
benchrun bank seal <bank> ...               # seal a reviewed bank
benchrun bank retire <bank> ...             # retire it, unlocking publication
make release-check                          # pre-publication gate
```

## Known limits

Read [docs/LIMITATIONS.md](docs/LIMITATIONS.md) before citing any number from
here. The short version: the clarification scorers are wording-sensitive and
their semantic re-review was never completed; 25 families gives roughly ±15
points of detection power, so a null result is not evidence of no effect; there is
no multi-seed sampling and no component-level ablation; and all recorded runs come
from a single host.

*A write-up of the method and the `sealed-2026s3` campaign is in progress and will
be linked here.*

## Related

[Agent Experiment Kit](https://github.com/raydeStar/agent-experiment-kit) checks whether paired evidence supports a change. This runner produces observations and verifies task outcomes. The demo bank is a first-run check.

[**Sir Thaddeus**](https://github.com/raydeStar/sir-thaddeus) — the local-first AI
assistant this harness was built to measure.

## License

[Apache 2.0](LICENSE).
