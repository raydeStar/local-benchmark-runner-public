from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from benchrun.adapters.direct_lmstudio import run_direct_eval
from benchrun.adapters.reference import run_reference_benchmark
from benchrun.adapters.sir_benchmark import run_sir_thaddeus_benchmark
from benchrun.adapters.sir_thaddeus import run_sir_thaddeus_target
from benchrun.answer_blind_attribution import write_answer_blind_attribution
from benchrun.answer_blind_census import write_answer_blind_census
from benchrun.answer_blind_discovery import write_answer_blind_discovery
from benchrun.bank import (
    SealedBankExportRefused,
    copy_bank_for_release,
    retire_bank,
    seal_bank,
    validate_bank,
    verify_sealed_bank,
    write_publishable_bank_export,
    write_author_review_ledger,
    write_question_index,
)
from benchrun.quickstart import (
    DEFAULT_BASE_URL,
    QuickstartRefused,
    render_report,
    run_quickstart,
)
from benchrun.release_guard import (
    CANARY_REGISTRY_FILENAME,
    guard_commit,
    registry_status,
    write_canary_registry,
)
from benchrun.bank_eval import compile_bank_eval_config
from benchrun.bank_review import (
    apply_author_review,
    default_review_path,
    serve_review_ui,
)
from benchrun.audit import write_audit_package
from benchrun.brief import write_leaderboard_brief
from benchrun.chart import write_run_chart
from benchrun.compare import compare_runs
from benchrun.clarification_metric_backfill import write_clarification_metric_backfill
from benchrun.config import ReferenceBenchmarkConfig
from benchrun.config import load_config
from benchrun.dashboard import write_dashboard
from benchrun.diagnostics import inspect_result_rows
from benchrun.diagnostics import load_result_rows
from benchrun.diagnostics import render_inspection
from benchrun.diagnostics import render_validation_report
from benchrun.diagnostics import validate_audit_source
from benchrun.eval_config import load_eval_config
from benchrun.eval_economics import (
    DEFAULT_MAX_CASE_EVALUATIONS,
    EvaluationPlan,
    build_evaluation_plan,
    enforce_case_budget,
)
from benchrun.eval_runner import run_eval_suite
from benchrun.everyday_scorecard import prepare_everyday_scorecard
from benchrun.everyday_export_import import import_user_export
from benchrun.explicit_format_contracts import write_explicit_format_headroom
from benchrun.family_analysis import sha256_run_directory, write_family_campaign_report
from benchrun.family_autopsy_worksheet import write_family_autopsy_worksheet
from benchrun.semantic_judgments import apply_semantic_judgments
from benchrun.semantic_fallback_judge import (
    DEFAULT_JUDGE_ENDPOINT,
    DEFAULT_JUDGE_MODEL,
    MAX_SAMPLE_JUDGMENTS,
    run_semantic_fallback_judge,
)
from benchrun.helper_latency import write_helper_latency_report
from benchrun.leaderboard_scorecard import write_leaderboard_scorecard
from benchrun.literal_response_contract import write_literal_response_projection
from benchrun.longmemeval_oracle import load_frozen_oracle_rows, write_oracle_screen
from benchrun.preflight import run_leaderboard_preflight, write_preflight_report
from benchrun.report import write_comparison_report
from benchrun.structured_output_headroom import run_structured_output_headroom
from benchrun.tool_call_syntax import run_tool_call_syntax_diagnostic
from benchrun.tool_evidence_projection import write_tool_evidence_projection
from benchrun.wiki_root_default_location_recovery import write_recovery_inputs
from benchrun.wiki_root_default_location_recovery_validation import write_validation_inputs

app = typer.Typer(help="Local benchmark runner.")
reference_app = typer.Typer(help="Run raw model reference benchmarks.")
harness_app = typer.Typer(help="Run benchmark samples through the Sir Thaddeus harness.")
preflight_app = typer.Typer(help="Check benchmark prerequisites without running benchmarks.")
eval_app = typer.Typer(help="Run same-item model eval suites.")
bank_app = typer.Typer(help="Validate, seal, and verify contamination-resistant banks.")
release_app = typer.Typer(help="Guard rails that keep unretired sealed banks private.")
app.add_typer(reference_app, name="reference")
app.add_typer(harness_app, name="harness")
app.add_typer(preflight_app, name="preflight")
app.add_typer(eval_app, name="eval")
app.add_typer(bank_app, name="bank")
app.add_typer(release_app, name="release")
console = Console()


@app.command("quickstart")
def quickstart(
    bank: Annotated[
        Path, typer.Option("--bank", exists=True, file_okay=False)
    ] = Path("banks/demo"),
    model: Annotated[
        str, typer.Option("--model", help="Exact model id the endpoint serves.")
    ] = "local-model",
    base_url: Annotated[
        str, typer.Option("--base-url", help="Any OpenAI-compatible /v1 endpoint.")
    ] = DEFAULT_BASE_URL,
    mode: Annotated[
        list[str] | None,
        typer.Option("--mode", "-m", help="Arms to run. Repeat the flag."),
    ] = None,
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
    max_tokens: Annotated[int, typer.Option("--max-tokens", min=1)] = 512,
    timeout_seconds: Annotated[int, typer.Option("--timeout", min=1)] = 120,
    json_out: Annotated[Path | None, typer.Option("--json-out")] = None,
) -> None:
    """Run a demo bank end to end and print a family-clustered report.

    Refuses to run against a sealed, unretired bank: those are judges, not
    smoke tests.
    """

    try:
        report = run_quickstart(
            bank,
            base_url=base_url,
            model=model,
            modes=mode or None,
            runs_dir=runs_dir,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
        )
    except QuickstartRefused as exc:
        console.print(f"[red]Quickstart refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    except (OSError, ValueError) as exc:
        console.print(f"[red]Quickstart failed:[/] {exc}")
        raise typer.Exit(code=1) from exc

    print(render_report(report))
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(report.as_dict(), indent=2) + "\n", encoding="utf-8")
        console.print(f"[green]Quickstart report:[/] {json_out}")


@release_app.command("write-canary-registry")
def release_write_canary_registry(
    root: Annotated[Path, typer.Option("--root", exists=True, file_okay=False)] = Path("."),
    output: Annotated[Path | None, typer.Option("--output")] = None,
) -> None:
    """Regenerate the PRIVATE canary registry the commit guard reads.

    The registry is git-ignored on purpose: the public repository ships the
    scanner, never the strings.
    """

    destination = output or root / CANARY_REGISTRY_FILENAME
    path, count = write_canary_registry(root, destination)
    console.print(f"[green]Canary registry:[/] {path} ({count} strings)")
    if count == 0:
        console.print(
            "[yellow]No protected banks found; the registry is empty and content "
            "checking will pass everything.[/]"
        )


