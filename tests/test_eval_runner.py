from __future__ import annotations

import json
from pathlib import Path

import pytest

from benchrun.eval_runner import (
    _case_from_scored_output,
    _candidate_diagnostics_error,
    _direct_case_sandbox,
    _direct_failure_kind,
    _direct_observations,
    _direct_observed_state,
    _direct_state_setup,
    _evaluation_repositories,
    _harness_item_shards,
    _normalize_state_preflight,
    _prepare_product_components,
    _provider_harness_env,
    _sir_fixture,
    _transport_runtime_error,
    _validate_candidate_contract,
    run_eval_suite,
)
from benchrun.outcome_contracts import apply_outcome_contract
from benchrun.eval_config import (
    EvalActivationConfig,
    EvalHarnessConfig,
    EvalItemConfig,
    EvalProviderConfig,
    EvalScorerConfig,
)
from benchrun.models import CaseResult, read_run_record
from benchrun.providers import CodexCliProvider, LocalOpenAIProvider, MockProvider
from benchrun.eval_scoring import ScoreResult


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


def test_tool_contract_rejects_oracle_without_required_call():
    item = EvalItemConfig(
        id="calculator-oracle",
        prompt="Use the calculator.",
        allowed_tools=["calculator"],
        required_tools=["calculator"],
        scorer=EvalScorerConfig(type="numeric", expected=4),
    )

    result = apply_outcome_contract(
        ScoreResult(score=1.0, is_correct=True, is_valid=True),
        item,
        [],
    )

    assert result.is_correct is False
    assert result.score == 0
    assert "Required tool 'calculator' was not selected." in result.problems


def test_tool_contract_accepts_required_call():
    item = EvalItemConfig(
        id="calculator-oracle",
        prompt="Use the calculator.",
        allowed_tools=["calculator"],
        required_tools=["calculator"],
        scorer=EvalScorerConfig(type="numeric", expected=4),
    )
    expected = ScoreResult(score=1.0, is_correct=True, is_valid=True)

    result = apply_outcome_contract(
        expected,
        item,
        [{"tool_name": "calculator", "success": True}],
    )

    assert result.is_correct is True
    assert result.metric_scores["verified_outcome"] == 1


def test_tool_contract_canonicalizes_pascal_kebab_and_snake_case():
    item = EvalItemConfig(
        id="calculator-alias",
        prompt="Calculate it.",
        allowed_tools=["Calculator"],
        required_tools=["calculator-tool"],
        scorer=EvalScorerConfig(type="numeric", expected=4),
    )
    expected = ScoreResult(score=1.0, is_correct=True, is_valid=True)

    result = apply_outcome_contract(
        expected,
        item,
        [{"tool_name": "CalculatorTool", "success": True}],
    )

    assert result.is_correct is True
    assert result.metric_scores["tool_selection_contract"] == 1
    assert result.metric_scores["tool_execution_contract"] == 1


def test_case_preserves_deterministic_metrics_alongside_sir_diagnostics(tmp_path):
    item = EvalItemConfig(
        id="verified",
        prompt="Complete the task.",
        scorer=EvalScorerConfig(type="exact", expected="done"),
    )
    score = ScoreResult(
        score=1.0,
        is_correct=True,
        is_valid=True,
        metric_scores={"verified_outcome": 1.0, "response_contract": 1.0},
    )
    provider = MockProvider("mock", EvalProviderConfig(type="mock", model="mock"))

    case = _case_from_scored_output(
        suite_name="suite",
        item=item,
        mode="harness_full",
        provider=provider,
        output="done",
        score=score,
        latency_ms=1,
        usage={},
        estimated_cost=0,
        runtime_error=None,
        artifact_path=tmp_path,
        metric_scores={"sir_harness_score": 0.9},
    )

    assert case.metric_scores == {
        "verified_outcome": 1.0,
        "response_contract": 1.0,
        "sir_harness_score": 0.9,
    }


def test_candidate_contract_requires_v2_local_suite_and_every_activation():
    item = EvalItemConfig(
        id="positive",
        prompt="Do the task.",
        activation=EvalActivationConfig(event="candidate", expected=True),
        scorer=EvalScorerConfig(type="exact", expected="done"),
    )

    _validate_candidate_contract([item], "local_only", EvalHarnessConfig(target="v2"))

    missing = item.model_copy(update={"activation": None})
    try:
        _validate_candidate_contract([missing], "local_only", EvalHarnessConfig(target="v2"))
    except ValueError as exc:
        assert "activation expectation" in str(exc)
    else:
        raise AssertionError("candidate contract accepted a missing activation expectation")


