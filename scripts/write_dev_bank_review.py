from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from benchrun.fresh_outcome_discovery_v3 import fresh_outcome_v3_source_tasks


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "eval" / "banks" / "dev" / "FRESH_32_REVIEW.md"


def main() -> None:
    tasks = fresh_outcome_v3_source_tasks()
    categories = Counter(str(task["category"]) for task in tasks)
    lines = [
        "# Existing 32-case development bank: full review ledger",
        "",
        "> Private development artifact. This is consumed evidence, not a sealed holdout.",
        "",
        "This ledger exposes every prompt, expected/scorer contract, fixture/state setup, tool rule, "
        "and canary so the bank's standards and family dependence can be judged directly.",
        "",
        f"Cases: {len(tasks)}",
        "",
        "Category counts: " + ", ".join(f"`{key}`={value}" for key, value in sorted(categories.items())),
        "",
    ]
    for index, task in enumerate(tasks, start=1):
        lines.extend(
            [
                f"## {index:02d}. {task['id']}",
                "",
                f"- Stage / category: `{task['stage']}` / `{task['category']}`",
                f"- Public taxonomy source: `{task['source_family']}`",
                f"- Prompt: {task['prompt']}",
                f"- Scorer: `{json.dumps(task['scorer'], ensure_ascii=False, sort_keys=True)}`",
                f"- Allowed tools: `{json.dumps(task.get('allowed_tools', []))}`",
                f"- Required tools: `{json.dumps(task.get('required_tools', []))}`",
                f"- Forbidden tools: `{json.dumps(task.get('forbidden_tools', []))}`",
                f"- State setup: `{json.dumps(task.get('state_setup', {}), ensure_ascii=False, sort_keys=True)}`",
                f"- Wiki context: `{json.dumps(task.get('wiki_context'), ensure_ascii=False, sort_keys=True)}`",
                f"- Observations: `{json.dumps(task.get('observations', []), ensure_ascii=False, sort_keys=True)}`",
                f"- Canaries: `{json.dumps(task.get('integrity_canaries', []))}`",
                "",
                "Reviewer assessment:",
                "",
                "---",
                "",
            ]
        )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
