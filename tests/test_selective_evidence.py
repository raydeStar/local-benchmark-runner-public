from pathlib import Path

from benchrun.selective_evidence import (
    DISTRACTOR_SUITE,
    EXPLICIT_ROUTE_SUITE,
    IMPLICIT_SUITE,
    NO_SEARCH_SUITE,
    SOURCE_FIXTURES,
    UNKNOWN_SUITE,
    build_eval_config,
    build_selection_manifest,
    load_source_cases,
)


def test_selection_manifest_is_answer_blind_and_stable_shape(tmp_path: Path) -> None:
    product_repo = _fake_product_repo(tmp_path)
    cases = load_source_cases(product_repo)
    manifest = build_selection_manifest(cases)

    assert manifest["item_count"] == 8
    assert manifest["contains_expected_answers"] is False
    assert len(manifest["fingerprint_sha256"]) == 64
    for item in manifest["items"]:
        assert set(item) == {
            "source_path",
            "source_id",
            "implicit_prompt_sha256",
            "explicit_prompt_sha256",
            "expected_keywords_sha256",
        }
        assert "expected_keywords" not in item


def test_generated_suites_keep_answers_out_of_prompts_and_apply_tool_contracts(tmp_path: Path) -> None:
    product_repo = _fake_product_repo(tmp_path)
    cases = load_source_cases(product_repo)
    config = build_eval_config(
        cases,
        repo_path=product_repo,
        base_url="http://127.0.0.1:1234/v1",
        model="test-model",
        quantization="Q4",
        max_tokens=256,
        context_tokens=4096,
    )

    implicit = config["suites"][IMPLICIT_SUITE]["items"]
    explicit = config["suites"][EXPLICIT_ROUTE_SUITE]["items"]
    assert len(implicit) == len(explicit) == 8
    assert all(item["required_tools"] == [] for item in implicit)
    assert all(item["required_tools"] == ["web_search"] for item in explicit)
    assert all("Use the web_search" not in item["prompt"] for item in implicit)
    assert len(config["suites"][DISTRACTOR_SUITE]["items"]) == 2

    no_search = config["suites"][NO_SEARCH_SUITE]["items"]
    assert len(no_search) == 6
    assert all("web_search" in item["forbidden_tools"] for item in no_search)

    unknown = config["suites"][UNKNOWN_SUITE]["items"]
    assert len(unknown) == 1
    assert unknown[0]["required_tools"] == ["web_search"]


def _fake_product_repo(root: Path) -> Path:
    suite_root = (
        root
        / "tools"
        / "SirThaddeus.Harness"
        / "Suites"
        / "knowledge-probe-open"
    )
    suite_root.mkdir(parents=True)
    for index, filename in enumerate(SOURCE_FIXTURES, 1):
        (suite_root / filename).write_text(
            "\n".join(
                [
                    f"id: source-{index:02d}",
                    f'user_message: "Use the web_search tool to find this. Which event won in 2025 case {index}?"',
                    "expectations:",
                    "  required_keywords:",
                    f'    - "answer-{index:02d}"',
                    "",
                ]
            ),
            encoding="utf-8",
        )
    return root