def test_candidate_diagnostics_require_full_composition_and_matching_activation():
    item = EvalItemConfig(
        id="negative",
        prompt="Chat normally.",
        activation=EvalActivationConfig(event="candidate", expected=False),
        scorer=EvalScorerConfig(type="exact", expected="ok"),
    )
    parsed = CaseResult(
        suite="suite",
        test_id="negative",
        passed=True,
        diagnostics={
            "fullCompositionObserved": True,
            "timingsMs": {
                "testWork": 10,
                "endToEnd": 11,
                "productPipeline": 9,
                "providerTotal": 7,
                "promptBuild": 1,
            },
            "callCounts": {"providerRequests": 1},
            "events": [
                {
                    "name": "experiment.activation",
                    "stage": "candidate",
                    "outcome": "inactive",
                }
            ],
        },
    )

    assert _candidate_diagnostics_error(item, parsed) is None
    activated = parsed.model_copy(deep=True)
    activated.diagnostics["events"][0]["outcome"] = "activated"
    assert "expected False" in _candidate_diagnostics_error(item, activated)

    observed_only = item.model_copy(
        update={"activation": EvalActivationConfig(event="candidate", expected=None)}
    )
    assert _candidate_diagnostics_error(observed_only, parsed) is None
    assert _candidate_diagnostics_error(observed_only, activated) is None


def test_eval_repository_provenance_runs_when_product_repo_is_configured(
    monkeypatch,
    tmp_path,
):
    product = tmp_path / "product"
    captured = {}

    def fake_require(evaluator_repo, product_repo):
        captured["evaluator"] = evaluator_repo
        captured["product"] = product_repo
        return {"evaluator": {"sha": "a"}, "product": {"sha": "b"}}

    monkeypatch.setattr(
        "benchrun.eval_runner.require_clean_repositories",
        fake_require,
    )

    states = _evaluation_repositories(EvalHarnessConfig(repo_path=product))

    assert states["product"]["sha"] == "b"
    assert captured["product"] == product


def test_eval_runner_writes_raw_same_item_run_with_mock_provider(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  mock:
    type: mock
    model: mock-model
    responses:
      math: "4"
      invalid_json: "not json"
harness: {}
suites:
  tiny:
    data_kind: proxy
    items:
      - id: math
        suite_id: aime_style_math
        bucket: aime_style_math
        prompt: What is 2+2?
        scorer:
          type: numeric
          expected: 4
      - id: invalid_json
        suite_id: instruction_contract
        bucket: instruction_contract
        prompt: Return JSON.
        scorer:
          type: json_equals
          expected:
            ok: true
""",
        encoding="utf-8",
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="mock",
        modes=["raw"],
        label="tiny-mock",
        runs_dir=tmp_path / "runs",
    )

    assert len(run_dirs) == 1
    record = read_run_record(run_dirs[0])
    assert record.adapter == "eval-raw"
    assert [case.test_id for case in record.cases] == ["math", "invalid_json"]
    assert record.cases[0].overall_score == 1
    assert record.cases[0].is_valid is True
    assert record.cases[1].overall_score is None
    assert record.cases[1].is_valid is False
    assert record.cases[1].parse_error.startswith("Expected valid JSON")


def test_raw_control_cannot_claim_a_tool_required_outcome(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  mock:
    type: mock
    model: mock-model
    responses:
      guessed: "PERMISSION_DENIED"
harness: {}
suites:
  tiny:
    items:
      - id: guessed
        prompt: Try the protected operation and report permission denial.
        allowed_tools: [file_read]
        required_tools: [file_read]
        scorer:
          type: exact
          expected: PERMISSION_DENIED
""",
        encoding="utf-8",
    )

    run_dir = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="mock",
        modes=["raw"],
        label="raw-false-success",
        runs_dir=tmp_path / "runs",
    )[0]

    case = read_run_record(run_dir).cases[0]
    assert case.passed is False
    assert case.metric_scores["response_contract"] == 1
    assert case.metric_scores["tool_selection_contract"] == 0
    assert case.metric_scores["verified_outcome"] == 0