@release_app.command("guard-commit")
def release_guard_commit(
    root: Annotated[Path, typer.Option("--root", exists=True, file_okay=False)] = Path("."),
    path: Annotated[
        list[str] | None,
        typer.Option("--path", help="Check these paths instead of the git index."),
    ] = None,
    registry: Annotated[Path | None, typer.Option("--registry")] = None,
) -> None:
    """Block sealed-bank paths and registered canary strings. Used by the hook."""

    violations = guard_commit(root, paths=path or None, registry_path=registry)
    console.print(registry_status(root, registry))
    if violations:
        console.print("[red]Commit blocked by release guard:[/]")
        for violation in violations:
            console.print(f"  [red]{violation.render()}[/]")
        console.print(
            "\nIf this content is genuinely publishable, retire the bank first "
            "(`benchrun bank retire`). Do not bypass with --no-verify."
        )
        raise typer.Exit(code=1)
    console.print("[green]Release guard passed.[/]")


@bank_app.command("retire")
def bank_retire(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    cause: Annotated[str, typer.Option("--cause", help="Specific cause of death.")],
    seasons: Annotated[str, typer.Option("--seasons", help="Comma-separated seasons served.")],
    campaign: Annotated[
        list[str] | None, typer.Option("--campaign", help="Campaign id this bank served.")
    ] = None,
    retired_on: Annotated[
        datetime | None,
        typer.Option("--retired-on", formats=["%Y-%m-%d"], help="Defaults to today (UTC)."),
    ] = None,
    replacement: Annotated[str | None, typer.Option("--replacement")] = None,
) -> None:
    """Retire a sealed bank, unlocking content publication. Verifies hash stability."""

    effective = (retired_on.date() if retired_on else datetime.now(timezone.utc).date())
    try:
        manifest = retire_bank(
            bank,
            retired_on=effective,
            cause_of_death=cause,
            seasons_served=seasons,
            campaigns_served=campaign or [],
            replacement_bank=replacement,
        )
    except (ValueError, RuntimeError) as exc:
        console.print(f"[red]Retirement refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Retired:[/] {manifest['bank_id']} on {manifest['retired_on']}")
    console.print(f"[green]Bank SHA-256 unchanged:[/] {manifest['bank_sha256']}")


@bank_app.command("copy-for-release")
def bank_copy_for_release(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    destination: Annotated[Path, typer.Argument()],
) -> None:
    """Copy a retired bank's full contents. Refuses sealed, unretired banks."""

    try:
        out = copy_bank_for_release(bank, destination)
    except (SealedBankExportRefused, ValueError) as exc:
        console.print(f"[red]Copy refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Bank copied for release:[/] {out}")


@bank_app.command("validate")
def bank_validate(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    for_sealing: Annotated[
        bool,
        typer.Option("--for-sealing", help="Apply all sealed-bank readiness gates."),
    ] = False,
    json_out: Annotated[Path | None, typer.Option("--json-out")] = None,
) -> None:
    """Validate case schemas, provenance, fixtures, families, and sealing gates."""

    report = validate_bank(bank, for_sealing=for_sealing)
    payload = json.dumps(report.model_dump(mode="json"), indent=2)
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(payload + "\n", encoding="utf-8")
        console.print(f"[green]Validation report:[/] {json_out}")
    console.print(
        f"Bank `{report.bank_id or 'unknown'}`: {report.case_count} cases, "
        f"{report.family_count} families, SHA-256 `{report.bank_sha256 or 'n/a'}`"
    )
    for issue in report.issues:
        color = "red" if issue.severity == "error" else "yellow"
        location = f" ({issue.path})" if issue.path else ""
        console.print(f"[{color}]{issue.severity.upper()}[/] {issue.code}{location}: {issue.message}")
    if not report.valid or (for_sealing and not report.sealing_ready):
        raise typer.Exit(code=1)
    console.print("[green]Bank validation passed.[/]")


@bank_app.command("seal")
def bank_seal(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    harness_repo: Annotated[
        Path, typer.Option("--harness-repo", exists=True, file_okay=False)
    ],
    evaluator_repo: Annotated[
        Path, typer.Option("--evaluator-repo", exists=True, file_okay=False)
    ] = Path("."),
) -> None:
    """Seal a fully verified bank and emit private plus publishable manifests."""

    try:
        manifest = seal_bank(
            bank,
            harness_repo=harness_repo,
            evaluator_repo=evaluator_repo,
        )
    except ValueError as exc:
        console.print(f"[red]Seal refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Sealed:[/] {manifest['bank_id']}")
    console.print(f"[green]Bank SHA-256:[/] {manifest['bank_sha256']}")
    console.print(f"[green]Private manifest:[/] {bank / 'MANIFEST.json'}")
    console.print(f"[green]Publishable manifest:[/] {bank / 'PUBLIC_MANIFEST.json'}")


