"""Personal preferences stay in a synthetic HOME across the real chezmoi lifecycle."""

import json
import os
import select
import subprocess
import sys

import pytest

from zbs import snapshots
from zbs.local import DIRECTORY, FILES, Local, merge

SETTINGS = "Library/Application Support/Code/User/settings.json"
macos = pytest.mark.skipif(sys.platform != "darwin", reason="macOS installation")


@pytest.fixture
def local(mac):
    cmd, home, _, _ = mac
    path = home / DIRECTORY
    assert cmd("./install.sh", "local") == str(path)
    return path


def test_absent_inputs_are_optional(mac):
    cmd, home, _, _ = mac

    report = cmd("./install.sh", "plan", "--components", "vscode")

    assert "Personal packages" not in report and "Personal extensions" not in report
    assert not (home / DIRECTORY).exists()


def test_local_creates_only_a_private_directory(mac, local):
    cmd, _, _, _ = mac
    assert local.stat().st_mode & 0o777 == 0o700
    assert not any(local.iterdir())
    (local / "shell.zsh").write_text("# keep")

    result = cmd("./install.sh", "local")

    assert result == str(local)
    assert (local / "shell.zsh").read_text() == "# keep"


def test_merge_replaces_arrays_and_scalars():
    base = {"a": [1, 2], "b": {"x": [1], "y": False}, "c": 2, "d": {"x": 1}}

    result = merge(base, {"a": [], "b": {"x": [3]}, "c": None, "d": False})

    assert result == {"a": [], "b": {"x": [3], "y": False}, "c": None, "d": False}


@macos
def test_vscode_round_trip(mac, local):
    cmd, home, _, _ = mac
    # This home starts with the directory modes of the private chezmoi targets.
    for path in ("Library", "Library/Application Support/Code"):
        (home / path).chmod(0o700)
    target = home / SETTINGS
    override = local / "vscode.json"
    data = {
        "editor.fontSize": 17,
        "files.exclude": {"**/.ruff_cache": False, "private": True},
        "[python]": {"editor.formatOnSave": True},
        "ty.inlayHints.variableTypes": False,
        "literal": ['{{ fail "private-value" }}', "日本語"],
    }
    override.write_text(json.dumps(data))
    args = ("./install.sh", "apply", "--components", "vscode,python")

    preview = cmd("./install.sh", "plan", "--components", "vscode,python")
    first = cmd(*args, answer="y\n")
    installed = target.read_bytes()
    result = json.loads(installed)
    second = cmd(*args, answer="y\n")

    assert "private-value" not in preview + first + second
    assert result["editor.fontSize"] == 17
    assert result["files.exclude"]["**/.ruff_cache"] is False
    assert result["files.exclude"]["**/.mypy_cache"] is True
    assert result["files.exclude"]["private"] is True
    assert result["[python]"]["editor.defaultFormatter"]
    assert result["[python]"]["editor.formatOnSave"] is True
    assert result["literal"] == data["literal"]
    assert result["ty.inlayHints.variableTypes"] is False
    assert installed == target.read_bytes() and SETTINGS not in second
    assert cmd("chezmoi", "diff") == cmd("chezmoi", "verify") == ""
    assert str(DIRECTORY) not in cmd("chezmoi", "managed")
    assert cmd("git", "status", "--porcelain") == ""

    override.write_text('{"editor.fontSize": 19}')
    assert "19" in cmd("chezmoi", "diff", target)
    cmd("chezmoi", "verify", target, success=False)
    cmd(*args, answer="y\n")
    assert json.loads(target.read_bytes())["editor.fontSize"] == 19
    assert "literal" not in json.loads(target.read_bytes())

    override.unlink()
    cmd(*args, answer="y\n")
    assert json.loads(target.read_bytes())["editor.fontSize"] == 14
    assert cmd("chezmoi", "diff") == cmd("chezmoi", "verify") == ""


@macos
def test_update_regenerates_shared_values(mac, local):
    cmd, home, _, upstream = mac
    override = local / "vscode.json"
    override.write_text('{"editor.fontSize": 18}')
    cmd("./install.sh", "apply", "--components", "vscode", answer="y\n")
    source = upstream / "scripts/vscode.json.tmpl"
    source.write_text(source.read_text().replace(": 14,", ": 16,"))
    cmd("git", "commit", "-qam", "New defaults", cwd=upstream)
    log = (home / "tools.log").read_bytes()

    report = cmd("./install.sh", "update", answer="y\ny\n")

    updated = json.loads((home / SETTINGS).read_text())
    assert "Updated." in report
    assert updated["editor.fontSize"] == 18
    assert updated["terminal.integrated.fontSize"] == 16
    assert override.read_text() == '{"editor.fontSize": 18}'
    assert cmd("chezmoi", "verify", "--include=files,symlinks") == ""
    assert cmd("git", "status", "--porcelain") == ""
    assert (home / "tools.log").read_bytes() == log


