from pathlib import Path

from benchrun.eval_config import EvalConfig
from benchrun.wiki_action_headroom import (
    CANDIDATE_SUITE_ID,
    DEVELOPMENT_SUITE_ID,
    ORACLE_SUITE_ID,
    RENAME_TOOL,
    SOURCE_SUITE_IDS,
    build_wiki_rename_headroom_config,
)


def _source_config() -> EvalConfig:
    suites = {}
    for index, suite_id in enumerate(SOURCE_SUITE_IDS):
        count = 1 if index == 0 else 2
        items = []
        for item_index in range(count):
            name = f"Page {index}-{item_index}"
            items.append({
                "id": f"rename_{index}_{item_index}",
                "bucket": "rename-preserve",
                "prompt": f"Rename {name}.",
                "allowed_tools": ["wiki_roots_list", "wiki_page_read", RENAME_TOOL],
                "required_tools": ["wiki_roots_list", "wiki_page_read", RENAME_TOOL],
                "state_setup": {"wiki_roots": [{"name": "Research", "pages": [{"title": name}]}]},
                "observations": [{"type": "wiki", "root_names": ["Research"]}],
                "scorer": {
                    "type": "state_json",
                    "expected": {"wiki": {"roots": [{"name": "Research", "pages": []}]}},
                },
            })
        suites[suite_id] = {"network_policy": "local_only", "items": items}
    return EvalConfig.model_validate({"suites": suites})


def test_builds_consumed_development_and_named_tool_oracle_slices():
    config = EvalConfig.model_validate(build_wiki_rename_headroom_config(
        _source_config(),
        repo_path=Path("C:/product"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    ))

    development = config.suites[DEVELOPMENT_SUITE_ID].items
    oracle = config.suites[ORACLE_SUITE_ID].items
    candidate = config.suites[CANDIDATE_SUITE_ID].items
    assert len(development) == len(oracle) == len(candidate) == 7
    assert all(item.required_tools == [RENAME_TOOL] for item in development)
    assert all(RENAME_TOOL in item.allowed_tools for item in development)
    assert all(item.allowed_tools == [RENAME_TOOL] for item in oracle)
    assert all(item.required_tools == [RENAME_TOOL] for item in oracle)
    assert all(f"`{RENAME_TOOL}`" in item.prompt for item in oracle)
    assert all(item.activation is not None for item in candidate)
    assert all(item.activation.event == "wiki_page_rename_selection" for item in candidate)
    assert all(item.activation.expected is True for item in candidate)


def test_oracle_does_not_copy_expected_state_into_prompt():
    config = EvalConfig.model_validate(build_wiki_rename_headroom_config(
        _source_config(),
        repo_path=Path("C:/product"),
        base_url="http://127.0.0.1:1234/v1",
        model="liquid/lfm2.5-1.2b",
        quantization="Q4_K_M",
    ))

    for item in config.suites[ORACLE_SUITE_ID].items:
        assert "\"wiki\"" not in item.prompt
        assert item.activation is None
