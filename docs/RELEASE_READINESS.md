# Release readiness

**Date:** 2026-07-25
**Status:** a release candidate has been built and verified locally. **Nothing has
been pushed, no repository has been created, and no visibility has been changed.**
The candidate has no git remote configured.

Rebuild it at any time:

```bash
python scripts/build_release_candidate.py --out ../local-benchmark-runner-public
```

The script copies tracked files minus the PRIVATE-class paths, replaces the
developer account name in path strings, creates a fresh single-commit repository,
and then runs the strict `release-check` against the result. It exits nonzero if
anything fails, so the candidate is verified rather than assumed.

---

## 1. Candidate summary

| | |
|---|---|
| Files included | **944** |
| Files excluded | **175** |
| Bank files copied byte-for-byte | 180 |
| Files with the account name redacted | 77 (105 occurrences) |
| Git | fresh repository, **1 squashed commit**, branch `main`, **no remote** |
| `release-check --profile candidate` | **PASSED**, 0 findings |
| Test suite in the candidate | **634 passed, 3 skipped, 0 failed** |
| `ruff check src tests scripts` | clean |
| `banks/retired/sealed-2026s3` hash | `89c96cda…18ecbd` — **matches the pre-measurement hash** |
| `banks/demo` hash | `edb5d359…65e0ec` — unchanged from the private tree |

## 2. What is included

- **`src/benchrun/`** — runner, CLI, case schema and validators, scorers, sealing
  and hashing tooling, retirement, family analysis with bootstrap CIs and an
  exact paired sign test, the release guard.
- **`banks/retired/sealed-2026s3/`** — the retired bank published in full: 100
  cases, 52 fixtures, expected outcomes, canaries, both manifests, question index
  and author review ledger.
- **`banks/demo/`** — the runnable 3-family demo bank, plus its generator.
- **`tests/`** — 634 passing tests, including the guard-rail refusals and the
  family-clustering statistics.
- **`docs/`** — `METHODOLOGY.md`, `LIMITATIONS.md`, `OPERATIONS.md`, plus the
  release-prep records (`RELEASE_INVENTORY.md`, `HISTORY_AUDIT.md`, this file).
- **`MANIFEST.md`** — the generated public hash chain and retirement log.
- **`configs/`, `experiments/`, `eval/`, `examples/`** — benchmark configs,
  experiment manifests, verdicts, judge prompts, bank-tier documentation.