@bank_app.command("verify")
def bank_verify(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    json_out: Annotated[Path | None, typer.Option("--json-out")] = None,
) -> None:
    """Recompute every sealed hash and fail on case, fixture, or policy drift."""

    try:
        report = verify_sealed_bank(bank)
    except ValueError as exc:
        console.print(f"[red]Verification refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    payload = json.dumps(report.model_dump(mode="json"), indent=2)
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(payload + "\n", encoding="utf-8")
    for issue in report.issues:
        console.print(f"[red]ERROR[/] {issue.code}: {issue.message}")
    if not report.valid:
        raise typer.Exit(code=1)
    console.print(f"[green]Sealed bank verified:[/] {report.bank_sha256}")


@bank_app.command("export-public")
def bank_export_public(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    out: Annotated[Path, typer.Option("--out", file_okay=True)],
    include_contents: Annotated[
        bool,
        typer.Option(
            "--include-contents",
            help="Request private contents; always refused for a sealed bank.",
        ),
    ] = False,
) -> None:
    """Export a publishable hash-only bank manifest."""

    try:
        path = write_publishable_bank_export(
            bank,
            out,
            include_contents=include_contents,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]Bank export refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Publishable hash-only export:[/] {path}")


@bank_app.command("analyze-campaign")
def bank_analyze_campaign(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    campaign: Annotated[Path, typer.Option("--campaign", exists=True, file_okay=True)],
    run_index: Annotated[Path, typer.Option("--run-index", exists=True, file_okay=True)],
    out: Annotated[Path, typer.Option("--out", file_okay=False)],
) -> None:
    """Analyze a sealed campaign with families as the statistical unit."""

    try:
        paths = write_family_campaign_report(
            bank_root=bank,
            campaign_path=campaign,
            run_index_path=run_index,
            out_dir=out,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]Campaign analysis refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Family analysis JSON:[/] {paths['json']}")
    console.print(f"[green]Family analysis report:[/] {paths['markdown']}")


@bank_app.command("judge-semantic-fallback")
def bank_judge_semantic_fallback(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    run_index: Annotated[Path, typer.Option("--run-index", exists=True, file_okay=True)],
    out: Annotated[Path, typer.Option("--out", file_okay=True)],
    endpoint: Annotated[str, typer.Option("--endpoint")] = DEFAULT_JUDGE_ENDPOINT,
    model: Annotated[str, typer.Option("--model")] = DEFAULT_JUDGE_MODEL,
    sample_size: Annotated[
        int,
        typer.Option(
            "--sample-size",
            min=1,
            max=MAX_SAMPLE_JUDGMENTS,
            help="Bounded validation sample size; never exceeds 25.",
        ),
    ] = MAX_SAMPLE_JUDGMENTS,
    judge_all_lexical_failures: Annotated[
        bool,
        typer.Option(
            "--judge-all-lexical-failures",
            help=(
                "Judge every eligible clarification lexical failure. "
                "This is a separately authorized model run."
            ),
        ),
    ] = False,
) -> None:
    """Semantically re-grade frozen clarification failures without changing scores."""

    try:
        paths = run_semantic_fallback_judge(
            bank_root=bank,
            run_index_path=run_index,
            output_path=out,
            endpoint=endpoint,
            model=model,
            sample_size=sample_size,
            judge_all_lexical_failures=judge_all_lexical_failures,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]Semantic fallback judging refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Semantic fallback JSON:[/] {paths['json']}")
    console.print(f"[green]Human-review worksheet:[/] {paths['markdown']}")


@bank_app.command("backfill-clarification-metrics")
def bank_backfill_clarification_metrics(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    run_index: Annotated[Path, typer.Option("--run-index", exists=True, file_okay=True)],
    out: Annotated[Path, typer.Option("--out", file_okay=True)],
) -> None:
    """Recompute omitted clarification metrics from frozen response text."""

    try:
        path = write_clarification_metric_backfill(
            bank_root=bank,
            run_index_path=run_index,
            output_path=out,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]Clarification backfill refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Clarification metric backfill:[/] {path}")


@bank_app.command("family-autopsy-worksheet")
def bank_family_autopsy_worksheet(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    run_index: Annotated[Path, typer.Option("--run-index", exists=True, file_okay=True)],
    analysis: Annotated[Path, typer.Option("--analysis", exists=True, file_okay=True)],
    out: Annotated[Path, typer.Option("--out", file_okay=True)],
) -> None:
    """Generate a deterministic human worksheet for failing family cells."""

    try:
        path = write_family_autopsy_worksheet(
            bank_root=bank,
            run_index_path=run_index,
            family_analysis_path=analysis,
            output_path=out,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]Autopsy worksheet refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Family autopsy worksheet:[/] {path}")


@bank_app.command("review-ledger")
def bank_review_ledger(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    out: Annotated[Path, typer.Option("--out")],
) -> None:
    """Render all private prompts and expected outcomes for human review."""

    try:
        path = write_author_review_ledger(bank, out)
    except (OSError, ValueError) as exc:
        console.print(f"[red]Ledger generation refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Private author-review ledger:[/] {path}")


@bank_app.command("question-index")
def bank_question_index(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    out: Annotated[Path, typer.Option("--out")],
) -> None:
    """Render all questions in a compact, family-grouped private index."""

    try:
        path = write_question_index(bank, out)
    except (OSError, ValueError) as exc:
        console.print(f"[red]Question-index generation refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Private question index:[/] {path}")


@bank_app.command("review-ui")
def bank_review_ui(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    reviewer: Annotated[str, typer.Option("--reviewer", help="Human reviewer identity.")],
    review_file: Annotated[Path | None, typer.Option("--review-file")] = None,
    port: Annotated[int, typer.Option("--port", min=0, max=65535)] = 8765,
    no_open: Annotated[bool, typer.Option("--no-open", help="Do not open the browser.")] = False,
) -> None:
    """Run a private, loopback-only UI for accepting or disputing draft cases."""

    path = review_file or default_review_path(bank)
    console.print(f"[yellow]Private review file:[/] {path.resolve()}")
    console.print("[yellow]No model calls are made. Press Ctrl+C to stop.[/]")
    try:
        serve_review_ui(
            bank,
            reviewer=reviewer,
            review_path=path,
            port=port,
            open_browser=not no_open,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]Review UI refused:[/] {exc}")
        raise typer.Exit(code=1) from exc


@bank_app.command("apply-author-review")
def bank_apply_author_review(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    review_file: Annotated[Path, typer.Option("--review-file", exists=True, file_okay=True)],
    verified_by: Annotated[str, typer.Option("--verified-by")],
    attest: Annotated[
        bool,
        typer.Option(
            "--attest",
            help="Confirm the named human personally performed every recorded check.",
        ),
    ] = False,
) -> None:
    """Apply a complete, unchanged, all-accepted human review to draft cases."""

    if not attest:
        console.print("[red]Refused:[/] pass --attest only after the human reviewer confirms the review.")
        raise typer.Exit(code=1)
    try:
        count = apply_author_review(
            bank,
            review_file,
            verified_by=verified_by,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]Review application refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Applied human author verification to {count} cases.[/]")
    console.print("Regenerate the ledgers, validate for sealing, review the diff, and commit before sealing.")


@bank_app.command("hash-run")
def bank_hash_run(
    run: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
) -> None:
    """Hash an ended run directory before adding it to the immutable index."""

    console.print(sha256_run_directory(run))


@bank_app.command("compile-eval")
def bank_compile_eval(
    bank: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    base_config: Annotated[Path, typer.Option("--base-config", exists=True, file_okay=True)],
    out: Annotated[Path, typer.Option("--out")],
    suite_name: Annotated[str | None, typer.Option("--suite-name")] = None,
    allow_draft: Annotated[
        bool, typer.Option("--allow-draft", help="Generate review-only config from an unsealed bank.")
    ] = False,
) -> None:
    """Compile a private bank into the ordinary eval runner schema."""

    try:
        path = compile_bank_eval_config(
            bank,
            base_config,
            out,
            suite_name=suite_name,
            allow_draft=allow_draft,
        )
    except (OSError, ValueError) as exc:
        console.print(f"[red]Eval compilation refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Private eval config:[/] {path}")


@bank_app.command("apply-semantic-judgments")
def bank_apply_semantic_judgments(
    run: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    judgments: Annotated[Path, typer.Option("--judgments", exists=True, file_okay=True)],
) -> None:
    """Bind predeclared YES/NO clarification judgments to exact run outputs."""

    try:
        path = apply_semantic_judgments(run, judgments)
    except (OSError, ValueError) as exc:
        console.print(f"[red]Semantic judgment import refused:[/] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"[green]Semantic judgment evidence:[/] {path}")


@app.command("build-wiki-root-default-location-recovery")
def build_wiki_root_default_location_recovery(
    baseline_repo_path: Annotated[
        Path, typer.Option("--baseline-repo-path", exists=True, file_okay=False)
    ],
    candidate_repo_path: Annotated[
        Path, typer.Option("--candidate-repo-path", exists=True, file_okay=False)
    ],
    baseline_config_out: Annotated[Path, typer.Option("--baseline-config-out")] = Path(
        "configs/wiki-root-default-location-recovery-baseline-v3.yml"
    ),
    candidate_config_out: Annotated[Path, typer.Option("--candidate-config-out")] = Path(
        "configs/wiki-root-default-location-recovery-candidate-v3.yml"
    ),
    selection_out: Annotated[Path, typer.Option("--selection-out")] = Path(
        "experiments/suites/wiki-root-default-location-recovery-dev-12-v3.json"
    ),
) -> None:
    """Freeze fresh paired inputs for the current-master recovery candidate."""

    write_recovery_inputs(
        baseline_repo_path=baseline_repo_path,
        candidate_repo_path=candidate_repo_path,
        baseline_config_out=baseline_config_out,
        candidate_config_out=candidate_config_out,
        selection_out=selection_out,
    )
    console.print(f"[green]Baseline config:[/] {baseline_config_out}")
    console.print(f"[green]Candidate config:[/] {candidate_config_out}")
    console.print(f"[green]Answer-blind selection:[/] {selection_out}")


@app.command("build-wiki-root-default-location-recovery-validation")
def build_wiki_root_default_location_recovery_validation(
    baseline_repo_path: Annotated[
        Path, typer.Option("--baseline-repo-path", exists=True, file_okay=False)
    ],
    candidate_repo_path: Annotated[
        Path, typer.Option("--candidate-repo-path", exists=True, file_okay=False)
    ],
    baseline_config_out: Annotated[Path, typer.Option("--baseline-config-out")] = Path(
        "configs/wiki-root-default-location-recovery-validation-baseline-v3.yml"
    ),
    candidate_config_out: Annotated[Path, typer.Option("--candidate-config-out")] = Path(
        "configs/wiki-root-default-location-recovery-validation-candidate-v3.yml"
    ),
    selection_out: Annotated[Path, typer.Option("--selection-out")] = Path(
        "experiments/suites/wiki-root-default-location-recovery-validation-18-v3.json"
    ),
) -> None:
    """Freeze the disjoint validation earned by an exact recovery repeat."""

    write_validation_inputs(
        baseline_repo_path=baseline_repo_path,
        candidate_repo_path=candidate_repo_path,
        baseline_config_out=baseline_config_out,
        candidate_config_out=candidate_config_out,
        selection_out=selection_out,
    )
    console.print(f"[green]Validation baseline config:[/] {baseline_config_out}")
    console.print(f"[green]Validation candidate config:[/] {candidate_config_out}")
    console.print(f"[green]Answer-blind validation selection:[/] {selection_out}")


@app.command("build-longmemeval-oracle-screen")
def build_longmemeval_oracle_screen(
    repo_path: Annotated[Path, typer.Option("--repo-path", exists=True, file_okay=False)],
    config_out: Annotated[Path, typer.Option("--config-out")] = Path(
        "runs/longmemeval-oracle-screen-v1.yml"
    ),
    selection_out: Annotated[Path, typer.Option("--selection-out")] = Path(
        "experiments/suites/longmemeval-oracle-screen-7-v1.json"
    ),
    allow_download: Annotated[bool, typer.Option("--allow-download")] = False,
) -> None:
    """Freeze a seven-case oracle-history prerequisite without model calls."""

    rows = load_frozen_oracle_rows(local_files_only=not allow_download)
    write_oracle_screen(
        rows,
        repo_path=repo_path,
        config_out=config_out,
        selection_out=selection_out,
    )
    console.print(f"[green]Private evaluation config:[/] {config_out}")
    console.print(f"[green]Answer-blind selection:[/] {selection_out}")
    console.print("[green]Prepared:[/] 7 oracle-history cases; no model calls were made.")


@app.command("everyday-import")
def everyday_import(
    source: Annotated[Path, typer.Option("--input", "-i", exists=True, file_okay=True)],
    candidates_out: Annotated[Path, typer.Option("--out", "-o")] = Path(
        "runs/everyday-export-candidates.jsonl"
    ),
    summary_out: Annotated[Path, typer.Option("--summary-out")] = Path(
        "runs/everyday-export-summary.json"
    ),
    source_format: Annotated[
        str, typer.Option("--source-format", help="auto, json, jsonl, csv, html, or text")
    ] = "auto",
    owner_confirmed_export: Annotated[
        bool,
        typer.Option(
            "--owner-confirmed-export",
            help="Confirm this is a manually exported file you authorize for local processing.",
        ),
    ] = False,
) -> None:
    if source_format not in {"auto", "json", "jsonl", "csv", "html", "text"}:
        raise typer.BadParameter("source format must be auto, json, jsonl, csv, html, or text")
    summary = import_user_export(
        source=source,
        candidates_out=candidates_out,
        summary_out=summary_out,
        source_format=source_format,
        owner_confirmed_export=owner_confirmed_export,
    )
    console.print(f"[green]Private candidates:[/] {candidates_out}")
    console.print(f"[green]Content-free summary:[/] {summary_out}")
    console.print(
        f"[green]Extracted:[/] {summary['user_message_count']} user-authored message(s); "
        "owner review is still required."
    )


@app.command("everyday-prepare")
def everyday_prepare(
    collection: Annotated[Path, typer.Option("--collection", exists=True, file_okay=True)],
    intake: Annotated[Path, typer.Option("--input", "-i", exists=True, file_okay=True)],
    repo_path: Annotated[Path, typer.Option("--repo-path", exists=True, file_okay=False)],
    config_out: Annotated[Path, typer.Option("--config-out")] = Path(
        "runs/everyday-scorecard-dev-v1.yml"
    ),
    selection_out: Annotated[Path, typer.Option("--selection-out")] = Path(
        "runs/everyday-scorecard-dev-v1-selection.json"
    ),
    base_url: Annotated[str, typer.Option("--base-url")] = "http://127.0.0.1:1234/v1",
    model: Annotated[str, typer.Option("--model")] = "liquid/lfm2.5-1.2b",
    quantization: Annotated[str, typer.Option("--quantization")] = "Q4_K_M",
    minimum_items: Annotated[int, typer.Option("--minimum-items", min=1)] = 40,
) -> None:
    selection = prepare_everyday_scorecard(
        collection_path=collection,
        intake_path=intake,
        product_repo=repo_path,
        config_out=config_out,
        selection_out=selection_out,
        base_url=base_url,
        model=model,
        quantization=quantization,
        minimum_items=minimum_items,
    )
    console.print(f"[green]Private evaluation config:[/] {config_out}")
    console.print(f"[green]Answer-blind selection:[/] {selection_out}")
    console.print(
        f"[green]Prepared:[/] {selection['item_count']} owner-reviewed task(s); "
        "no model calls were made."
    )


@app.command("helper-latency")
def helper_latency(
    campaign: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/helper-call-latency.json"),
) -> None:
    paths = write_helper_latency_report(campaign, out)
    console.print(f"[green]Helper-latency JSON:[/] {paths['json']}")
    console.print(f"[green]Helper-latency Markdown:[/] {paths['markdown']}")


@app.command("explicit-format-headroom")
def explicit_format_headroom(
    runs: Annotated[list[Path], typer.Argument(exists=True)],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path(
        "reports/explicit-format-headroom.json"
    ),
) -> None:
    paths = write_explicit_format_headroom(runs, out)
    console.print(f"[green]Explicit-format JSON:[/] {paths['json']}")
    console.print(f"[green]Explicit-format Markdown:[/] {paths['markdown']}")


@app.command("tool-call-syntax")
def tool_call_syntax(
    suite: Annotated[Path, typer.Option("--suite", exists=True, file_okay=True)],
    model: Annotated[str, typer.Option("--model")],
    quantization: Annotated[str, typer.Option("--quantization")],
    out: Annotated[Path, typer.Option("--out", "-o")],
    endpoint: Annotated[str, typer.Option("--endpoint")] = (
        "http://127.0.0.1:1234/v1/chat/completions"
    ),
    timeout_seconds: Annotated[int, typer.Option("--timeout-seconds", min=1)] = 120,
) -> None:
    result = run_tool_call_syntax_diagnostic(
        suite_path=suite,
        endpoint=endpoint,
        model=model,
        quantization=quantization,
        out=out,
        timeout_seconds=timeout_seconds,
    )
    console.print(f"[green]Tool-call syntax JSON:[/] {out}")
    console.print(f"[green]Tool-call syntax Markdown:[/] {out.with_suffix('.md')}")
    console.print(f"[green]Counts:[/] {result['summary']['counts']}")


@app.command("structured-output-headroom")
def structured_output_headroom(
    suite: Annotated[Path, typer.Option("--suite", exists=True, file_okay=True)],
    model: Annotated[str, typer.Option("--model")],
    quantization: Annotated[str, typer.Option("--quantization")],
    out: Annotated[Path, typer.Option("--out", "-o")],
    endpoint: Annotated[str, typer.Option("--endpoint")] = (
        "http://127.0.0.1:1234/v1/chat/completions"
    ),
    timeout_seconds: Annotated[int, typer.Option("--timeout-seconds", min=1)] = 120,
) -> None:
    result = run_structured_output_headroom(
        suite_path=suite,
        endpoint=endpoint,
        model=model,
        quantization=quantization,
        out=out,
        timeout_seconds=timeout_seconds,
    )
    console.print(f"[green]Structured-output JSON:[/] {out}")
    console.print(f"[green]Structured-output Markdown:[/] {out.with_suffix('.md')}")
    console.print(f"[green]Summary:[/] {result['summary']}")


@app.command("answer-blind-attribution")
def answer_blind_attribution(
    runs: Annotated[list[Path], typer.Argument(exists=True)],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path(
        "reports/answer-blind-attribution.json"
    ),
) -> None:
    paths = write_answer_blind_attribution(runs, out)
    console.print(f"[green]Answer-blind JSON:[/] {paths['json']}")
    console.print(f"[green]Answer-blind Markdown:[/] {paths['markdown']}")


@app.command("answer-blind-discovery")
def answer_blind_discovery(
    runs: Annotated[list[Path], typer.Argument(exists=True)],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/answer-blind-discovery.json"),
    cohort_name: Annotated[
        str | None,
        typer.Option(
            "--cohort-name",
            help="Explicitly combine disjoint wave suites under one public cohort label.",
        ),
    ] = None,
) -> None:
    """Summarize disjoint harness-only discovery runs using safe fields only."""

    paths = write_answer_blind_discovery(runs, out, cohort_name=cohort_name)
    console.print(f"[green]Answer-blind discovery JSON:[/] {paths['json']}")
    console.print(f"[green]Answer-blind discovery Markdown:[/] {paths['markdown']}")


@app.command("answer-blind-census")
def answer_blind_census(
    runs: Annotated[list[Path], typer.Argument(exists=True)],
    census_name: Annotated[
        str,
        typer.Option(
            "--census-name",
            help="Public label for the disjoint cross-cohort outcome census.",
        ),
    ],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/answer-blind-census.json"),
) -> None:
    """Aggregate compatible, disjoint harness discoveries across suite configs."""

    paths = write_answer_blind_census(runs, out, census_name=census_name)
    console.print(f"[green]Answer-blind census JSON:[/] {paths['json']}")
    console.print(f"[green]Answer-blind census Markdown:[/] {paths['markdown']}")


@app.command()
def run(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)],
    target: Annotated[str, typer.Option("--target", "-t")],
    label: Annotated[str, typer.Option("--label", "-l")],
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    bench_config = load_config(config)
    if target not in bench_config.targets:
        raise typer.BadParameter(f"Unknown target '{target}'.")

    target_config = bench_config.targets[target]
    if target_config.adapter != "sir-thaddeus":
        raise typer.BadParameter(f"Unsupported target adapter '{target_config.adapter}'.")

    run_dir = run_sir_thaddeus_target(
        target_name=target,
        config=target_config,
        label=label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Run captured:[/] {run_dir}")


@app.command()
def compare(
    before: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    after: Annotated[Path, typer.Argument(exists=True, file_okay=False)],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/prepost.md"),
    fail_on_regression: Annotated[bool, typer.Option("--fail-on-regression")] = False,
) -> None:
    report = compare_runs(before, after)
    json_path = write_comparison_report(report, out)
    console.print(f"[green]Markdown report:[/] {out}")
    console.print(f"[green]JSON report:[/] {json_path}")
    if fail_on_regression and report.has_regressions():
        raise typer.Exit(1)


@app.command()
def chart(
    runs: Annotated[list[Path], typer.Argument(exists=True, file_okay=False)],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/chart.html"),
    labels: Annotated[list[str] | None, typer.Option("--label", "-l")] = None,
) -> None:
    json_path = write_run_chart(runs, labels or [], out)
    console.print(f"[green]Chart:[/] {out}")
    console.print(f"[green]Chart data:[/] {json_path}")


@app.command()
def dashboard(
    runs: Annotated[list[Path], typer.Argument(exists=True, file_okay=False)],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/dashboard.html"),
    preflight: Annotated[
        Path | None, typer.Option("--preflight", exists=True, file_okay=True)
    ] = None,
) -> None:
    json_path = write_dashboard(runs, out, preflight_path=preflight)
    console.print(f"[green]Dashboard:[/] {out}")
    console.print(f"[green]Dashboard data:[/] {json_path}")


@app.command("leaderboard-scorecard")
def leaderboard_scorecard(
    runs: Annotated[list[Path], typer.Argument(exists=True, file_okay=False)],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/leaderboard-scorecard.html"),
    preflight: Annotated[
        Path | None, typer.Option("--preflight", exists=True, file_okay=True)
    ] = None,
    comparison: Annotated[
        Path | None, typer.Option("--comparison", exists=True, file_okay=True)
    ] = None,
    title: Annotated[str, typer.Option("--title")] = "LFM 2.5 1.2B Real Benchmark Scorecard",
) -> None:
    json_path = write_leaderboard_scorecard(
        runs,
        out,
        preflight_path=preflight,
        comparison_path=comparison,
        title=title,
    )
    console.print(f"[green]Leaderboard scorecard:[/] {out}")
    console.print(f"[green]Leaderboard data:[/] {json_path}")


@app.command()
def audit(
    runs: Annotated[list[Path], typer.Argument(exists=True, file_okay=False)],
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/audit"),
) -> None:
    paths = write_audit_package(runs, out)
    console.print(f"[green]Audit results:[/] {paths['results']}")
    console.print(f"[green]Audit summary:[/] {paths['summary']}")
    console.print(f"[green]Audit report:[/] {paths['report']}")
    console.print(f"[green]Audit HTML:[/] {paths['html']}")
    console.print(f"[green]Failures:[/] {paths['failures']}")
    console.print(f"[green]Extreme scores:[/] {paths['extreme_scores']}")
    console.print(f"[green]Red flags:[/] {paths['red_flags']}")


@app.command()
def validate(
    source: Annotated[Path, typer.Option("--input", "-i", exists=True)],
    out: Annotated[Path | None, typer.Option("--out", "-o")] = None,
    fail_on_error: Annotated[bool, typer.Option("--fail-on-error")] = False,
) -> None:
    report = validate_audit_source(source)
    rendered = render_validation_report(report)
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
        console.print(f"[green]Validation report:[/] {out}")
    else:
        console.print(rendered)
    if fail_on_error and report["error_count"]:
        raise typer.Exit(1)


@app.command()
def inspect(
    source: Annotated[Path, typer.Option("--input", "-i", exists=True)],
    suite: Annotated[str | None, typer.Option("--suite", "-s")] = None,
    mode: Annotated[str | None, typer.Option("--mode", "-m")] = None,
    where: Annotated[list[str] | None, typer.Option("--where", "-w")] = None,
    limit: Annotated[int, typer.Option("--limit", min=1)] = 20,
    out: Annotated[Path | None, typer.Option("--out", "-o")] = None,
) -> None:
    rows = inspect_result_rows(
        load_result_rows(source),
        suite=suite,
        mode=mode,
        where=where,
        limit=limit,
    )
    rendered = render_inspection(rows)
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(rendered, encoding="utf-8")
        console.print(f"[green]Inspection report:[/] {out}")
    else:
        console.print(rendered)


@eval_app.command("run")
def eval_run(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)],
    suite: Annotated[str, typer.Option("--suite", "-s")],
    provider: Annotated[str, typer.Option("--provider", "-p")],
    label: Annotated[str, typer.Option("--label", "-l")],
    modes: Annotated[list[str], typer.Option("--mode", "-m")] = ["raw", "harness_full"],
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
    max_items: Annotated[int | None, typer.Option("--max-items", min=1)] = None,
    max_case_evaluations: Annotated[
        int, typer.Option("--max-case-evals", min=1)
    ] = DEFAULT_MAX_CASE_EVALUATIONS,
    allow_large_campaign: Annotated[bool, typer.Option("--allow-large-campaign")] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    config_data = load_eval_config(config)
    if suite not in config_data.suites:
        raise typer.BadParameter(f"No suites.{suite} entry found in {config}.")
    if provider not in config_data.providers:
        raise typer.BadParameter(f"No providers.{provider} entry found in {config}.")
    plan = build_evaluation_plan(
        [config_data.suites[suite].items],
        max_items=max_items,
        modes=len(modes),
    )
    _enforce_cli_budget(plan, max_case_evaluations, allow_large_campaign)
    _print_evaluation_plan(plan)
    if dry_run:
        console.print("[yellow]Dry run only; no model or harness calls were made.[/]")
        return

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name=suite,
        provider_name=provider,
        modes=modes,
        label=label,
        runs_dir=runs_dir,
        max_items=max_items,
        max_case_evaluations=max_case_evaluations,
        allow_large_campaign=allow_large_campaign,
    )
    for run_dir in run_dirs:
        console.print(f"[green]Eval run captured:[/] {run_dir}")