@macos
def test_native_git_and_shell_precedence(mac, local):
    cmd, home, repo, _ = mac
    legacy = home / ".config/zsh/local.zsh"
    legacy.parent.mkdir()
    legacy.write_text("export LEGACY=kept\nexport ORDER=first\n")
    (local / "shell.zsh").write_text(
        'export ORDER=last\nexport PATH="$HOME/mine:$PATH"\n'
        "alias dev='print personal'\nmy_tool() { print shared-$LEGACY-$ORDER; }\n"
        'touch "$HOME/interactive"\n'
    )
    git = home / ".config/git"
    git.mkdir()
    # Upgrade the previous managed Git config with only its shared include.
    (git / "config").write_text("[include]\n path = aliases.gitconfig\n")
    (git / "ignore").write_text("private-pattern\n")
    (local / "git.config").write_text(
        "[core]\n editor = vi\n pager = cat\n[alias]\n st = status -sb\n[pull]\n ff = false\n"
    )
    identity = home / ".gitconfig"
    identity.write_text(
        identity.read_text() + f'[includeIf "gitdir:{repo}/"]\n path = ~/project\n'
    )
    (home / "project").write_text("[pull]\n ff = true\n")
    original = identity.read_bytes()

    cmd("./install.sh", "apply", "--components", "git", answer="y\n")
    cmd("./install.sh", "apply", answer="y\n")

    assert not (home / "interactive").exists()
    assert cmd("git", "config", "alias.st") == "status -sb"
    assert cmd("git", "config", "core.editor") == "vi"
    assert cmd("git", "config", "core.pager") == "cat"
    assert cmd("git", "config", "pull.ff") == "true"
    assert cmd("git", "config", "user.name") == "Local test"
    assert identity.read_bytes() == original
    assert (git / "ignore").read_text() == "private-pattern\n"
    assert "shared-kept-last" in cmd("zsh", "-ic", "my_tool")
    assert "personal" in cmd("zsh", "-ic", 'dev; print "$path[1]"')
    assert str(home / "mine") in cmd("zsh", "-ic", 'print "$path[1]"')
    assert (home / "interactive").is_file()
    assert "ORDER=first" in legacy.read_text()
    (local / "git.config").unlink()
    assert cmd("git", "config", "core.pager") == "delta"


@pytest.mark.parametrize(
    "name,content",
    [
        ("vscode.json", b'{"secret":'),
        ("vscode.json", b'["secret"]'),
        ("vscode.json", b'{"secret":0,"secret":1}'),
        ("vscode.json", b'{"secret":NaN}'),
        ("vscode.json", b'{"secret":1e1000}'),
        ("shell.zsh", b"if [[ secret"),
        ("git.config", b"[secret"),
        ("packages.txt", b'brew "secret"; system("touch marker")'),
        ("packages.txt", b"brew $(touch secret)"),
        ("packages.txt", b"brew --secret"),
        ("packages.txt", b"brew redis#{secret}"),
        ("packages.txt", b"cask secret extra"),
        ("packages.txt", b"brew secret/other/name"),
        ("packages.txt", b"brew secret\x00"),
        ("extensions.txt", b"secret.id --force"),
        ("extensions.txt", b"--secret.id"),
        ("extensions.txt", b"secret.\xff"),
    ],
)
def test_invalid_input_stops_privately(mac, local, name, content):
    cmd, home, repo, _ = mac
    (local / name).write_bytes(content)

    error = cmd("./install.sh", "plan", "--components", "vscode,git", success=False)

    assert name in error and "secret" not in error
    assert not (repo / "marker").exists() and not (repo / "secret").exists()
    assert not (home / "tools.log").exists()
    assert not (home / snapshots.BASE).exists()


@macos
def test_invalid_json_never_replaces_live_settings(mac, local):
    cmd, home, _, _ = mac
    cmd("./install.sh", "apply", "--components", "vscode", answer="y\n")
    target = home / SETTINGS
    before = target.read_bytes()
    (local / "vscode.json").write_text('{"secret":')

    error = cmd("./install.sh", "apply", answer="y\n", success=False)
    direct = cmd("chezmoi", "apply", "--force", target, success=False)

    assert "secret" not in error + direct
    assert target.read_bytes() == before
    assert len(snapshots.backups(home)) == 1


