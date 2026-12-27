"""Keep the checkout checks isolated from the caller's environment."""

import os
from unittest.mock import Mock

import pytest

from zbs import check, cli, software
from zbs.workspace import Workspace


def test_check_environment_is_private(tmp_path, monkeypatch):
    inherited = {
        "GIT_DIR": "external",
        "GIT_INDEX_FILE": "index",
        "GIT_CONFIG_GLOBAL": "config",
        "XDG_CONFIG_HOME": "xdg",
        "CHEZMOI_SOURCE_DIR": "source",
        "ZDOTDIR": "startup",
        "LC_TERMINAL": "iTerm2",
        "EDITOR": "vi",
        "VISUAL": "nvim",
        "HISTFILE": "external",
        "ATUIN_HOME": "private",
        "ZBS_ATUIN_DB": "external",
        "STARSHIP_CONFIG": "external",
        "FZF_DEFAULT_OPTS_FILE": "external",
    }
    for name, value in inherited.items():
        monkeypatch.setenv(name, value)
    before = dict(os.environ)

    env = check.check_environment(tmp_path)

    assert not inherited.keys() & env.keys()
    assert env["HOME"] == str(tmp_path)
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert dict(os.environ) == before


def test_failed_render_cleans_up(tmp_path, monkeypatch):
    ws = Workspace(Workspace.locate().root, tmp_path)
    render = Mock(side_effect=ValueError("Invalid render"))
    monkeypatch.setattr(check, "check_render", render)

    with pytest.raises(ValueError, match="Invalid render"):
        check.check(ws, cli.COMMANDS)

    scratch, env = render.call_args.args
    assert scratch.home != ws.home
    assert env["HOME"] == str(scratch.home)
    assert not scratch.home.parent.exists()
    assert not list(ws.home.iterdir())


@pytest.mark.parametrize("command", ["apply", "extensions"])
@pytest.mark.parametrize(
    "platform, message",
    [("linux", "macOS required"), ("darwin", "xcode-select --install")],
)
def test_install_requirements(command, platform, message, tmp_path, monkeypatch):
    ws = Workspace(Workspace.locate().root, tmp_path)
    args = cli.parser().parse_args([command, "--select"])
    probe = Mock(return_value=False)
    monkeypatch.setattr(software.sys, "platform", platform)
    monkeypatch.setattr(software, "command_line_tools_available", probe)

    with pytest.raises(ValueError, match=message):
        cli.dispatch(ws, args)

    assert probe.call_count == int(platform == "darwin")
    assert not list(tmp_path.iterdir())


def test_invalid_markdown_link(tmp_path):
    (tmp_path / "README.md").write_text("[Missing](docs/missing.md)")

    with pytest.raises(ValueError, match="Broken link") as error:
        check.check_docs(tmp_path, cli.COMMANDS)

    assert "docs/missing.md" in str(error.value)
