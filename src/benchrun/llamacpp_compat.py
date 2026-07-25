from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class EchoLogprobProbe:
    available: bool
    reason: str
    generated_logprobs: int
    expected_minimum: int


def convert_llamacpp_completion_logprobs(payload: dict[str, Any]) -> dict[str, Any]:
    """Convert llama.cpp's generated-token logprobs into legacy OpenAI completions shape.

    lm-evaluation-harness's local-completions backend expects the older
    ``tokens``/``token_logprobs``/``top_logprobs`` fields. Recent llama.cpp
    exposes generated-token logprobs as ``content`` entries instead.
    """
    converted = _deepcopy_json(payload)
    for choice in converted.get("choices", []):
        logprobs = choice.get("logprobs")
        if not isinstance(logprobs, dict) or "content" not in logprobs:
            continue
        content = logprobs.get("content") or []
        if not isinstance(content, list):
            continue
        legacy_top_logprobs = []
        for item in content:
            top_items = item.get("top_logprobs") if isinstance(item, dict) else None
            if not isinstance(top_items, list):
                legacy_top_logprobs.append({})
                continue
            legacy_top_logprobs.append(
                {
                    str(top.get("token", "")): top.get("logprob")
                    for top in top_items
                    if isinstance(top, dict) and "logprob" in top
                }
            )
        logprobs["tokens"] = [str(item.get("token", "")) for item in content if isinstance(item, dict)]
        logprobs["token_logprobs"] = [
            item.get("logprob") for item in content if isinstance(item, dict)
        ]
        logprobs["top_logprobs"] = legacy_top_logprobs
        logprobs["text_offset"] = _text_offsets(logprobs["tokens"])
    return converted


def probe_echo_logprobs(
    *,
    completions_url: str,
    model: str,
    prompt: str = "The capital of France is Paris",
    expected_minimum: int = 4,
    timeout_seconds: float = 30.0,
) -> EchoLogprobProbe:
    request_payload = {
        "model": model,
        "prompt": prompt,
        "temperature": 0,
        "max_tokens": 1,
        "logprobs": 5,
        "echo": True,
    }
    try:
        response = _post_json(completions_url, request_payload, timeout_seconds)
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        return EchoLogprobProbe(
            available=False,
            reason=f"request failed: {exc}",
            generated_logprobs=0,
            expected_minimum=expected_minimum,
        )

    converted = convert_llamacpp_completion_logprobs(response)
    choices = converted.get("choices") or []
    if not choices:
        return EchoLogprobProbe(False, "response had no choices", 0, expected_minimum)
    token_logprobs = ((choices[0].get("logprobs") or {}).get("token_logprobs") or [])
    count = len(token_logprobs)
    if count < expected_minimum:
        return EchoLogprobProbe(
            available=False,
            reason=(
                "endpoint returned generated-token logprobs only; prompt echo logprobs "
                "are required for standard multiple-choice MMLU scoring"
            ),
            generated_logprobs=count,
            expected_minimum=expected_minimum,
        )
    return EchoLogprobProbe(True, "prompt echo logprobs available", count, expected_minimum)


def _post_json(url: str, payload: dict[str, Any], timeout_seconds: float) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    request = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(request, timeout=timeout_seconds) as response:
        return json.loads(response.read().decode("utf-8"))


def _text_offsets(tokens: list[str]) -> list[int]:
    offsets: list[int] = []
    cursor = 0
    for token in tokens:
        offsets.append(cursor)
        cursor += len(token)
    return offsets


def _deepcopy_json(payload: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(payload))