@eval_app.command("matrix")
def eval_matrix(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)],
    suites: Annotated[list[str], typer.Option("--suite", "-s")],
    providers: Annotated[list[str], typer.Option("--provider", "-p")],
    label: Annotated[str, typer.Option("--label", "-l")],
    modes: Annotated[list[str], typer.Option("--mode", "-m")] = ["raw", "harness_full"],
    runs: Annotated[int, typer.Option("--runs", min=1)] = 1,
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
    max_items: Annotated[int | None, typer.Option("--max-items", min=1)] = None,
    max_case_evaluations: Annotated[
        int, typer.Option("--max-case-evals", min=1)
    ] = DEFAULT_MAX_CASE_EVALUATIONS,
    allow_large_campaign: Annotated[bool, typer.Option("--allow-large-campaign")] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
) -> None:
    config_data = load_eval_config(config)
    missing_suites = [suite for suite in suites if suite not in config_data.suites]
    missing_providers = [
        provider for provider in providers if provider not in config_data.providers
    ]
    if missing_suites:
        raise typer.BadParameter(f"Unknown suite(s): {', '.join(missing_suites)}")
    if missing_providers:
        raise typer.BadParameter(f"Unknown provider(s): {', '.join(missing_providers)}")
    plan = build_evaluation_plan(
        [config_data.suites[suite].items for suite in suites],
        max_items=max_items,
        modes=len(modes),
        providers=len(providers),
        repeats=runs,
    )
    _enforce_cli_budget(plan, max_case_evaluations, allow_large_campaign)
    _print_evaluation_plan(plan)
    if dry_run:
        console.print("[yellow]Dry run only; no model or harness calls were made.[/]")
        return

    captured: list[Path] = []
    for run_index in range(runs):
        repeat_suffix = f"-r{run_index + 1}" if runs > 1 else ""
        for suite in suites:
            for provider in providers:
                run_label = f"{label}-{suite}-{provider}{repeat_suffix}"
                captured.extend(
                    run_eval_suite(
                        config_path=config,
                        suite_name=suite,
                        provider_name=provider,
                        modes=modes,
                        label=run_label,
                        runs_dir=runs_dir,
                        max_items=max_items,
                        max_case_evaluations=max_case_evaluations,
                        allow_large_campaign=allow_large_campaign,
                    )
                )
    for run_dir in captured:
        console.print(f"[green]Eval run captured:[/] {run_dir}")


