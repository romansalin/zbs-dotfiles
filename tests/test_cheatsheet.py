"""Every public ZBS shortcut must have a copyable example in the cheatsheet."""

import subprocess
from pathlib import Path

import pytest

from zbs.cli import COMMANDS

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def rows():
    page = (ROOT / "docs/keys.html").read_text()
    entries = page.split("const entries = `", 1)[1].split("`;", 1)[0]
    lines = [line for line in entries.splitlines() if line and not line.startswith("#")]
    assert lines and all("|" in line for line in lines)
    assert all(part.strip() for line in lines for part in line.split("|"))
    return [line.split("|")[:-1] for line in lines]


@pytest.fixture
def examples(rows):
    return [key for row in rows for key in row]


def test_git_status_aliases_share_one_row(rows):
    aliases = {"gs", "git st", "git s"}

    matches = [row for row in rows if aliases.intersection(row)]

    assert len(matches) == 1
    assert aliases <= set(matches[0])


def test_unique_examples(examples):
    commands = set(examples)

    assert len(commands) == len(examples)


def test_zsh_shortcuts(examples, mac_env):
    # Make conditional aliases available even on a runner without eza or LazyGit.
    script = """
        set -e
        hash eza=/usr/bin/true lazygit=/usr/bin/true
        print -rl -- ${(k)aliases} ${(k)functions}
        print -r -- ---
        source ./aliases.zsh
        source ./git-aliases.zsh
        source ./git-functions.zsh
        print -rl -- ${(k)aliases} ${(k)functions}
    """
    result = subprocess.check_output(
        ["zsh", "-dfc", script], cwd=ROOT / "dot_config/zsh", env=mac_env, text=True
    )
    before, after = result.split("---\n")
    names = set(after.split()) - set(before.split())
    public = {name for name in names if not name.startswith("_")}

    documented = {line.split()[0] for line in examples}

    assert {"ls", "lg", "gco", "zbs"} <= public
    assert public <= documented


def test_git_aliases(examples, mac_env):
    config = ROOT / "dot_config/git/aliases.gitconfig"
    keys = subprocess.check_output(
        ["git", "config", "--file", config, "--name-only", "--get-regexp", r"^alias\."],
        env=mac_env,
        text=True,
    )
    aliases = {key.removeprefix("alias.") for key in keys.splitlines()}

    documented = {line.split()[1] for line in examples if line.startswith("git ")}

    assert aliases and aliases <= documented


def test_cli_commands(examples):
    commands = set(COMMANDS)

    documented = {line.split()[1] for line in examples if line.startswith("zbs ")}

    assert commands <= documented