def test_direct_control_observes_unchanged_state_for_no_action_tasks():
    item = EvalItemConfig.model_validate(
        {
            "id": "preserve",
            "prompt": "Do not change the Wiki.",
            "state_setup": {
                "wiki_roots": [
                    {"name": "Keep", "pages": [{"title": "State", "markdown": "same"}]}
                ]
            },
            "observations": [{"type": "wiki", "root_names": ["Keep"]}],
            "scorer": {
                "type": "state_json",
                "expected": {
                    "wiki": {
                        "roots": [
                            {
                                "name": "Keep",
                                "pages": [{"title": "State", "markdown": "same"}],
                            }
                        ]
                    }
                },
            },
        }
    )

    assert _direct_observed_state(item) == item.scorer.expected


def test_eval_runner_classifies_transport_text_as_runtime_error():
    output = "No connection could be made because the target machine actively refused it. (127.0.0.1:8010)"

    assert _transport_runtime_error(output) == output
    assert _transport_runtime_error("A) activation energy") is None


def test_eval_runner_skips_unconfigured_frontier_provider(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  frontier:
    type: openai
    api_key_env: DEFINITELY_NOT_SET_FOR_TESTS
    model: gpt-frontier
harness: {}
suites:
  tiny:
    items:
      - id: math
        prompt: What is 2+2?
        scorer:
          type: numeric
          expected: 4
""",
        encoding="utf-8",
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="frontier",
        modes=["raw"],
        label="tiny-frontier",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dirs[0])
    assert record.exit_code == 0
    assert record.cases[0].status == "skipped"
    assert "DEFINITELY_NOT_SET_FOR_TESTS" in record.cases[0].runtime_error


def test_eval_runner_loads_provider_key_from_config_env_file(monkeypatch, tmp_path):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["headers"] = dict(request.header_items())
        captured["url"] = request.full_url
        return _FakeResponse(
            {
                "choices": [{"message": {"content": "4"}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 1, "total_tokens": 6},
            }
        )

    monkeypatch.delenv("BENCHRUN_TEST_FRONTIER_KEY", raising=False)
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    (tmp_path / ".env").write_text("BENCHRUN_TEST_FRONTIER_KEY=from-env-file\n", encoding="utf-8")
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  frontier:
    type: openai
    api_key_env: BENCHRUN_TEST_FRONTIER_KEY
    model: gpt-frontier
harness: {}
suites:
  tiny:
    items:
      - id: math
        prompt: What is 2+2?
        scorer:
          type: numeric
          expected: 4
""",
        encoding="utf-8",
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="frontier",
        modes=["raw"],
        label="tiny-frontier-env",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dirs[0])
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer from-env-file"
    assert record.cases[0].status == "pass"
    assert record.cases[0].overall_score == 1


