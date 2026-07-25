from collections import Counter
import json
from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.representative_task_suite import FULL_TOOLS
from benchrun.representative_task_suite import SUITE_ID
from benchrun.representative_task_suite import build_representative_task_config


ROOT = Path(__file__).resolve().parents[1]


def test_representative_task_suite_is_balanced_and_executable(tmp_path: Path) -> None:
    config = EvalConfig.model_validate(
        build_representative_task_config(
            repo_path=tmp_path,
            base_url="http://127.0.0.1:1234/v1",
            model="liquid/lfm2.5-1.2b",
            quantization="Q4_K_M",
        )
    )
    suite = config.suites[SUITE_ID]
    families = Counter((item.bucket or "").split(":", 1)[0] for item in suite.items)

    assert len(suite.items) == 10
    assert set(families.values()) == {2}
    assert set(families) == {"oasst1", "dolly15k", "ifeval", "bfcl", "tau"}
    assert any(item.state_setup.files for item in suite.items)
    assert any(item.scorer.type == "state_json" for item in suite.items)
    assert any(item.required_tools for item in suite.items)
    assert any(set(item.forbidden_tools) == set(FULL_TOOLS) for item in suite.items)


def test_representative_selection_manifest_is_answer_blind() -> None:
    path = ROOT / "experiments" / "suites" / f"{SUITE_ID}.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    serialized = json.dumps(payload, sort_keys=True).casefold()

    assert payload["contains_expected_answers"] is False
    assert payload["contains_public_dataset_content"] is False
    assert "scorer" not in serialized
    assert "state_setup" not in serialized
    assert len(payload["items"]) == 10


def test_representative_prompts_do_not_contain_source_or_suite_ids(tmp_path: Path) -> None:
    config = EvalConfig.model_validate(
        build_representative_task_config(
            repo_path=tmp_path,
            base_url="http://127.0.0.1:1234/v1",
            model="model",
            quantization="quant",
        )
    )
    for item in config.suites[SUITE_ID].items:
        prompt = item.prompt.casefold()
        assert "oasst" not in prompt
        assert "dolly" not in prompt
        assert "ifeval" not in prompt
        assert "bfcl" not in prompt
        assert "tau" not in prompt
        assert SUITE_ID not in prompt