@eval_app.command("project-tool-evidence")
def eval_project_tool_evidence(
    source_run: Annotated[Path, typer.Option("--source-run", exists=True)],
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)],
    suite: Annotated[str, typer.Option("--suite", "-s")],
    label: Annotated[str, typer.Option("--label", "-l")],
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    run_dir = write_tool_evidence_projection(
        source_run=source_run,
        config_path=config,
        suite_name=suite,
        label=label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Projection oracle captured:[/] {run_dir}")


@eval_app.command("project-literal-response")
def eval_project_literal_response(
    source_run: Annotated[Path, typer.Option("--source-run", exists=True)],
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)],
    suite: Annotated[str, typer.Option("--suite", "-s")],
    label: Annotated[str, typer.Option("--label", "-l")],
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    run_dir = write_literal_response_projection(
        source_run=source_run,
        config_path=config,
        suite_name=suite,
        label=label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Literal-response oracle captured:[/] {run_dir}")


def _enforce_cli_budget(
    plan: EvaluationPlan,
    max_case_evaluations: int,
    allow_large_campaign: bool,
) -> None:
    try:
        enforce_case_budget(
            plan,
            max_case_evaluations=max_case_evaluations,
            allow_large_campaign=allow_large_campaign,
        )
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc


def _print_evaluation_plan(plan: EvaluationPlan) -> None:
    table = Table(title="Evaluation plan (before model calls)")
    table.add_column("Requested")
    table.add_column("Selected")
    table.add_column("Modes")
    table.add_column("Providers")
    table.add_column("Repeats")
    table.add_column("Case evals")
    table.add_column("Selection")
    table.add_row(
        str(plan.requested_items),
        str(plan.selected_items),
        str(plan.modes),
        str(plan.providers),
        str(plan.repeats),
        str(plan.case_evaluations),
        plan.selection_fingerprint[:12],
    )
    console.print(table)


@app.command()
def brief(
    source: Annotated[Path, typer.Option("--source", "-s", exists=True, file_okay=True)] = Path(
        "reports/gemma4-frontier-scorecard.json"
    ),
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/leaderboard-brief.md"),
) -> None:
    brief_path = write_leaderboard_brief(source, out)
    console.print(f"[green]Leaderboard brief:[/] {brief_path}")


@preflight_app.command("leaderboard")
def preflight_leaderboard(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)] = Path(
        "bench-leaderboard.yml"
    ),
    out: Annotated[Path, typer.Option("--out", "-o")] = Path("reports/leaderboard-preflight.json"),
    check_remote: Annotated[bool, typer.Option("--check-remote/--no-check-remote")] = True,
    fail_on_blocked: Annotated[bool, typer.Option("--fail-on-blocked")] = False,
) -> None:
    bench_config = load_config(config)
    report = run_leaderboard_preflight(
        bench_config,
        cwd=config.parent if config.parent != Path("") else Path("."),
        check_remote=check_remote,
    )
    write_preflight_report(report, out)
    _print_preflight_table(report.checks)
    console.print(f"[green]Preflight data:[/] {out}")
    if fail_on_blocked and report.blocked:
        raise typer.Exit(1)


