"""Drive the actual confirmation prompts in a disposable terminal."""

import json
import os
import pty
import select
import subprocess
import sys
import time
from contextlib import contextmanager

import pytest

from zbs import snapshots as zbs

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS installation")


@contextmanager
def terminal_session(repo, env, *args, command=("./install.sh",), expected=0):
    master, slave = pty.openpty()
    try:
        child = subprocess.Popen(
            [*command, *args],
            cwd=repo,
            env=dict(
                env, TERM="xterm-256color", NO_COLOR="1", COLUMNS="96", LINES="30"
            ),
            stdin=slave,
            stdout=slave,
            stderr=slave,
        )

        def wait_for(marker):
            buffer = b""
            deadline = time.monotonic() + 15
            while marker not in buffer:
                if time.monotonic() >= deadline or child.poll() is not None:
                    pytest.fail(f"Missing {marker!r} in {buffer!r}")
                if select.select([master], [], [], 0.1)[0]:
                    buffer += os.read(master, 8192)
            return buffer

        try:
            yield wait_for, lambda keys: os.write(master, keys)
            # macOS waits for terminal output to drain before restoring the TTY.
            deadline = time.monotonic() + 15
            while child.poll() is None:
                assert time.monotonic() < deadline, "Wizard did not exit"
                if select.select([master], [], [], 0.05)[0]:
                    os.read(master, 8192)
            assert child.returncode == expected
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
    finally:
        os.close(slave)
        os.close(master)


def test_zsh_menu_opens_components_without_installing(mac, mac_env):
    _, home, repo, _ = mac
    shell = ("zsh", "-dfc", "source ./dot_config/zsh/aliases.zsh; zbs")

    with terminal_session(repo, mac_env, command=shell) as (wait_for, send):
        menu = wait_for(b"Esc Exit")
        send(b"jjjj\r")
        setup = wait_for(b"Enter Preview")
        send(b"\x1b")

    assert b"Main menu" in menu and b"zbs keys" in menu
    assert b"Choose components" in setup
    assert not (home / zbs.PROFILE).exists()
    assert not (home / "tools.log").exists()


@pytest.mark.parametrize("args", [(), ("setup",)])
def test_installer_opens_components_directly(mac, mac_env, args):
    _, home, repo, _ = mac

    with terminal_session(repo, mac_env, *args) as (wait_for, send):
        screen = wait_for(b"Enter Preview")
        send(b"q")

    assert b"Choose components" in screen and b"Main menu" not in screen
    assert not (home / zbs.PROFILE).exists()
    assert not (home / "tools.log").exists()


@pytest.mark.parametrize("approve", [False, True])
def test_extension_selector_requires_consent(mac, mac_env, approve):
    _, home, repo, _ = mac
    ids = (repo / "dot_config/private_zbs/extensions.txt").read_text().splitlines()
    with terminal_session(repo, mac_env, "--extensions", "--select") as (
        wait_for,
        send,
    ):
        wait_for(b"Enter Preview")
        send(b"a\r")
        preview = wait_for(b"   Install ")

        send(b"\x1b[C\r" if approve else b"\r")

    log = (home / "tools.log").read_text().splitlines()
    assert all(item.encode() in preview for item in ids)
    assert [s.split()[-1] for s in log if "--install-extension" in s] == (
        ids if approve else []
    )
    assert not (home / zbs.PROFILE).exists()


def test_extensions_without_selection_do_not_install_all(mac):
    cmd, home, _, _ = mac

    report = cmd("./install.sh", "--extensions", success=False)

    assert "--select" in report
    assert not (home / "tools.log").exists()