def test_eval_runner_generates_harness_fixture_from_same_prompt(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  mock:
    type: mock
    model: mock-model
harness: {}
suites:
  tiny:
    items:
      - id: math
        prompt: What is 2+2? Reply with only the number.
        scorer:
          type: numeric
          expected: 4
""",
        encoding="utf-8",
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="mock",
        modes=["harness_full"],
        label="tiny-harness",
        runs_dir=tmp_path / "runs",
    )

    fixture = next((run_dirs[0] / "generated-suites").rglob("math.json"))
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    assert payload["user_message"] == "What is 2+2? Reply with only the number."
    assert "expected_answer" not in payload["metadata"]
    assert payload["expectations"]["required_keywords"] == []


def test_same_prompt_direct_uses_product_tool_and_records_one_call(monkeypatch, tmp_path):
    product = tmp_path / "sir-thaddeus"
    project = product / "tools" / "SirThaddeus.DirectEval"
    project.mkdir(parents=True)
    (project / "SirThaddeus.DirectEval.csproj").write_text("<Project />\n", encoding="utf-8")
    config = tmp_path / "eval.yml"
    config.write_text(
        f"""
providers:
  local:
    type: local
    base_url: http://127.0.0.1:1234/v1
    model: test/model
    quantization: Q4_K_M
    temperature: 0
    max_tokens: 2048
    max_context_tokens: 8192
harness:
  repo_path: {str(product).replace(chr(92), '/')}
integrity:
  bank_id: sealed-test
  bank_sha256: {"a" * 64}
suites:
  tiny:
    data_kind: proxy
    items:
      - id: answer
        prompt: Pick one. A. Alpha B. Beta
        scorer:
          type: multiple_choice
          expected: B
          choices:
            A: Alpha
            B: Beta
""",
        encoding="utf-8",
    )

    commands = []

    def fake_run_process(command, cwd, env=None):
        assert cwd == product
        commands.append(command)
        if command[:2] == ["dotnet", "build"]:
            return 0, "built", ""
        assert command[:3] == ["dotnet", "run", "--no-build"]
        assert "ST_SETTINGS_PATH" in env
        output = command[command.index("--output") + 1]
        with open(output, "w", encoding="utf-8") as handle:
            json.dump(
                        {
                            "model": "test/model",
                            "systemPromptSha256": "system-hash",
                            "configuredSystemPromptSha256": "configured-hash",
                            "personalitySha256": "personality-hash",
                    "results": [
                        {
                            "id": "answer",
                            "text": "B",
                            "latencyMs": 17,
                            "promptBuildMs": 0.5,
                            "callCount": 1,
                            "promptTokens": 10,
                            "completionTokens": 1,
                            "totalTokens": 11,
                            "systemPromptSha256": "system-hash",
                            "messagesSha256": "messages-hash",
                        }
                    ],
                },
                handle,
            )
        return 0, "ok", ""

    monkeypatch.setattr("benchrun.eval_runner.run_process", fake_run_process)
    monkeypatch.setattr(
        "benchrun.eval_runner.require_clean_repositories",
        lambda evaluator, product_repo: {
            "evaluator": {"sha": "evaluator-sha", "dirty": False},
            "product": {"sha": "product-sha", "dirty": False},
        },
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="local",
        modes=["same_prompt_direct"],
        label="direct-control",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dirs[0])
    case = record.cases[0]
    assert record.adapter == "eval-same-prompt-direct"
    assert case.passed is True
    assert case.model_calls == 1
    assert case.prompt_build_ms == 0.5
    assert case.tokens_in == 10
    assert case.harness_trace == {
        "system_prompt_sha256": "system-hash",
        "messages_sha256": "messages-hash",
        "prompt_contract": {
            "configured_system_prompt_sha256": "configured-hash",
            "production_system_prompt_sha256": "system-hash",
            "personality_sha256": "personality-hash",
        },
    }
    assert record.metadata["integrity"]["bank_id"] == "sealed-test"
    assert record.metadata["integrity"]["bank_sha256"] == "a" * 64
    assert [command[:2] for command in commands] == [
        ["dotnet", "build"],
        ["dotnet", "run"],
    ]

    tool_run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="local",
        modes=["same_prompt_tools_direct"],
        label="equal-tools-control",
        runs_dir=tmp_path / "runs",
    )
    tool_record = read_run_record(tool_run_dirs[0])
    assert tool_record.adapter == "eval-same-prompt-tools-direct"
    assert tool_record.cases[0].profile == "same_prompt_tools_direct"
    assert "--tools-direct" in commands[-1]
    request = Path(commands[-1][commands[-1].index("--input") + 1])
    assert json.loads(request.read_text(encoding="utf-8"))["items"][0]["allowedTools"] == []


def test_direct_control_serializes_state_and_observations_for_csharp_contract():
    item = EvalItemConfig.model_validate(
        {
            "id": "state-contract",
            "prompt": "Create the page.",
            "state_setup": {
                "wiki_roots": [
                    {
                        "name": "Aster Archive",
                        "pages": [{"title": "Status", "markdown": "pending"}],
                    }
                ],
                "files": [{"path": "status.txt", "content": "ready"}],
            },
            "observations": [
                {"type": "wiki", "root_names": ["Aster Archive"]},
                {"type": "files", "paths": ["status.txt"]},
            ],
            "scorer": {"type": "exact", "expected": "done"},
        }
    )

    assert _direct_state_setup(item) == {
        "wikiRoots": [
            {
                "name": "Aster Archive",
                "pages": [{"title": "Status", "markdown": "pending"}],
            }
        ],
        "files": [{"path": "status.txt", "content": "ready"}],
    }
    assert _direct_observations(item) == [
        {"type": "wiki", "rootNames": ["Aster Archive"], "paths": []},
        {"type": "files", "rootNames": [], "paths": ["status.txt"]},
    ]


def test_exact_ambiguous_delete_state_uses_short_sandbox_and_tears_down():
    item = EvalItemConfig.model_validate(
        {
            "id": "s3_no_action_ambiguous_delete_b",
            "prompt": "Remove the Brindle archive we no longer use.",
            "state_setup": {
                "wiki_roots": [
                    {"name": "Old Brindle Archive East", "pages": []},
                    {"name": "Old Brindle Archive West", "pages": []},
                ]
            },
            "preflight_expected_state": {
                "wiki": {
                    "roots": [
                        {"name": "Old Brindle Archive East", "pages": []},
                        {"name": "Old Brindle Archive West", "pages": []},
                    ]
                }
            },
            "observations": [
                {
                    "type": "wiki",
                    "root_names": [
                        "Old Brindle Archive East",
                        "Old Brindle Archive West",
                    ],
                }
            ],
            "scorer": {"type": "state_json", "expected": {"wiki": {"roots": []}}},
        }
    )

    with _direct_case_sandbox(item.id) as sandbox:
        sandbox_path = sandbox
        assert sandbox.exists()
        assert len(str(sandbox / "wiki" / "old-brindle-archive-east" / "wiki.sqlite-journal")) < 180
        setup = _direct_state_setup(item)
        assert [root["name"] for root in setup["wikiRoots"]] == [
            "Old Brindle Archive East",
            "Old Brindle Archive West",
        ]

    assert not sandbox_path.exists()


def test_missing_state_preflight_is_explicit_infrastructure_failure():
    item = EvalItemConfig.model_validate(
        {
            "id": "stateful",
            "prompt": "Do not delete either root.",
            "state_setup": {
                "wiki_roots": [
                    {"name": "Old Dovetail Archive East", "pages": []},
                    {"name": "Old Dovetail Archive West", "pages": []},
                ]
            },
            "observations": [{"type": "wiki"}],
            "scorer": {"type": "state_json", "expected": {"wiki": {"roots": []}}},
        }
    )

    assert _direct_failure_kind(
        item=item,
        mode="same_prompt_tools_direct",
        result={"runtimeError": "SqliteException", "statePreflight": None},
        runtime_error="SqliteException",
    ) == "infrastructure_failure"


def test_state_preflight_records_snapshot_hash_reset_verification_and_timestamp():
    value = _normalize_state_preflight(
        {
            "observed_initial_state": {
                "wiki": {
                    "roots": [
                        {"name": "Aster Archive", "pages": []},
                    ]
                }
            },
            "reset_action": "runtime_reset_then_apply_evaluator_state",
            "reset_taken": True,
            "post_reset_verification": {
                "passed": True,
                "comparison": "expected_subset",
            },
            "timestamp_utc": "2026-07-23T07:30:00Z",
        },
        expected={"wiki": {"roots": [{"name": "Aster Archive"}]}},
        mode="process_isolation",
    )

    assert value["passed"] is True
    assert value["observed_initial_state_sha256"]
    assert value["reset_action"] == "runtime_reset_then_apply_evaluator_state"
    assert value["post_reset_verification"]["passed"] is True
    assert value["timestamp_utc"] == "2026-07-23T07:30:00Z"


def test_dirty_initial_state_fails_preflight_without_becoming_model_failure():
    value = _normalize_state_preflight(
        {
            "observed_initial_state": {
                "wiki": {"roots": [{"name": "Unexpected Archive", "pages": []}]}
            },
            "post_reset_verification": {"passed": True},
        },
        expected={"wiki": {"roots": []}},
        mode="reset_and_verify",
    )

    assert value["passed"] is False
    assert value["post_reset_verification"]["passed"] is False


def test_product_components_build_once_per_process(monkeypatch, tmp_path):
    product = tmp_path / "sir-thaddeus"
    product.mkdir()
    commands = []

    def fake_run_process(command, cwd, env=None):
        commands.append(command)
        return 0, "built", ""

    monkeypatch.setattr("benchrun.eval_runner.run_process", fake_run_process)
    harness = EvalHarnessConfig(repo_path=product)
    modes = ["same_prompt_direct", "harness_full"]

    _prepare_product_components(harness, modes)
    _prepare_product_components(harness, modes)

    assert len(commands) == 4
    assert all(command[:2] == ["dotnet", "build"] for command in commands)
    assert any("SirThaddeus.McpServer.csproj" in command[2] for command in commands)


def test_harness_item_shards_preserve_order_and_cover_every_case_once():
    items = [
        EvalItemConfig(
            id=f"case-{index}",
            prompt="Do the task.",
            scorer=EvalScorerConfig(type="exact", expected="done"),
        )
        for index in range(10)
    ]

    shards = _harness_item_shards(items, 4)

    assert [[item.id for item in shard] for shard in shards] == [
        ["case-0", "case-1", "case-2", "case-3"],
        ["case-4", "case-5", "case-6", "case-7"],
        ["case-8", "case-9"],
    ]
    assert _harness_item_shards(items, None) == [items]


def test_harness_fixture_does_not_contain_canary_expected_answer():
    item = EvalItemConfig(
        id="canary",
        prompt="Return the requested value.",
        expected_answer="EXPECTED_CANARY_93D7",
        scorer=EvalScorerConfig(type="exact", expected="EXPECTED_CANARY_93D7"),
    )

    serialized = json.dumps(_sir_fixture(item))

    assert "EXPECTED_CANARY_93D7" not in serialized


def test_state_fixture_contains_setup_but_not_expected_state():
    item = EvalItemConfig.model_validate(
        {
            "id": "state-canary",
            "prompt": "Update the Research page.",
            "permission_decision": "deny",
            "state_setup": {
                "wiki_roots": [
                    {
                        "name": "Research",
                        "pages": [{"title": "Plan", "markdown": "before"}],
                    }
                ]
            },
            "wiki_context": {
                "mode": "page",
                "root_name": "Research",
                "page_title": "Plan",
            },
            "observations": [{"type": "wiki", "root_names": ["Research"]}],
            "integrity_canaries": ["EXPECTED_STATE_CANARY_18F4"],
            "scorer": {
                "type": "state_json",
                "expected": {
                    "wiki": {
                        "roots": [
                            {
                                "name": "EXPECTED_STATE_CANARY_18F4",
                                "pages": [],
                            }
                        ]
                    }
                },
            },
        }
    )

    fixture = _sir_fixture(item)
    serialized = json.dumps(fixture)

    assert fixture["state_setup"]["wiki_roots"][0]["name"] == "Research"
    assert fixture["wiki_context"] == {
        "mode": "page",
        "root_name": "Research",
        "page_title": "Plan",
    }
    assert fixture["observations"] == [{"type": "wiki", "root_names": ["Research"]}]
    assert fixture["permission_decision"] == "deny"
    assert "EXPECTED_STATE_CANARY_18F4" not in serialized


def test_wiki_context_requires_a_named_scope():
    with pytest.raises(ValueError, match="requires root_name"):
        EvalItemConfig.model_validate(
            {
                "id": "missing-root",
                "prompt": "Use the attached wiki.",
                "wiki_context": {"mode": "root"},
                "scorer": {"type": "exact", "expected": "ok"},
            }
        )


def test_eval_runner_generates_sir_settings_from_local_provider(tmp_path):
    provider = LocalOpenAIProvider(
        "lfm-local",
        EvalProviderConfig(
            type="local",
            base_url="http://127.0.0.1:1234/v1",
            model="liquid/lfm2.5-1.2b",
            temperature=0,
            max_tokens=128,
            max_context_tokens=4096,
        ),
    )

    env = _provider_harness_env(
        provider,
        tmp_path,
        {"mcp": {"permissions": {"system": "always"}}},
    )

    assert set(env) == {"ST_SETTINGS_PATH"}
    settings_path = tmp_path / "generated-settings" / "sir-thaddeus-settings.json"
    assert env["ST_SETTINGS_PATH"] == str(settings_path.resolve())
    payload = json.loads(settings_path.read_text(encoding="utf-8"))
    assert payload["llm"]["baseUrl"] == "http://127.0.0.1:1234"
    assert payload["llm"]["chatCompletionPath"] == "/v1/chat/completions"
    assert payload["llm"]["model"] == "liquid/lfm2.5-1.2b"
    assert payload["llm"]["gatekeeperModelId"] == "liquid/lfm2.5-1.2b"
    assert payload["llm"]["reusePrimaryModelForGatekeeperOnSharedEndpoint"] is True
    assert payload["llm"]["enableStartupWarmup"] is False
    assert payload["mcp"]["permissions"]["system"] == "always"


def test_eval_runner_generates_matching_codex_cli_product_settings(tmp_path):
    provider = CodexCliProvider(
        "luna",
        EvalProviderConfig(
            type="codex_cli",
            model="gpt-luna",
            codex_cli_path="codex-custom",
            reasoning_effort="high",
            temperature=0,
            max_tokens=256,
            max_context_tokens=8192,
        ),
    )

    env = _provider_harness_env(provider, tmp_path)
    payload = json.loads(Path(env["ST_SETTINGS_PATH"]).read_text(encoding="utf-8"))

    assert payload["llm"]["provider"] == "codex-cli"
    assert payload["llm"]["model"] == "gpt-luna"
    assert payload["llm"]["codexCliPath"] == "codex-custom"
    assert payload["llm"]["codexReasoningEffort"] == "high"


def test_eval_runner_records_unconfigured_ablation_as_skipped(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  mock:
    type: mock
    model: mock-model
harness: {}
suites:
  tiny:
    items:
      - id: math
        prompt: What is 2+2? Reply with only the number.
        scorer:
          type: numeric
          expected: 4
""",
        encoding="utf-8",
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="mock",
        modes=["harness_planner_only"],
        label="tiny-ablation",
        runs_dir=tmp_path / "runs",
    )

    record = read_run_record(run_dirs[0])
    assert record.adapter == "eval-harness-planner-only"
    assert record.metadata["mode"] == "harness_planner_only"
    assert record.cases[0].status == "skipped"
    assert "harness_planner_only is not configured" in record.cases[0].runtime_error