@reference_app.command("mmlu")
def reference_mmlu(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)],
    label: Annotated[str, typer.Option("--label", "-l")],
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    bench_config = load_config(config)
    if "mmlu" not in bench_config.reference_benchmarks:
        raise typer.BadParameter("No reference_benchmarks.mmlu entry found in config.")

    run_dir = run_reference_benchmark(
        name="mmlu",
        config=bench_config.reference_benchmarks["mmlu"],
        label=label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Reference run captured:[/] {run_dir}")


def _print_preflight_table(checks) -> None:
    table = Table(title="Leaderboard Preflight")
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Detail")
    table.add_column("Next action")
    colors = {"ok": "green", "warn": "yellow", "blocked": "red"}
    for check in checks:
        table.add_row(
            check.name,
            f"[{colors.get(check.status, 'white')}]{check.status}[/]",
            check.detail,
            check.next_action or "",
        )
    console.print(table)


@reference_app.command("benchmark")
def reference_benchmark(
    name: Annotated[str, typer.Argument()],
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)],
    label: Annotated[str, typer.Option("--label", "-l")],
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
    allow_long_run: Annotated[
        bool,
        typer.Option(
            "--allow-long-run", help="Permit full leaderboard-scale runs that can take hours."
        ),
    ] = False,
) -> None:
    bench_config = load_config(config)
    if name not in bench_config.reference_benchmarks:
        raise typer.BadParameter(f"No reference_benchmarks.{name} entry found in config.")

    benchmark_config = bench_config.reference_benchmarks[name]
    if _requires_long_run_confirmation(name, benchmark_config) and not allow_long_run:
        raise typer.BadParameter(
            f"{name} is a long-running benchmark. Use --allow-long-run to run it intentionally, "
            "or choose a sampled/local iteration lane."
        )

    run_dir = run_reference_benchmark(
        name=name,
        config=benchmark_config,
        label=label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Reference run captured:[/] {run_dir}")


@harness_app.command("benchmark")
def harness_benchmark(
    name: Annotated[str, typer.Argument()],
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)],
    label: Annotated[str, typer.Option("--label", "-l")],
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    bench_config = load_config(config)
    if name not in bench_config.harness_benchmarks:
        raise typer.BadParameter(f"No harness_benchmarks.{name} entry found in config.")

    run_dir = run_sir_thaddeus_benchmark(
        name=name,
        config=bench_config.harness_benchmarks[name],
        label=label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Harness benchmark captured:[/] {run_dir}")


@reference_app.command("aime25")
def reference_aime25(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)] = Path(
        "bench-leaderboard.yml"
    ),
    label: Annotated[str | None, typer.Option("--label", "-l")] = None,
    pilot: Annotated[bool, typer.Option("--pilot/--full")] = True,
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    _run_named_reference(
        name="aime25-gemma4-pilot" if pilot else "aime25-gemma4-full",
        config=config,
        label=label or ("gemma4-aime25-pilot" if pilot else "gemma4-aime25-full"),
        runs_dir=runs_dir,
    )