@pytest.mark.parametrize("filename", ["Brewfile", "extensions.txt", "components.json"])
def test_changed_software_stops_before_install(mac, mac_env, filename):
    _, home, repo, _ = mac
    manifest = repo / "dot_config/private_zbs" / filename
    extra = 'brew "synthetic"' if filename == "Brewfile" else "example.synthetic"
    env = dict(mac_env, TERM="dumb", PYTHONUNBUFFERED="1")
    with subprocess.Popen(
        ["./install.sh", "--apply", "--components", "vscode"],
        env=env,
        cwd=repo,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    ) as child:
        try:
            data = b""
            assert child.stdout is not None
            while b"[y/N]" not in data:
                assert select.select([child.stdout], [], [], 10)[0], data
                chunk = os.read(child.stdout.fileno(), 8192)
                assert chunk, data
                data += chunk
            if filename == "components.json":
                catalog = repo / "scripts/components.json"
                specs = json.loads(catalog.read_text())
                specs["shell"]["packages"].append("synthetic")
                catalog.write_text(json.dumps(specs))
            else:
                with manifest.open("a") as f:
                    f.write(extra + "\n")

            result, _ = child.communicate(b"y\n", timeout=15)
        finally:
            if child.poll() is None:
                child.kill()

    assert child.returncode != 0 and b"Source changed" in result
    assert not (home / "bundle").exists()
    assert not (home / zbs.BASE).exists()
    assert "--install-extension" not in (home / "tools.log").read_text()


@pytest.mark.parametrize("operation", ["restore", "update"])
def test_return_cancels_file_changes_in_terminal(mac, mac_env, operation):
    cmd, home, repo, upstream = mac
    cmd("./install.sh", "--apply", "--components", "shell", answer="y\n")
    before = (home / ".zshrc").read_bytes()
    head = cmd("git", "rev-parse", "HEAD")
    args = ["--restore", zbs.last(home)["backup"]]
    if operation == "update":
        with (upstream / "dot_zshrc").open("a") as file:
            file.write("\n# update\n")
        cmd("git", "commit", "-qam", "next", cwd=upstream)
        args = ["--update"]

    with terminal_session(repo, mac_env, *args) as (wait_for, send):
        wait_for(f"   {operation.title()} ".encode())
        send(b"\r")

    assert (home / ".zshrc").read_bytes() == before
    assert cmd("git", "rev-parse", "HEAD") == head
    assert len(zbs.backups(home)) == 1


def test_settings_menu_cancel_sync(mac, mac_env):
    cmd, home, repo, _ = mac
    cmd("./install.sh", "apply", "--components", "shell", answer="y\n")
    (home / ".zshrc").write_text("# local change\n")

    with terminal_session(repo, mac_env, "menu") as (wait_for, send):
        wait_for(b"Esc Exit")
        send(b"kkk\r")
        wait_for(b"Esc Back")
        send(b"jj\r")
        screen = wait_for(b"Update shared dotfiles")
        send(b"\r")

    assert b"Choose direction" in screen
    assert (home / ".zshrc").read_text() == "# local change\n"
    assert len(zbs.backups(home)) == 1


def test_reject_target_change_after_update_plan(mac, mac_env):
    cmd, home, repo, remote = mac
    cmd("./install.sh", "apply", "--components", "shell", answer="y\n")
    head = cmd("git", "rev-parse", "HEAD")
    (remote / "dot_zshrc").write_text("# upstream\n")
    cmd("git", "commit", "-qam", "change", cwd=remote)

    with terminal_session(repo, mac_env, "update", expected=1) as (wait_for, send):
        wait_for(b"   Update ")
        send(b"l\r")
        preview = wait_for(b"   Update ")
        (home / ".zshrc").write_text("# private-change\n")
        send(b"l\r")
        error = wait_for(b"Preview again.")

    assert b"Apply the reviewed update" in preview
    assert b"private-change" not in error
    assert cmd("git", "rev-parse", "HEAD") == head
    assert len(zbs.backups(home)) == 1


def test_sync_file_selection(mac, mac_env):
    cmd, home, repo, _ = mac
    cmd("./install.sh", "apply", "--components", "shell", answer="y\n")
    for name in (".zprofile", ".zshrc"):
        (home / name).write_text("# changed\n")

    with terminal_session(repo, mac_env, "sync", "shell") as (wait_for, send):
        wait_for(b"Enter Preview")
        send(b"j \r")
        wait_for(b"Update shared dotfiles")
        send(b"j\r")
        wait_for(b"   Apply ")
        send(b"l\r")

    assert (home / ".zprofile").read_text() == "# changed\n"
    assert (home / ".zshrc").read_bytes() == (repo / "dot_zshrc").read_bytes()