- `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `LICENSE` (Apache 2.0, identical
  to Sir Thaddeus), `CHANGELOG.md`, `Makefile`, `pyproject.toml`, CI workflow.

## 3. What is excluded, and why

### PRIVATE-class content (168 files)

| Excluded | Why |
|---|---|
| `eval/banks/sealed-2026s3/**` (159) | The private original of the sealed bank. Its published copy at `banks/retired/sealed-2026s3` is what ships, so shipping both would duplicate the instrument and imply two banks. |
| `runs/**` (8) | Run directories: raw model responses and per-case scoring. One tracked file, `semantic-fallback-sample.md`, quotes sealed case prompts verbatim. |
| `scripts/build_sealed_2026s3_draft.py` (1) | The bank generator, which embeds 14 sealed case prompts and 13 expected-outcome literals verbatim. **Under the work order's path-based rules this would have been published as "sealing tooling".** |

### Machine-bound tests (7 files)

These need something the public repository does not and should not have. They are
withheld rather than shipped broken or quietly weakened, and the builder prints
each one with its reason on every run.

| Test | Reason |
|---|---|
| `test_redirect_benchmark_manifest.py` | Hard-codes an absolute path into the private `sir-thaddeus` product repo and verifies frozen hashes of blobs inside it. |
| `test_clarification_metric_backfill.py` | Reads campaign run artifacts under `runs/`. |
| `test_family_autopsy_worksheet.py` | Reads the frozen campaign run index and per-case run directories. |
| `test_local_file_resolution_headroom.py` | Freezes the SHA-256 of an experiment config whose account name is redacted for publication, so the frozen hash cannot match. |
| `test_redirect_tool_failure_evidence_oracle.py` | Same: frozen hash of a redacted config. |
| `test_typed_compute_interface_record.py` | Same. |
| `test_everyday_outcome_discovery.py` | Same. |

The last four are worth understanding: redacting the account name from a config
**changes its bytes**, and those tests exist to prove those configs have not
drifted. The provenance record stays meaningful in the private tree, where the
originals are intact. In the public tree the configs are illustrative and carry
no frozen-hash test.

### Also excluded

`.canary-registry` and `.release-check-names` — the private string lists the
guards read. The public repository ships the scanners, never the strings. Both
are `.gitignore`d.

## 4. Audit results

### Secrets scan

`gitleaks` and `trufflehog` are **not installed on this machine**, so a manual
scan was used and is documented here. Method: `git cat-file --batch-all-objects`
streamed **every object** in the candidate's database, matched against 15 regex
families, with hits mapped back to paths. Installing gitleaks and wiring it into
`release-check` before publication is recommended — the script already prefers it
when present.

Patterns checked: OpenAI `sk-…`, Anthropic `sk-ant-…`, OpenRouter `sk-or-v1-…`,
HuggingFace `hf_…`, GitHub PATs, AWS `AKIA…`, Slack `xox[baprs]-…`, Google
`AIza…`, PEM private-key blocks, `Bearer <token>`, SQL connection strings with
`Password=`, generic `api_key|secret|token|password = <16+ chars>`, absolute
`Users/<name>` paths, employer/customer names, and non-fabricated emails.

### Task 9 grep results over the candidate (944 files)

| Check | Result |
|---|---|
| Provider credentials | **0** |
| `.env` committed | **0** — only `.env.example`, all values empty |
| Absolute local paths | account names present: **`example` only** (77 files). The real account name appears nowhere. |
| Machine / hostname assignments | **0** |
| Employer / customer system names | **0**, against the private 4-name list |
| Non-fabricated email addresses in file content | **0** — one match is `git@github.com` inside an SSH clone URL in this document |
| Registered canaries outside their bank | **2** — `README.md` and this document cite `S3-01-A-CNY`. Intentional: the bank is retired and published, and being greppable is a retired canary's job. |
| Bank hash re-verification | `89c96cda…18ecbd`, **match**, 0 errors |

### Three findings fixed during the scrub

1. **`scripts/release_check.py` contained the employer names** it was written to
   detect. A published list of the names you are keeping out of a public
   repository is itself a disclosure. The names now live in a git-ignored
   `.release-check-names`, and the check reports **INACTIVE** rather than silently
   passing when the file is absent.
2. **The audit documents quoted the very names they searched for.** Once
   `RELEASE_INVENTORY.md` and `HISTORY_AUDIT.md` were moved into the release tree,
   their "zero hits for X, Y, Z" lines put X, Y and Z into the public repository —
   the same self-referential leak as the script. Both now describe the private
   list instead of reproducing it.

   This exposed a structural gap worth naming: **the candidate cannot check
   employer names or canaries itself**, because both lists are private and the
   checks correctly report INACTIVE there. `build_release_candidate.py` therefore
   now runs `release-check --profile private` against the **source** tree before
   copying anything, refuses to build on failure, and prints a warning naming any
   check that was inactive. Without that pre-flight, the strict check on the
   candidate passes while the one class of leak it cannot see goes out the door.
3. **The first candidate build broke the bank hash.** Text-mode copying
   normalised CRLF to LF, which changed every case file's bytes and moved the
   bank hash to `de58ca9e…`. `release-check` caught it immediately. The builder
   now rewrites **bytes**, never decoded text, copies anything under a bank
   verbatim, and asserts byte-identity for every file it did not deliberately
   rewrite.

## 5. History recommendation (from Task 2)

**Fresh repository with a single squashed commit — which is what the candidate
is.** Evidence:

- **`master`'s history is clean.** 713 distinct paths across 319 commits, zero
  under `eval/` or `runs/`, and the bank hash appears nowhere. If `master` alone
  were the release, its history could be published as-is.
- **The codex branch's history is not clean.** It is the branch with the sealing
  tooling, the manifest chain and the bank tiers — the content the release is
  actually for — and its history contains the sealed bank as authored, including
  the two files whose paths do not advertise their contents.

Since the release is built from the codex tree, its history cannot ship. History
rewriting was rejected as the remedy: it is error-prone in a way that fails
silently, and forks or caches of a scrubbed history survive. A tree with one
commit cannot leak what it never contained.

**No private data is currently exposed.** `gh repo view` reports
`"visibility": "PRIVATE"`, and `git ls-remote origin` lists exactly one ref —
`refs/heads/master`, the branch with no sealed content. The codex branch has
never left this machine.

## 6. Decisions taken during preparation, for the record

1. **The LFM confirmation wave was abandoned on the record.** `sealed-2026s3` had
   three closed campaigns and a fourth predeclared wave that had never run.
   Retiring the bank kills that wave, so rather than let publication kill it
   silently, `sealed-2026s3-lfm-confirmation-v1` is now `status: abandoned` with
   its reason, zero arms executed, and an instruction not to re-run it against
   this bank. `MANIFEST.md` notes that amending the manifest changed its protocol
   hash and that no measurement depends on it.
2. **`retired_on` is excluded from the bank hash**, alongside `lifecycle`.
   Retirement must not move the hash a bank was predeclared under, or the
   guarantee is uncheckable after release. `retire_bank()` re-verifies and refuses
   if the hash moves.
3. **Four bugs were fixed**, all of which would have undermined the release:
   `verify_sealed_bank()` failed on any retired bank (so retirement made a bank
   permanently unverifiable, breaking the exact command the README publishes);
   `copy_bank_for_release()` shipped the private manifest's absolute paths;
   `bank_is_protected()` failed **open** on an unparseable spec; and
   `python -m benchrun.cli` ran nothing and exited 0, which would have made the
   CI bank-verification step pass without verifying anything.

## 7. Items for the human before publishing

Two things I deliberately did not decide.

1. **Commit author identity.** The candidate's single commit is authored
   `Mark <<maintainer personal address, redacted>>`. That address is in commit metadata only —
   it appears in no file's content. If you would rather publish under a different
   identity, set it before creating the repository:
   ```bash
   git -C ../local-benchmark-runner-public commit --amend --reset-author --no-edit
   ```
   with `user.name` / `user.email` configured as you want them.
2. **The `LICENSE` copyright line** reads `Copyright [yyyy] [name of copyright
   owner]` — the stock Apache 2.0 placeholder, byte-identical to Sir Thaddeus. If
   you want your name and the year there, edit it. Filling in a legal name is not
   my call.

Also worth a glance: `SECURITY.md` routes reports through GitHub private
vulnerability reporting and contains a commented placeholder if you would rather
add an email address.

## 8. Numbered publish checklist

Nothing below has been done.

1. **Review this document, `docs/RELEASE_INVENTORY.md` and
   `docs/HISTORY_AUDIT.md`.** The inventory is the classification the exclusions
   are built from.
2. **Rebuild the candidate fresh**, so you are publishing from a verified tree:
   ```bash
   python scripts/build_release_candidate.py --out ../local-benchmark-runner-public --force
   ```
   Confirm it prints `release-check PASSED` and `candidate is release-check clean`.
3. **Optionally install `gitleaks`** and re-run `release-check` in the candidate,
   so the secrets scan is a real scanner rather than the documented regex
   fallback.
4. **Set the commit identity and the LICENSE copyright line** if you want them
   changed (§7). Do this before the repository exists, so the published history
   is right the first time.
5. **Run the demo bank end to end** against a local endpoint, as a reader would:
   ```bash
   benchrun quickstart --bank banks/demo --base-url http://127.0.0.1:1234/v1 --model <your-model>
   ```
   This is the one thing not covered by tests, because tests use the mock
   provider. It requires inference and was therefore out of scope here.
6. **Create the GitHub repository.** Name suggestion: `local-benchmark-runner`.
   Create it **empty** — no README, no .gitignore, no licence — so nothing
   conflicts with the squashed commit.
7. **Set visibility.** Public, when you are ready. Consider creating it private,
   pushing, looking at the rendered result, and flipping to public afterwards.
8. **Add the remote and push:**
   ```bash
   cd ../local-benchmark-runner-public
   git remote add origin git@github.com:<you>/local-benchmark-runner.git
   git push -u origin main
   ```
9. **Enable private vulnerability reporting** (Settings → Security) so
   `SECURITY.md` points somewhere real.
10. **Verify the published bank from a fresh clone**, exactly as a sceptical
    reader would:
    ```bash
    git clone git@github.com:<you>/local-benchmark-runner.git /tmp/verify
    cd /tmp/verify && pip install -e ".[dev]"
    benchrun bank verify banks/retired/sealed-2026s3
    ```
    It must print `89c96cda7e484453fc60a103d8b3d183dbaa9380c1fdf40ffc4b1c4b3718ecbd`.
11. **Check CI passes** on the first push, and confirm the `release-check` job is
    green. It requires no secrets.
12. **Add repository topics**, e.g. `llm-evaluation`, `benchmark`, `agent-evaluation`,
    `preregistration`, `contamination`, `python`.
13. **Set the repository description**, e.g. "Sealed-bank evaluation harness for
    agent frameworks: fabricated evidence, hashes published before measurement,
    banks released after retirement."
14. **Link it** from your profile, and from Sir Thaddeus's README if that becomes
    public.
15. **Fill in the article link** when the write-up exists. Placeholders are marked
    `ARTICLE-LINK` in `README.md` and at the end of `docs/METHODOLOGY.md`.
16. **Keep the private tree private.** The codex branch has never been pushed;
    check that it stays that way, and never `git push --all` or `--mirror` from
    the private repository.

## 9. Acceptance against the work order

| Criterion | Status |
|---|---|
| `RELEASE_INVENTORY.md` classifies every path | done — 918 paths, 0 unclassified, rule-table generated with a coverage assertion |
| `HISTORY_AUDIT.md` complete with a clear recommendation | done — fresh squashed repo, with the evidence for both branches |
| Sealed-bank export refusal implemented and unit-tested | done — `SealedBankExportRefused`, 20 tests in `test_release_guard.py` |
| Pre-commit hook blocks sealed-bank paths and canary strings | done — verified against a real blocked commit, twice |
| `sealed-2026s3` retired, packaged, hash-verified | done — `89c96cda…18ecbd`, verified in the private tree, the published copy, and the candidate |
| Demo bank runs end to end via `quickstart` | done via the mock provider (no inference, per constraint 1). A live-endpoint run is step 5 above. |
| `MANIFEST.md` contains the full hash chain and retirement log | done — generated, 2 banks, 4 campaigns, 1 retirement entry |
| Docs complete; zero expected answers for unretired banks | done — there are no unretired banks; `sealed-2026s3` is retired and `demo` is dev-tier |
| Full test suite green; CI workflow passes | 654 passed in the private tree, 634 passed in the candidate; CI actions pinned by SHA, no secrets required |
| Secrets scan clean on tree and history | done — 0 credentials across every object in the candidate's database |
| `RELEASE_READINESS.md` written; nothing pushed | this document; no repository created, no remote configured, no visibility changed |