@reference_app.command("gpqa-diamond")
def reference_gpqa_diamond(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)] = Path(
        "bench-leaderboard.yml"
    ),
    label: Annotated[str | None, typer.Option("--label", "-l")] = None,
    pilot: Annotated[bool, typer.Option("--pilot/--full")] = True,
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    _run_named_reference(
        name="gpqa-diamond-gemma4-pilot" if pilot else "gpqa-diamond-gemma4-full",
        config=config,
        label=label or ("gemma4-gpqa-diamond-pilot" if pilot else "gemma4-gpqa-diamond-full"),
        runs_dir=runs_dir,
    )


@reference_app.command("swebench-verified")
def reference_swebench_verified(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)] = Path(
        "bench-leaderboard.yml"
    ),
    label: Annotated[str | None, typer.Option("--label", "-l")] = None,
    pilot: Annotated[bool, typer.Option("--pilot/--full")] = True,
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    _run_named_reference(
        name="swebench-verified-gemma4-pilot" if pilot else "swebench-verified-gemma4-full",
        config=config,
        label=label
        or ("gemma4-swebench-verified-pilot" if pilot else "gemma4-swebench-verified-full"),
        runs_dir=runs_dir,
    )


@reference_app.command("swebench-verified-chunk")
def reference_swebench_verified_chunk(
    slice: Annotated[str, typer.Option("--slice", help="SWE-bench slice such as 10:20.")],
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)] = Path(
        "bench-leaderboard.yml"
    ),
    base_name: Annotated[
        str,
        typer.Option("--base-name", help="Full prediction reference_benchmarks key to chunk."),
    ] = "swebench-verified-gemma4-full",
    label: Annotated[str | None, typer.Option("--label", "-l")] = None,
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    bench_config = load_config(config)
    if base_name not in bench_config.reference_benchmarks:
        raise typer.BadParameter(f"No reference_benchmarks.{base_name} entry found in config.")

    chunk_config = _swebench_chunk_config(bench_config.reference_benchmarks[base_name], slice)
    chunk_label = label or f"{base_name}-chunk-{slice.replace(':', '-')}"
    run_dir = run_reference_benchmark(
        name=f"{base_name}-chunk-{slice.replace(':', '-')}",
        config=chunk_config,
        label=chunk_label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Reference run captured:[/] {run_dir}")


@reference_app.command("swebench-verified-next")
def reference_swebench_verified_next(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)] = Path(
        "bench-leaderboard.yml"
    ),
    chunk_size: Annotated[
        int, typer.Option("--chunk-size", min=1, help="Number of SWE-bench instances to add.")
    ] = 10,
    base_name: Annotated[
        str,
        typer.Option("--base-name", help="Full prediction reference_benchmarks key to continue."),
    ] = "swebench-verified-gemma4-full",
    label: Annotated[str | None, typer.Option("--label", "-l")] = None,
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    bench_config = load_config(config)
    if base_name not in bench_config.reference_benchmarks:
        raise typer.BadParameter(f"No reference_benchmarks.{base_name} entry found in config.")

    base_config = bench_config.reference_benchmarks[base_name]
    slice_value = _next_swebench_slice(base_config, chunk_size)
    if slice_value is None:
        expected = base_config.expected_samples or 500
        console.print(
            f"[green]SWE-bench full predictions already contain {expected} expected item(s).[/]"
        )
        raise typer.Exit(0)

    chunk_config = _swebench_chunk_config(base_config, slice_value)
    chunk_label = label or f"{base_name}-chunk-{slice_value.replace(':', '-')}"
    run_dir = run_reference_benchmark(
        name=f"{base_name}-chunk-{slice_value.replace(':', '-')}",
        config=chunk_config,
        label=chunk_label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Reference run captured:[/] {run_dir}")


@reference_app.command("swebench-verified-local-eval")
def reference_swebench_verified_local_eval(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)] = Path(
        "bench-leaderboard.yml"
    ),
    label: Annotated[str, typer.Option("--label", "-l")] = "gemma4-swebench-verified-local-eval",
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    _run_named_reference(
        name="swebench-verified-gemma4-pilot-local-eval",
        config=config,
        label=label,
        runs_dir=runs_dir,
    )


