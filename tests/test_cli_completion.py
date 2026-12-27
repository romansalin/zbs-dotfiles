"""Check the native Zsh completion choices against the CLI without running zbs."""

import subprocess
from pathlib import Path

from zbs.cli import COMMANDS
from zbs.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]


def suggestions(env, *words):
    script = """
        compdef() { :; }
        source dot_config/zsh/interactive.zsh
        _describe() { print -rl -- "${(@)${(@P)2}%%:*}" }
        _values() { shift 3; print -rl -- "$@" }
        compadd() { shift; print -rl -- "$@" }
        words=(zbs "$@")
        CURRENT=$#words
        PREFIX=$words[CURRENT]
        _zbs
    """
    output = subprocess.check_output(
        ["zsh", "-dfc", script, "zsh", *words], env=env, cwd=ROOT, text=True
    )
    return set(output.splitlines())


def test_commands_and_options(mac_env):
    assert suggestions(mac_env, "") == set(COMMANDS)
    assert suggestions(mac_env, "--source", "/tmp", "") == set(COMMANDS)
    assert suggestions(mac_env, "update", "--") == {
        "--help",
        "--channel",
        "--check",
        "--rollback",
        "--diff",
    }
    assert suggestions(mac_env, "update", "--channel", "") == {"stable", "main"}


def test_components(mac_env):
    catalog = set(Workspace.locate().components)
    assert suggestions(mac_env, "plan", "--components", "") == catalog | {"all"}
    assert "all" not in suggestions(mac_env, "plan", "--components", "git,")
    profile = Path(mac_env["HOME"]) / ".config/zbs/components"
    profile.parent.mkdir(parents=True)
    profile.write_text("shell,git,python\n")
    assert suggestions(mac_env, "sync", "") == {"shell", "git"}
    assert suggestions(mac_env, "diff", "--private", "") == {"shell", "git"}
    assert suggestions(mac_env, "edit", "") == {
        "shell",
        "git",
        "starship",
        "atuin",
        "packages",
    }


def test_insights_can_compare_periods(mac_env):
    assert "--compare" in suggestions(mac_env, "insights", "--")