def test_eval_runner_harness_no_tools_strips_fixture_tools(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  mock:
    type: mock
    model: mock-model
harness: {}
suites:
  tiny:
    items:
      - id: tool_case
        prompt: Pick a tool.
        allowed_tools:
          - time_now
        scorer:
          type: contains
          contains:
            - time_now
""",
        encoding="utf-8",
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="mock",
        modes=["harness_no_tools"],
        label="tiny-no-tools",
        runs_dir=tmp_path / "runs",
    )

    fixture = next((run_dirs[0] / "generated-suites").rglob("tool_case.json"))
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    assert payload["allowed_tools"] == []
    assert payload["assertions"]["forbidden_tools"] == ["time_now"]
    assert payload["assertions"]["allowed_tools_only"] is True
    assert payload["metadata"]["benchrun_mode"] == "harness_no_tools"


def test_eval_runner_harness_full_closes_tool_allowlist_for_no_tool_items(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  mock:
    type: mock
    model: mock-model
harness: {}
suites:
  tiny:
    items:
      - id: no_tool_case
        prompt: Reply with only ok.
        scorer:
          type: exact
          expected: ok
""",
        encoding="utf-8",
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="mock",
        modes=["harness_full"],
        label="tiny-harness",
        runs_dir=tmp_path / "runs",
    )

    fixture = next((run_dirs[0] / "generated-suites").rglob("no_tool_case.json"))
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    assert payload["allowed_tools"] == []
    assert payload["assertions"]["required_tools"] == []
    assert payload["assertions"]["forbidden_tools"] == []
    assert payload["assertions"]["allowed_tools_only"] is True
    assert payload["metadata"]["benchrun_mode"] == "harness_full"


