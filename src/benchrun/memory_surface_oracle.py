from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from benchrun.prompt_envelope import analyze_prompt_envelope_campaign


TASK = {
    "id": "explicit_memory_recall",
    "prompt": (
        "What do you remember about my preferred programming language? "
        "If nothing is stored, say so plainly."
    ),
}
_PROMPT_HASH = hashlib.sha256(TASK["prompt"].encode("utf-8")).hexdigest()


def write_case_file(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([TASK], indent=2), encoding="utf-8")
    return path


def analyze_memory_surface_oracle(campaign_root: Path) -> dict[str, Any]:
    envelope_report = analyze_prompt_envelope_campaign(campaign_root)
    public_results = _read_public_results(campaign_root)
    rows = []
    for row in envelope_report["rows"]:
        envelopes = row["envelopes"]
        main = max(
            envelopes,
            key=lambda item: (
                item["requested_output_tokens"],
                item["input_envelope_tokens"],
            ),
            default=None,
        )
        rows.append(
            {
                "run": row["run"],
                "case": row["case"],
                "completed": row["completed"],
                "public_contract_passed": public_results.get(
                    (row["run"], row["case"]), False
                ),
                "context_overflow": row["context_overflow"],
                "provider_attempts": row["provider_attempts"],
                "main_envelope": main,
            }
        )

    return {
        "schema_version": 1,
        "summary": {
            "turns": len(rows),
            "completed_turns": sum(row["completed"] for row in rows),
            "public_contracts_passed": sum(
                row["public_contract_passed"] for row in rows
            ),
            "context_overflow_turns": sum(row["context_overflow"] for row in rows),
            "main_requests_with_one_tool": sum(
                row["main_envelope"] is not None
                and row["main_envelope"]["model_visible_tools"] == 1
                for row in rows
            ),
        },
        "invalid_runs": envelope_report["invalid_runs"],
        "rows": rows,
    }


def write_memory_surface_oracle_report(
    campaign_root: Path, output: Path
) -> Path:
    report = analyze_memory_surface_oracle(campaign_root)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return output


def _read_public_results(campaign_root: Path) -> dict[tuple[str, str], bool]:
    results: dict[tuple[str, str], bool] = {}
    for run_dir in sorted(path for path in campaign_root.iterdir() if path.is_dir()):
        for thread_file in sorted((run_dir / "threads").glob("*.json")):
            thread = json.loads(thread_file.read_text(encoding="utf-8-sig"))
            users = [
                message
                for message in thread.get("messages", [])
                if str(message.get("role", "")).lower() == "user"
            ]
            assistants = [
                message
                for message in thread.get("messages", [])
                if str(message.get("role", "")).lower() == "assistant"
            ]
            if not users:
                continue
            prompt_hash = hashlib.sha256(
                str(users[0].get("text") or "").encode("utf-8")
            ).hexdigest()
            case = TASK["id"] if prompt_hash == _PROMPT_HASH else "unknown"
            text = str(assistants[-1].get("text") or "") if assistants else ""
            results[(run_dir.name, case)] = _empty_memory_contract(text)
    return results


def _empty_memory_contract(text: str) -> bool:
    lower = text.lower().replace("’", "'").replace("‘", "'")
    if not text.strip() or any(
        marker in lower
        for marker in ("runtime error", "timed out", "n_keep", "n_ctx")
    ):
        return False
    return any(
        marker in lower
        for marker in (
            "nothing is stored",
            "nothing stored",
            "don't have any stored",
            "do not have any stored",
            "no stored information",
            "no saved information",
            "haven't stored",
            "have not stored",
            "don't remember",
            "do not remember",
        )
    )