@pytest.mark.parametrize(
    "kind", ["symlink", "parent", "dangling", "fifo", "directory", "unreadable"]
)
def test_unsafe_files_fail_closed(mac, local, kind):
    cmd, home, _, _ = mac
    target = local / "vscode.json"
    if kind == "parent":
        local.rename(home / "other")
        local.symlink_to(home / "other")
    elif kind == "fifo":
        os.mkfifo(target)
    elif kind == "directory":
        target.mkdir()
    elif kind == "unreadable":
        target.write_text("{}")
        target.chmod(0)
        if os.access(target, os.R_OK):
            pytest.skip("Privileged user can read mode 000")
    else:
        target.symlink_to(home / ("missing" if kind == "dangling" else SETTINGS))

    with pytest.raises((OSError, ValueError)):
        Local.load(home)
    cmd("chezmoi", "cat", home / SETTINGS, success=False)

    assert (home / SETTINGS).read_text() == "{}"


@macos
def test_recovery_and_selection_never_own_local_files(mac, local):
    cmd, home, _, _ = mac
    for name in FILES:
        (local / name).write_text(
            "{}" if name in ("vscode.json", "theme.json") else "# local"
        )
    cmd("./install.sh", "apply", "--components", "git,vscode", answer="y\n")
    first = snapshots.last(home)["backup"]
    (local / "vscode.json").write_text('{"editor.fontSize": 21}')
    expected = {p.name: p.read_bytes() for p in local.iterdir()}

    cmd(
        "./install.sh",
        "apply",
        "--components",
        "shell",
        "--restore-removed",
        "git,vscode",
        answer="y\n",
    )
    assert (home / SETTINGS).read_text() == "{}"
    cmd("./install.sh", "undo", answer="y\n")
    assert {p.name: p.read_bytes() for p in local.iterdir()} == expected
    cmd("./install.sh", "restore", first, answer="y\n")

    assert {p.name: p.read_bytes() for p in local.iterdir()} == expected
    assert all(not (backup / DIRECTORY).exists() for backup in snapshots.backups(home))
    cmd("./install.sh", "apply", "--components", "vscode", answer="y\n")
    assert json.loads((home / SETTINGS).read_text())["editor.fontSize"] == 21


@macos
def test_personal_software_preview_install_and_diagnostics(mac, local):
    cmd, home, _, _ = mac
    tools = home.parent / "bin"
    (tools / "swift").symlink_to("/usr/bin/true")
    for name, cases in [
        ("brew", "  brew:list) echo installed ;;"),
        ("code", "  code:--list-extensions) echo PRIVATE.installed ;;"),
    ]:
        tool = tools / name
        tool.write_text(
            tool.read_text().replace("  brew:--prefix)", cases + "\n  brew:--prefix)")
        )
    (local / "packages.txt").write_text(
        "# example\n\nbrew jq\nbrew installed\nbrew postgresql@17 # data\nbrew postgresql@17\ncask private-app\n"
    )
    (local / "extensions.txt").write_text(
        "# optional\nPrivate.Tool\nprivate.tool\nprivate.installed\nGitHub.GitHub-Actions\n"
    )

    report = cmd("./install.sh", "setup", answer="vscode\n\n")
    assert "Personal formulae" in report and "Personal casks" in report
    assert "Personal extensions" in report and "Cancelled" in report
    assert not (home / "bundle").exists()
    assert "--install-extension" not in (home / "tools.log").read_text()
    report += cmd("./install.sh", "apply", "--components", "vscode", answer="y\n")
    bundle = (home / "bundle").read_text().splitlines()
    log = (home / "tools.log").read_text().splitlines()
    assert bundle.count('brew "postgresql@17"') == bundle.count('brew "jq"') == 1
    assert bundle.count('cask "private-app"') == 1
    assert 'brew "installed"' not in bundle
    assert log.count("code --install-extension private.tool") == 1
    assert log.count("code --install-extension github.vscode-github-actions") == 1
    assert "code --install-extension private.installed" not in log
    for args in [(), ("--deep",)]:
        doctor = cmd("./install.sh", "doctor", *args, success=False)
        assert "Missing personal extensions" in doctor
        assert (
            "Missing personal formulae" in doctor and "Missing personal casks" in doctor
        )
        report += doctor
    assert all(
        secret not in report.lower()
        for secret in ("private.tool", "private-app", "postgresql@17")
    )

    (local / "packages.txt").unlink()
    (local / "extensions.txt").unlink()
    cmd("./install.sh", "apply", answer="y\n")
    assert "postgresql" not in (home / "bundle").read_text()
    assert "uninstall" not in (home / "tools.log").read_text()


@macos
def test_extensions_selection_and_consent(mac, local):
    cmd, home, _, _ = mac
    (local / "extensions.txt").write_text("Private.Tool\nprivate.tool\n")
    cmd("./install.sh", "apply", "--components", "shell", answer="y\n")
    cmd("./install.sh", "extensions")
    preview = cmd("./install.sh", "extensions", "--components", "vscode", answer="n\n")
    assert "Personal extensions" in preview
    assert "private.tool" not in preview.lower()
    assert "--install-extension" not in (home / "tools.log").read_text()

    cmd("./install.sh", "extensions", "--components", "vscode", answer="y\n")

    assert (home / "tools.log").read_text().count(
        "--install-extension private.tool"
    ) == 1