@reference_app.command("swebench-verified-official-eval")
def reference_swebench_verified_official_eval(
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)] = Path(
        "bench-leaderboard.yml"
    ),
    label: Annotated[str | None, typer.Option("--label", "-l")] = None,
    pilot: Annotated[bool, typer.Option("--pilot/--full")] = True,
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    _run_named_reference(
        name=(
            "swebench-verified-gemma4-pilot-official-eval"
            if pilot
            else "swebench-verified-gemma4-full-official-eval"
        ),
        config=config,
        label=label
        or (
            "gemma4-swebench-verified-pilot-official-eval"
            if pilot
            else "gemma4-swebench-verified-full-official-eval"
        ),
        runs_dir=runs_dir,
    )


@reference_app.command("direct")
def reference_direct(
    name: Annotated[str, typer.Argument()],
    config: Annotated[Path, typer.Option("--config", "-c", exists=True, file_okay=True)],
    label: Annotated[str, typer.Option("--label", "-l")],
    runs_dir: Annotated[Path, typer.Option("--runs-dir")] = Path("runs"),
) -> None:
    bench_config = load_config(config)
    if name not in bench_config.direct_evals:
        raise typer.BadParameter(f"No direct_evals.{name} entry found in config.")

    run_dir = run_direct_eval(
        name=name,
        config=bench_config.direct_evals[name],
        label=label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Direct eval captured:[/] {run_dir}")


def _requires_long_run_confirmation(name: str, config: ReferenceBenchmarkConfig) -> bool:
    family = (config.benchmark_family or "").lower()
    if (
        family in {"mmlu", "mmlu-pro"}
        and config.leaderboard_comparable
        and (config.expected_samples or 0) >= 1000
    ):
        return True
    if "swe-bench" in family or "swebench" in family:
        return "full" in name
    return False


def _run_named_reference(*, name: str, config: Path, label: str, runs_dir: Path) -> None:
    bench_config = load_config(config)
    if name not in bench_config.reference_benchmarks:
        raise typer.BadParameter(f"No reference_benchmarks.{name} entry found in config.")

    run_dir = run_reference_benchmark(
        name=name,
        config=bench_config.reference_benchmarks[name],
        label=label,
        runs_dir=runs_dir,
    )
    console.print(f"[green]Reference run captured:[/] {run_dir}")


def _swebench_chunk_config(
    config: ReferenceBenchmarkConfig, slice_value: str
) -> ReferenceBenchmarkConfig:
    _validate_swebench_slice(slice_value)
    return config.model_copy(
        update={
            "command": _with_swebench_slice(config.command, slice_value),
            "clean_output_path": False,
            "methodology": f"{config.methodology or ''} Chunked generation slice {slice_value} into the shared full output directory.".strip(),
            "notes": f"{config.notes or ''} This chunk preserves existing full-run predictions and can be resumed.".strip(),
        }
    )


def _validate_swebench_slice(slice_value: str) -> None:
    parts = slice_value.split(":")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise typer.BadParameter("Slice must be in START:END form, for example 10:20.")
    start, end = (int(part) for part in parts)
    if start < 0 or end <= start:
        raise typer.BadParameter("Slice end must be greater than start.")


def _with_swebench_slice(command: list[str], slice_value: str) -> list[str]:
    cleaned = []
    skip_next = False
    for item in command:
        if skip_next:
            skip_next = False
            continue
        if item == "--slice":
            skip_next = True
            continue
        cleaned.append(item)

    insert_at = len(cleaned)
    for marker in ("--workers", "--output"):
        if marker in cleaned:
            insert_at = cleaned.index(marker)
            break
    return cleaned[:insert_at] + ["--slice", slice_value] + cleaned[insert_at:]


def _next_swebench_slice(config: ReferenceBenchmarkConfig, chunk_size: int) -> str | None:
    if chunk_size < 1:
        raise typer.BadParameter("Chunk size must be at least 1.")
    expected = config.expected_samples or 500
    count = _swebench_prediction_count(config)
    if count >= expected:
        return None
    return f"{count}:{min(count + chunk_size, expected)}"


def _swebench_prediction_count(config: ReferenceBenchmarkConfig) -> int:
    if not config.output_path:
        return 0
    output_path = (
        config.output_path if config.output_path.is_absolute() else config.cwd / config.output_path
    )
    preds_path = output_path / "preds.json" if output_path.suffix == "" else output_path
    if not preds_path.exists():
        return 0
    try:
        payload = json.loads(preds_path.read_text(encoding="utf-8-sig"))
    except Exception:
        return 0
    return len(payload) if isinstance(payload, dict) else 0


if __name__ == "__main__":
    # Without this, `python -m benchrun.cli ...` imports the module, runs no
    # command, and exits 0. A verification step invoked that way would report
    # success without verifying anything, which is worse than not running it.
    app()