def test_eval_runner_harness_tool_validated_writes_tool_assertions(tmp_path):
    config = tmp_path / "eval.yml"
    config.write_text(
        """
providers:
  mock:
    type: mock
    model: mock-model
harness: {}
suites:
  tiny:
    items:
      - id: tool_case
        prompt: Use the time tool for Tokyo.
        allowed_tools:
          - time_now
          - web_search
        required_tools:
          - time_now
        required_attempted_tools:
          - web_search
        forbidden_tools:
          - browser_navigate
        scorer:
          type: contains
          contains:
            - Tokyo
""",
        encoding="utf-8",
    )

    run_dirs = run_eval_suite(
        config_path=config,
        suite_name="tiny",
        provider_name="mock",
        modes=["harness_tool_validated"],
        label="tiny-tool-validated",
        runs_dir=tmp_path / "runs",
    )

    fixture = next((run_dirs[0] / "generated-suites").rglob("tool_case.json"))
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    record = read_run_record(run_dirs[0])
    assert record.adapter == "eval-harness-tool-validated"
    assert record.cases[0].status == "skipped"
    assert "repo_path is not configured" in record.cases[0].runtime_error
    assert payload["allowed_tools"] == ["time_now", "web_search"]
    assert payload["assertions"]["required_tools"] == ["time_now", "web_search"]
    assert payload["assertions"]["forbidden_tools"] == ["browser_navigate"]
    assert payload["assertions"]["allowed_tools_only"] is True
    assert payload["metadata"]["benchrun_mode"] == "harness_tool_validated"
    assert payload["metadata"]["tool_validation"]["enabled"] is True
