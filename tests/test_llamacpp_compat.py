from __future__ import annotations

from benchrun.llamacpp_compat import convert_llamacpp_completion_logprobs


def test_convert_llamacpp_generated_logprobs_to_legacy_openai_shape():
    payload = {
        "choices": [
            {
                "text": " Paris",
                "index": 0,
                "logprobs": {
                    "content": [
                        {
                            "token": " Paris",
                            "logprob": -0.25,
                            "top_logprobs": [
                                {"token": " Paris", "logprob": -0.25},
                                {"token": " Lyon", "logprob": -3.0},
                            ],
                        },
                        {
                            "token": ".",
                            "logprob": -0.5,
                            "top_logprobs": [{"token": ".", "logprob": -0.5}],
                        },
                    ]
                },
            }
        ]
    }

    converted = convert_llamacpp_completion_logprobs(payload)

    logprobs = converted["choices"][0]["logprobs"]
    assert logprobs["tokens"] == [" Paris", "."]
    assert logprobs["token_logprobs"] == [-0.25, -0.5]
    assert logprobs["top_logprobs"] == [{" Paris": -0.25, " Lyon": -3.0}, {".": -0.5}]
    assert logprobs["text_offset"] == [0, 6]


def test_convert_leaves_existing_legacy_logprobs_alone():
    payload = {"choices": [{"logprobs": {"token_logprobs": [-1.0]}}]}

    assert convert_llamacpp_completion_logprobs(payload) == payload
