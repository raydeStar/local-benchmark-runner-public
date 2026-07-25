from __future__ import annotations

from benchrun.util import merged_environment, read_env_file


def test_read_env_file_parses_comments_quotes_and_bom(tmp_path):
    path = tmp_path / ".env"
    path.write_text(
        "\ufeff# local benchmark secrets\nHF_TOKEN='secret-value'\nEMPTY=\nMODEL=\"lfm\"\n",
        encoding="utf-8",
    )

    values = read_env_file(path)

    assert values == {
        "HF_TOKEN": "secret-value",
        "EMPTY": "",
        "MODEL": "lfm",
    }


def test_merged_environment_loads_repo_env_without_overriding_shell(monkeypatch, tmp_path):
    monkeypatch.setenv("HF_TOKEN", "from-shell")
    monkeypatch.delenv("BENCHRUN_ONLY", raising=False)
    (tmp_path / ".env").write_text("HF_TOKEN=from-file\nBENCHRUN_ONLY=yes\n", encoding="utf-8")

    env = merged_environment(tmp_path)

    assert env["HF_TOKEN"] == "from-shell"
    assert env["BENCHRUN_ONLY"] == "yes"


def test_merged_environment_allows_config_env_to_override_file(monkeypatch, tmp_path):
    monkeypatch.delenv("HF_TOKEN", raising=False)
    (tmp_path / ".env").write_text("HF_TOKEN=from-file\n", encoding="utf-8")

    env = merged_environment(tmp_path, {"HF_TOKEN": "from-config"})

    assert env["HF_TOKEN"] == "from-config"
