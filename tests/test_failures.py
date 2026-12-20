"""Recover from failures before, during and after a file installation."""

import shlex
import shutil
import sys

import pytest

from zbs import recovery, snapshots
from zbs.workspace import Workspace

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS installation")


def fail_chezmoi(directory):
    """Fail after one real file write, without affecting temporary render jobs."""
    binary = shutil.which("chezmoi")
    assert binary is not None, "This test requires chezmoi on PATH"
    real = shlex.quote(binary)
    exe = directory / "chezmoi"
    exe.write_text(f"""#!/bin/sh
set -eu
if [ "$1" = apply ] && [ "$2" = "--include=files,symlinks" ]; then
  {real} apply --force "$HOME/.zshrc"
  exit 37
fi
exec {real} "$@"
""")
    exe.chmod(0o755)


def fail_tool(directory, step):
    name, condition = {
        "brew": ("brew", '[ "$1" = bundle ]'),
        "rustup": ("rustup", '[ "$1" = toolchain ]'),
        "code": ("code", '[ "$1" = --install-extension ]'),
        "lazy": ("nvim", '[ "$2" = "+Lazy! restore" ]'),
        "mason": ("nvim", '[ "$2" = -u ]'),
        "tldr": ("tldr", '[ "$1" = --update ]'),
    }[step]
    exe = directory / name
    exe.write_text(
        exe.read_text().replace("set -eu", f"set -eu\nif {condition}; then exit 37; fi")
    )


@pytest.mark.parametrize(
    "step, group",
    [
        ("brew", "git"),
        ("rustup", "rust"),
        ("code", "vscode"),
        ("lazy", "nvim"),
        ("mason", "nvim"),
        ("tldr", "go"),
    ],
)
def test_restore_after_software_failure(mac, step, group):
    cmd, home, repo, _ = mac
    cmd("./install.sh", "--apply", "--components", "shell", answer="y\n")
    paths = Workspace(repo, home).paths + [snapshots.PROFILE]
    initial = snapshots.state(home, paths)
    prior = snapshots.last(home)["backup"]
    fail_tool(home.parent / "bin", step)

    report = cmd(
        "./install.sh", "--apply", "--components", group, answer="y\n", success=False
    )

    (newest,) = [b.name for b in snapshots.backups(home) if b.name != prior]
    assert f"./install.sh --restore {newest}" in report
    assert not recovery.pending(home)
    assert "Verified 2/2" in cmd("./install.sh", "--backups", "--verify")
    if step in ("brew", "rustup"):
        assert snapshots.state(home, paths) == initial
        assert snapshots.last(home)["backup"] == prior
    else:
        assert snapshots.last(home)["backup"] == newest
        assert snapshots.state(home, paths) != initial

    cmd("./install.sh", "--restore", newest, answer="y\n")

    assert snapshots.state(home, paths) == initial


@pytest.mark.parametrize("operation", ["install", "update"])
@pytest.mark.parametrize("mode", ["resume", "rollback"])
def test_interrupt_chezmoi_during_file_change(mac, operation, mode):
    cmd, home, repo, upstream = mac
    cmd("./install.sh", "--apply", "--components", "shell", answer="y\n")
    original = snapshots.state(home, Workspace(repo, home).paths + [snapshots.PROFILE])
    prior = snapshots.last(home)
    source = upstream if operation == "update" else repo
    for name in ("dot_zshrc", "dot_zprofile"):
        with (source / name).open("a") as file:
            file.write("\n# approved change\n")
    args = ["--apply", "--components", "shell,git"]
    if operation == "update":
        cmd("git", "commit", "-qam", "new", cwd=upstream)
        args = ["--update"]
    fail_chezmoi(home.parent / "bin")

    report = cmd("./install.sh", *args, answer="y\ny\n", success=False)

    assert "./install.sh --recover" in report and recovery.pending(home)
    assert "approved change" in (home / ".zshrc").read_text()
    assert "approved change" not in (home / ".zprofile").read_text()
    assert "--recover" in cmd("./install.sh", "--undo", success=False)

    cmd("./install.sh", "--recover", "--" + mode, answer="y\n")

    assert not recovery.pending(home)
    if mode == "rollback":
        assert snapshots.state(home, original) == original
        assert snapshots.last(home) == prior
    else:
        assert "approved change" in (home / ".zprofile").read_text()
        assert cmd("chezmoi", "verify", "--include=files,symlinks") == ""
        assert snapshots.last(home)["backup"] != prior["backup"]


def test_private_homebrew_error_is_actionable(mac):
    cmd, home, _, _ = mac
    local = home / ".config/zbs/local"
    local.mkdir(parents=True)
    (local / "packages.txt").write_text("brew private-tool")
    fail_tool(home.parent / "bin", "brew")

    report = cmd(
        "./install.sh", "apply", "--components", "shell", answer="y\n", success=False
    )

    assert "Homebrew failed (exit 37)" in report
    assert "./install.sh plan --components shell" in report
    assert "zbs plan" in report and "private-tool" not in report
    assert not (home / snapshots.PROFILE).exists()