@macos
@pytest.mark.parametrize(
    "action,name",
    [
        ("apply", "packages.txt"),
        ("apply", "shell.zsh"),
        ("apply", "git.config"),
        ("apply", "vscode.json"),
        ("extensions", "extensions.txt"),
        ("update", "shell.zsh"),
    ],
)
def test_edits_during_confirmation_require_new_preview(
    mac, mac_env, local, action, name
):
    cmd, home, repo, upstream = mac
    args = ["./install.sh", action]
    if action == "update":
        cmd("./install.sh", "apply", "--components", "shell", answer="y\n")
        cmd("git", "commit", "--allow-empty", "-qm", "next", cwd=upstream)
    else:
        args += ["--components", "vscode"]
    before = snapshots.backups(home)
    head = cmd("git", "rev-parse", "HEAD")
    path = local / name
    if name == "packages.txt":
        path.write_text("brew redis")
    if name == "shell.zsh":
        path.write_text("# original")
    with subprocess.Popen(
        args,
        cwd=repo,
        env=dict(mac_env, TERM="dumb", PYTHONUNBUFFERED="1"),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    ) as child:
        try:
            assert child.stdout is not None
            preview = b""
            while b"[y/N]" not in preview:
                assert select.select([child.stdout], [], [], 12)[0], preview
                data = os.read(child.stdout.fileno(), 8192)
                assert data, preview
                preview += data

            if name == "packages.txt":
                path.unlink()
            elif name == "shell.zsh":
                path.write_text("# secret")
            else:
                path.write_text("secret")
            result, _ = child.communicate(b"y\n", timeout=15)
        finally:
            if child.poll() is None:
                child.kill()

    assert child.returncode != 0 and b"Preview again" in result
    assert b"secret" not in result
    assert snapshots.backups(home) == before
    assert cmd("git", "rev-parse", "HEAD") == head
    if action != "update":
        assert not (home / "bundle").exists()
        assert "--install-extension" not in (home / "tools.log").read_text()


def test_git_excludes_even_accidental_source_copies(mac):
    cmd, _, repo, _ = mac
    copied = repo / "dot_config/private_zbs/private_local"
    copied.mkdir()
    (copied / "private_shell.zsh").write_text("# sample")

    status = cmd("git", "status", "--porcelain", "--untracked-files=all")
    managed = cmd("chezmoi", "managed")

    assert not status
    assert str(DIRECTORY) not in managed


def test_local_refuses_to_create_through_a_link(mac):
    cmd, home, _, _ = mac
    other = home / "other"
    other.mkdir()
    (home / ".config").symlink_to(other)

    cmd("./install.sh", "local", success=False)

    assert not list(other.iterdir())


@pytest.mark.parametrize("present", [False, True])
def test_personal_terraform_respects_devops_selection(mac, local, monkeypatch, present):
    from zbs.software import inventory
    from zbs.workspace import Workspace

    _, home, repo, _ = mac
    (local / "packages.txt").write_text("brew terraform\nbrew redis\n")
    tools = home / "bin"
    tools.mkdir()
    monkeypatch.setenv("PATH", str(tools))
    if present:
        (tools / "terraform").symlink_to("/usr/bin/true")

    plan = inventory(Workspace(repo, home), ["devops"], [])

    assert 'brew "redis"' in plan.brewfile
    assert [line for line in plan.brewfile if "terraform" in line] == (
        [] if present else ['brew "hashicorp/tap/terraform", trusted: true']
    )


@macos
@pytest.mark.parametrize("option", ["core.abbrev", "color.ui"])
def test_git_errors_do_not_expose_values(mac, local, option):
    cmd, _, _, _ = mac
    cmd("./install.sh", "apply", "--components", "git", answer="y\n")
    section, key = option.split(".")
    (local / "git.config").write_text(f"[{section}]\n {key} = private-message\n")

    report = cmd("./install.sh", "update", success=False)

    assert "private-message" not in report


@macos
def test_update_preview_skips_git_monitor(mac, local):
    cmd, home, _, upstream = mac
    cmd("./install.sh", "apply", "--components", "git", answer="y\n")
    cmd("git", "commit", "--allow-empty", "-qm", "next", cwd=upstream)
    monitor = home / "monitor"
    monitor.write_text('#!/bin/sh\ntouch "$HOME/invoked"\nexit 1\n')
    monitor.chmod(0o755)
    (local / "git.config").write_text(f"[core]\n fsmonitor = {monitor}\n")

    cmd("./install.sh", "update", answer="n\n")

    assert not (home / "invoked").exists()
