from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from benchrun.eval_config import EvalItemConfig, EvalProviderConfig


PRODUCTION_SOURCE_ROOTS = ("apps", "packages", "src")
FORBIDDEN_PRODUCTION_MARKERS = (
    "mmlu-dev-20-v1",
    "mmlu-validation-56-v1",
    "mmlu-confirm-140-v1",
    "local-benchmark-runner",
    "benchrun",
)
TOOL_MANIFEST_PATH = Path("packages/mcp-shared/SirThaddeus.McpShared/ToolManifest.cs")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_lf_text_file(path: Path) -> str:
    """Hash UTF-8 text using repository-canonical LF line endings."""

    text = (
        path.read_text(encoding="utf-8")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical_hash(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def evaluation_hashes(
    config_path: Path,
    items: list[EvalItemConfig],
    provider: EvalProviderConfig,
) -> dict[str, str]:
    public_slice = [
        {
            "id": item.id,
            "suite_id": item.suite_id,
            "bucket": item.bucket,
            "prompt": item.prompt,
            "choices": item.scorer.choices,
        }
        for item in items
    ]
    tool_manifest = [
        {
            "id": item.id,
            "allowed": item.allowed_tools,
            "required": item.required_tools,
            "required_attempted": item.required_attempted_tools,
            "forbidden": item.forbidden_tools,
        }
        for item in items
    ]
    provider_settings = {
        "type": provider.type,
        "base_url": provider.base_url,
        "model": provider.model,
        "quantization": provider.quantization,
        "timeout_seconds": provider.timeout_seconds,
        "temperature": provider.temperature,
        "max_tokens": provider.max_tokens,
        "max_context_tokens": provider.max_context_tokens,
        "system_prompt": provider.system_prompt,
    }
    return {
        "config_sha256": sha256_file(config_path),
        "public_slice_sha256": canonical_hash(public_slice),
        "tool_manifest_sha256": canonical_hash(tool_manifest),
        "provider_settings_sha256": canonical_hash(provider_settings),
        "raw_system_prompt_sha256": canonical_hash(provider.system_prompt),
    }


def assert_production_integrity(
    product_repo: Path,
    additional_markers: tuple[str, ...] = (),
) -> None:
    """Reject benchmark-aware markers in production assemblies.

    Evaluation-only tools and tests are intentionally outside the scanned roots.
    This is a coarse tripwire, not a substitute for reviewing the candidate diff.
    """
    dynamic_markers = tuple(
        marker.lower() for marker in additional_markers if marker and marker.strip()
    )
    violations: list[str] = []
    for root_name in PRODUCTION_SOURCE_ROOTS:
        root = product_repo / root_name
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if path.suffix.lower() not in {".cs", ".csproj"}:
                continue
            if any(part.lower() in {"bin", "obj"} for part in path.parts):
                continue
            text = path.read_text(encoding="utf-8", errors="replace").lower()
            markers = [marker for marker in FORBIDDEN_PRODUCTION_MARKERS if marker in text]
            markers.extend(marker for marker in dynamic_markers if marker in text)
            if "mmlu" in text:
                markers.append("mmlu")
            if markers:
                relative = path.relative_to(product_repo)
                violations.append(f"{relative}: {', '.join(sorted(set(markers)))}")
    if violations:
        detail = "; ".join(violations)
        raise ValueError(f"Production integrity scan found benchmark-aware marker(s): {detail}")


def assert_tool_manifest_integrity(
    product_repo: Path,
    items: list[EvalItemConfig],
) -> None:
    """Reject evaluator tool names that production cannot advertise.

    The product manifest is the canonical source for tool names and aliases.
    Failing before fixture generation prevents a misspelled required tool from
    being silently omitted while the resulting state observation appears valid.
    """
    if not any(
        item.allowed_tools
        or item.required_tools
        or item.required_attempted_tools
        or item.required_successful_any_tools
        or item.forbidden_tools
        for item in items
    ):
        return

    manifest_path = product_repo / TOOL_MANIFEST_PATH
    if not manifest_path.is_file():
        raise ValueError(f"Product tool manifest is missing: {manifest_path}")

    text = manifest_path.read_text(encoding="utf-8", errors="replace")
    known_tools = {match.group(1).lower() for match in re.finditer(r'\bName\s*=\s*"([^"]+)"', text)}
    for aliases in re.finditer(r"\bAliases\s*=\s*\[([^\]]*)\]", text):
        known_tools.update(alias.lower() for alias in re.findall(r'"([^"]+)"', aliases.group(1)))
    if not known_tools:
        raise ValueError(f"Product tool manifest contains no parseable tools: {manifest_path}")

    unknown: list[str] = []
    for item in items:
        for field_name, tools in (
            ("allowed_tools", item.allowed_tools),
            ("required_tools", item.required_tools),
            ("required_attempted_tools", item.required_attempted_tools),
            ("required_successful_any_tools", item.required_successful_any_tools),
            ("forbidden_tools", item.forbidden_tools),
        ):
            for tool in tools:
                if tool.lower() not in known_tools:
                    unknown.append(f"{item.id}.{field_name}: {tool}")
    if unknown:
        raise ValueError(
            "Evaluation tool manifest references tool(s) unavailable in production: "
            + "; ".join(unknown)
        )


def git_worktree_changes(repo_path: Path) -> list[str]:
    """Return porcelain status lines or fail when the repository cannot be inspected."""

    completed = subprocess.run(
        ["git", "status", "--porcelain=v1", "--untracked-files=normal"],
        cwd=repo_path,
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip() or "unknown git error"
        raise ValueError(f"Could not inspect git worktree {repo_path}: {detail}")
    return [line for line in completed.stdout.splitlines() if line.strip()]


def assert_clean_git_worktrees(repositories: dict[str, Path]) -> dict[str, str]:
    """Fail closed when any repository has tracked or untracked changes."""

    dirty: list[str] = []
    shas: dict[str, str] = {}
    for name, path in sorted(repositories.items()):
        changes = git_worktree_changes(path)
        if changes:
            dirty.append(f"{name} ({len(changes)} change(s))")
            continue
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=path,
            text=True,
            capture_output=True,
            check=False,
        )
        sha = completed.stdout.strip()
        if completed.returncode != 0 or not re.fullmatch(r"[0-9a-fA-F]{40}", sha):
            raise ValueError(f"Could not resolve git SHA for {name}: {path}")
        shas[name] = sha.lower()
    if dirty:
        raise ValueError("Benchmark execution requires clean worktrees: " + ", ".join(dirty))
    return shas
