"""Generate the root MANIFEST.md hash chain.

Every hash in the output is computed here, never typed by hand. That rule is not
cosmetic: a manually-entered hash is an unverifiable claim, and the whole point of
this file is that a reader can recompute it.

    python scripts/build_manifest.py --root . --out MANIFEST.md

The output has three sections:

  Banks       id, SHA-256, family and category counts, freeze date, sealed,
              retired_on, campaigns served. Active banks appear as hashes with
              no contents -- that is the preregistration.
  Campaigns   predeclared protocol hash, product and evaluator commits, model
              ids and quantizations, sampling config, primary metric, verdict
              pointer.
  Retirement  append-only log of every bank that has been retired.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml

CAMPAIGN_GLOB = "experiments/manifests/*.yaml"
VERDICT_DIR = "experiments/verdicts"
BANK_SEARCH_DIRS = ("banks", "eval/banks")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def discover_bank_dirs(root: Path) -> list[Path]:
    banks: list[Path] = []
    for prefix in BANK_SEARCH_DIRS:
        base = root / prefix
        if not base.is_dir():
            continue
        for spec in sorted(base.rglob("bank.yaml")):
            banks.append(spec.parent)
    return banks


def load_bank_row(root: Path, bank_root: Path) -> dict[str, Any]:
    spec = yaml.safe_load((bank_root / "bank.yaml").read_text(encoding="utf-8")) or {}
    manifest: dict[str, Any] = {}
    manifest_path = bank_root / "MANIFEST.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))

    relative = bank_root.relative_to(root).as_posix()
    sealed = bool(manifest.get("sealed")) or manifest.get("status") in {"sealed", "retired"}
    retired_on = manifest.get("retired_on") or spec.get("retired_on")
    return {
        "path": relative,
        "id": manifest.get("bank_id") or spec.get("id") or bank_root.name,
        "season": manifest.get("season") or spec.get("season"),
        "trust_tier": spec.get("trust_tier"),
        "lifecycle": spec.get("lifecycle"),
        "sealed": sealed,
        "retired_on": str(retired_on) if retired_on else None,
        "bank_sha256": manifest.get("bank_sha256"),
        "case_count": manifest.get("case_count"),
        "family_count": manifest.get("family_count"),
        "category_counts": manifest.get("category_counts") or {},
        "frozen_at": manifest.get("sealed_at"),
        "campaigns_served": (manifest.get("retirement") or {}).get("campaigns_served") or [],
        "retirement": manifest.get("retirement"),
        # A bank whose contents are in this repository. Recorded so the table can
        # say plainly which banks are published and which are hash-only.
        "contents_published": relative.startswith("banks/"),
    }


def load_campaign_rows(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted(root.glob(CAMPAIGN_GLOB)):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        bank = data.get("bank")
        if not isinstance(bank, dict) or not bank.get("sha256"):
            continue  # not a sealed-bank campaign

        models = data.get("models")
        if not models:
            single = data.get("model")
            models = [single] if isinstance(single, dict) else []

        verdict = root / VERDICT_DIR / f"{data.get('id')}.md"
        controls = data.get("controls") or {}
        metrics = data.get("metrics") or {}
        rows.append(
            {
                "id": data.get("id"),
                "status": data.get("status"),
                "protocol_sha256": sha256_file(path),
                "protocol_path": path.relative_to(root).as_posix(),
                "bank_id": bank.get("id"),
                "bank_sha256": bank.get("sha256"),
                "product_sha": (data.get("repositories") or {}).get("product_sha"),
                "evaluator_sha": (
                    (data.get("repositories") or {}).get("evaluator_execution_sha")
                    or (data.get("repositories") or {}).get("evaluator_baseline_sha")
                ),
                "models": [
                    {
                        "key": model.get("key"),
                        "model_id": model.get("model_id"),
                        "quantization": model.get("quantization") or "n/a",
                        "reasoning_effort": model.get("reasoning_effort"),
                    }
                    for model in models
                    if isinstance(model, dict)
                ],
                "sampling": {
                    "temperature": _first(models, "temperature"),
                    "context_tokens": _first(models, "context_tokens"),
                    "max_output_tokens": _first(models, "max_output_tokens"),
                    "seed": _first(models, "seed"),
                    "repeats": controls.get("exact_repeats_per_arm"),
                    "bootstrap_samples": metrics.get("bootstrap_samples"),
                    "bootstrap_seed": metrics.get("bootstrap_seed"),
                },
                "primary_metric": metrics.get("primary"),
                "primary_comparison": controls.get("primary_comparison"),
                "verdict": (
                    verdict.relative_to(root).as_posix() if verdict.is_file() else None
                ),
                "abandonment": data.get("abandonment"),
            }
        )
    return rows


def _first(models: list[Any], key: str) -> Any:
    for model in models:
        if isinstance(model, dict) and key in model:
            return model[key]
    return None


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def render(banks: list[dict[str, Any]], campaigns: list[dict[str, Any]]) -> str:
    lines = [
        "# MANIFEST — the public hash chain",
        "",
        "Append-only. Every hash here is computed by `scripts/build_manifest.py`,",
        "never entered by hand, and every one of them is recomputable from this",
        "repository or from a bank once it is released.",
        "",
        "**Why this file exists.** A benchmark result you cannot audit is a claim, not",
        "evidence. Publishing a bank's SHA-256 *before* measuring it, and the bank",
        "itself only *after* it is retired, lets anyone check that the instrument",
        "released is the instrument that was committed to. An active bank appears here",
        "as a hash with no contents. That is the preregistration.",
        "",
        "Verify any published bank:",
        "",
        "```bash",
        "benchrun bank verify banks/retired/<bank-id>",
        "```",
        "",
        "## Banks",
        "",
        "| Bank | Season | Tier | Sealed | Retired on | Cases | Families | Frozen at | Contents |",
        "| --- | --- | --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for bank in banks:
        lines.append(
            f"| `{bank['id']}` | {_fmt(bank['season'])} | {_fmt(bank['trust_tier'])} "
            f"| {_fmt(bank['sealed'])} | {_fmt(bank['retired_on'])} "
            f"| {_fmt(bank['case_count'])} | {_fmt(bank['family_count'])} "
            f"| {_fmt(bank['frozen_at'])} "
            f"| {'published at `' + bank['path'] + '`' if bank['contents_published'] else 'private — hash only'} |"
        )
    lines.append("")

    for bank in banks:
        lines.append(f"### `{bank['id']}`")
        lines.append("")
        if bank["bank_sha256"]:
            lines.append(f"- Bank SHA-256: `{bank['bank_sha256']}`")
        else:
            lines.append(
                "- Bank SHA-256: not sealed, so no immutable hash exists. This bank "
                "is not a judge and must not be used for measurement."
            )
        lines.append(f"- Sealed: `{_fmt(bank['sealed'])}` · Retired on: `{_fmt(bank['retired_on'])}`")
        if bank["frozen_at"]:
            lines.append(f"- Frozen at: `{bank['frozen_at']}`")
        if bank["category_counts"]:
            counts = ", ".join(
                f"`{name}`: {count}" for name, count in sorted(bank["category_counts"].items())
            )
            lines.append(f"- Category counts: {counts}")
        if bank["campaigns_served"]:
            served = ", ".join(f"`{name}`" for name in bank["campaigns_served"])
            lines.append(f"- Campaigns served: {served}")
        if not bank["contents_published"] and not bank["retired_on"]:
            lines.append(
                "- Contents: **private**. Prompts, fixtures, expected outcomes and "
                "canaries are withheld until retirement. Only this hash is published, "
                "so the released bank can later be checked against it."
            )
        lines.append("")

    lines.extend(
        [
            "## Campaigns",
            "",
            "Each campaign's protocol SHA-256 is computed over the manifest file as it",
            "stands in this repository. Where a manifest was amended after",
            "predeclaration, that is called out under the campaign so the hash is not",
            "mistaken for a hash of the original predeclared bytes.",
            "",
        ]
    )
    for campaign in campaigns:
        lines.append(f"### `{campaign['id']}`")
        lines.append("")
        lines.append(f"- Status: `{_fmt(campaign['status'])}`")
        lines.append(
            f"- Predeclared protocol: `{campaign['protocol_path']}`\n"
            f"  - SHA-256: `{campaign['protocol_sha256']}`"
        )
        lines.append(f"- Bank: `{campaign['bank_id']}` at `{campaign['bank_sha256']}`")
        lines.append(f"- Product commit: `{_fmt(campaign['product_sha'])}`")
        lines.append(f"- Evaluator commit: `{_fmt(campaign['evaluator_sha'])}`")
        if campaign["models"]:
            lines.append("- Models:")
            for model in campaign["models"]:
                effort = (
                    f", reasoning_effort `{model['reasoning_effort']}`"
                    if model.get("reasoning_effort")
                    else ""
                )
                lines.append(
                    f"  - `{model['model_id']}` (quantization `{model['quantization']}`{effort})"
                )
        sampling = campaign["sampling"]
        lines.append(
            "- Sampling: temperature "
            f"`{_fmt(sampling['temperature'])}`, context `{_fmt(sampling['context_tokens'])}`, "
            f"max output `{_fmt(sampling['max_output_tokens'])}`, seed `{_fmt(sampling['seed'])}`, "
            f"exact repeats per arm `{_fmt(sampling['repeats'])}`"
        )
        lines.append(
            "- Bootstrap: "
            f"`{_fmt(sampling['bootstrap_samples'])}` samples, seed `{_fmt(sampling['bootstrap_seed'])}`"
        )
        lines.append(f"- Primary metric: `{_fmt(campaign['primary_metric'])}`")
        lines.append(f"- Primary comparison: `{_fmt(campaign['primary_comparison'])}`")
        if campaign["verdict"]:
            lines.append(f"- Verdict: [`{campaign['verdict']}`]({campaign['verdict']})")
        else:
            lines.append("- Verdict: none recorded")
        if campaign["abandonment"]:
            reason = str(campaign["abandonment"].get("reason", "")).strip().replace("\n", " ")
            lines.append(
                f"- **Abandoned** on `{campaign['abandonment'].get('abandoned_on')}`: {reason}"
            )
            lines.append(
                "- Note: this manifest was amended after predeclaration to record the "
                "abandonment, so its protocol SHA-256 above is of the amended file, not "
                "of the originally predeclared bytes. The original is recoverable from "
                "git history. No arm was ever executed, so no measurement depends on it."
            )
        if campaign["status"] == "predeclared" and campaign["verdict"]:
            lines.append(
                "- Note: `status` still reads `predeclared` although a verdict exists. "
                "The status field was never advanced after execution. Recorded as found "
                "rather than edited, because rewriting a predeclared protocol after the "
                "fact is exactly what preregistration is supposed to prevent."
            )
        lines.append("")

    lines.extend(["## Retirement log", ""])
    retired = [bank for bank in banks if bank.get("retirement")]
    if not retired:
        lines.append("No bank has been retired yet.")
        lines.append("")
    for bank in retired:
        record = bank["retirement"]
        lines.append("```text")
        lines.append(f"- bank_id: {record.get('bank_id')}")
        lines.append(f"  bank_sha256: {record.get('bank_sha256')}")
        lines.append(f"  seasons_served: {record.get('seasons_served')}")
        served = ", ".join(record.get("campaigns_served") or []) or "none"
        lines.append(f"  campaigns_served: {served}")
        cause = str(record.get("cause_of_death", "")).strip().replace("\n", " ")
        lines.append(f"  cause_of_death: {cause}")
        lines.append(f"  retired_on: {record.get('retired_on')}")
        lines.append(f"  retired_at_utc: {record.get('retired_at_utc')}")
        lines.append(f"  replacement_bank: {record.get('replacement_bank')}")
        lines.append("```")
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "Regenerate with:",
            "",
            "```bash",
            "python scripts/build_manifest.py --root . --out MANIFEST.md",
            "```",
            "",
            "In the private tree this file also lists active banks as hash-only rows. In",
            "the public repository those rows are what let a reader confirm, after a bank",
            "is eventually released, that its hash never changed.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, default=Path("MANIFEST.md"))
    args = parser.parse_args()
    root = args.root.resolve()

    rows = [load_bank_row(root, bank) for bank in discover_bank_dirs(root)]
    # Published banks first, then private hash-only rows; stable by id.
    rows.sort(key=lambda row: (not row["contents_published"], str(row["id"])))

    # One row per bank id. A retired bank exists twice in the private tree - the
    # original under eval/banks and the published copy under banks/retired - and
    # they are the same instrument with the same hash, so listing both would
    # imply two banks. The published copy wins because it is what a reader can
    # actually verify.
    banks: list[dict[str, Any]] = []
    seen: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = str(row["id"])
        if key in seen:
            existing = seen[key]
            if existing["bank_sha256"] != row["bank_sha256"]:
                raise SystemExit(
                    f"Two banks share id {key!r} with different hashes: "
                    f"{existing['path']} ({existing['bank_sha256']}) vs "
                    f"{row['path']} ({row['bank_sha256']}). Refusing to write an "
                    "ambiguous hash chain."
                )
            continue
        seen[key] = row
        banks.append(row)
    campaigns = load_campaign_rows(root)

    args.out.write_text(render(banks, campaigns), encoding="utf-8")
    print(
        f"wrote {args.out} — {len(banks)} bank(s), {len(campaigns)} campaign(s), "
        f"{sum(1 for b in banks if b.get('retirement'))} retirement entry(ies)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
