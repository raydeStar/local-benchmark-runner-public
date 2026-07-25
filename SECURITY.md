# Security policy

## Reporting a vulnerability

Please report privately, not in a public issue.

Use **GitHub's private vulnerability reporting** on this repository: the
*Security* tab → *Report a vulnerability*. That opens a channel visible only to
the maintainer.

<!-- MAINTAINER: if you would rather take reports by email, add the address here.
     Deliberately left out rather than filled in with a personal address. -->

Please include what you did, what happened, and what you expected. A proof of
concept helps. You will get an acknowledgement; there is no bounty and no SLA —
this is a single-maintainer research repository, and it is better to say so than
to imply a response time that will not be met.

## Reporting a leaked measurement instrument

**This is the report this project most wants to receive**, and it is not a
conventional vulnerability.

If you find any of the following, please report it privately through the channel
above:

- prompts, fixtures, expected outcomes or canary strings belonging to a bank that
  is `sealed: true` with `retired_on: null`;
- a way to make the export, copy or pre-commit guards release the contents of an
  unretired sealed bank;
- content from a private bank reachable through this repository's git history,
  its issues, its CI logs, or any artifact it publishes.

Why this matters as much as a code vulnerability: a sealed bank is a measurement
instrument whose value depends entirely on models not having seen it. A leak is
irreversible. Nothing can un-publish it, and every future result from that bank
becomes a memorisation score. Reporting a leak lets the bank be retired honestly
and replaced, instead of quietly producing numbers that mean nothing.

If you have already published what you found, say so — that changes the response
from "contain it" to "retire it and document the contamination", and both are
better than not knowing.

### Not a vulnerability

- Contents of a bank under `banks/retired/`. Those are published deliberately.
  `sealed-2026s3` is public and contaminated on purpose; see its README.
- Canary strings from a retired bank. They are meant to be greppable — that is
  their post-retirement job.
- The demo bank in `banks/demo/`. It has never judged anything.

## Scope

This repository is an evaluation harness that runs against model endpoints you
configure. Things worth knowing:

- **It executes tools and mutates state** during state-change cases. Runs happen
  in process-isolated sandboxes, but it is still a program that writes files. Do
  not point it at a directory you care about.
- **It reads credentials from the environment** via `api_key_env` and a local
  `.env`. No credential is committed; `.env` is git-ignored and `.env.example`
  contains empty values only.
- **It sends prompts and fixture contents to whatever endpoint you configure.**
  If that endpoint is hosted by a third party, your bank contents go to that third
  party. For a sealed bank this is a real contamination channel — consider it part
  of the threat model, and prefer local inference for sealed campaigns.

## Supported versions

The `main` branch. This project does not backport fixes to tags.
