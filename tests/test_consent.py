"""Drive the actual confirmation prompts in a disposable terminal."""

import json
import os
import pty
import select
import shutil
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
        wait_for(b"Choose components manually")
        send(b"j\r")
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
        wait_for(b"Choose components manually")
        send(b"j\r")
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


@pytest.fixture
def onboarding_mac(mac, mac_env):
    """Keep even the macOS app roots, launcher search and cellar synthetic."""
    cmd, home, repo, _ = mac
    tools = home.parent / "bin"
    for name in ("chezmoi", "python3"):
        (tools / name).symlink_to(shutil.which(name))
    mac_env.update(
        PATH=f"{tools}:/usr/bin:/bin:/usr/sbin:/sbin",
        HOMEBREW_PREFIX=str(home / "fakebrew"),
    )
    # Patch only system roots in the child. The CLI, renderer and TTY are real.
    script = """
import sys
from pathlib import Path
sys.path.insert(0, 'src')
from zbs import stacks, toolchains, cli
stacks.APPLICATIONS = Path.home()/'test-apps'
stacks.LIBRARY = Path.home()/'test-library'
toolchains.DOTNET_SYSTEM = Path.home()/'dotnet'
sys.exit(cli.main(['--source',str(Path.cwd()),*sys.argv[1:]]))
"""
    for name in (
        "a.extra-1.0.1",
        "a.extra-1.0.2",
        "vscode.builtin-1.0.0",
        "github.vscode-github-actions-1.0.0",
    ):
        (home / ".vscode/extensions" / name).mkdir(parents=True)
    for name in ("explicit", "dependency", "starship"):
        path = home / "fakebrew/Cellar" / name / "1"
        path.mkdir(parents=True)
        (path / "INSTALL_RECEIPT.json").write_text(
            json.dumps({"installed_on_request": name != "dependency"})
        )
    (home / "fakebrew/Caskroom/app").mkdir(parents=True)
    local = home / ".config/zbs/local"
    local.mkdir(parents=True)
    (local / "packages.txt").write_text("# keep")
    (local / "packages.txt").chmod(0o640)
    (local / "vscode.json").write_text('{"editor.fontSize":19}')
    vs = home / "Library/Application Support/Code/User/settings.json"
    vs.write_text(
        '{"editor.fontSize":12, "editor.tabSize":3, // keep\n "secret":"hidden",}'
    )
    (home / ".zshrc").write_text('touch "$HOME/executed"\n')
    return cmd, home, repo, ("python3", "-B", "-c", script)


def advance_to_plan(wait_for, send, stop=None):
    for stage, marker, keys in (
        ("discovery", b"Continue", b"\r"),
        ("components", b"Esc Cancel", b"mjj \r"),
        ("migration", b"Skip migration", b"\r"),
        ("preferences", b"Esc Cancel", b"a\r"),
        ("plan", b"Review changes", None),
    ):
        screen = wait_for(marker)
        assert b"hidden" not in screen
        if stop == stage:
            send(b"\x1b")
            return
        if keys:
            send(keys)
    assert b"1 settings" in screen and b"2 installed packages" in screen


@pytest.mark.parametrize(
    "stage", ["discovery", "components", "migration", "preferences", "plan"]
)
def test_cancel_onboarding(onboarding_mac, mac_env, stage):
    _, home, repo, command = onboarding_mac
    before = {
        p.relative_to(home): p.read_bytes()
        for p in home.rglob("*")
        if p.is_file() and ".git" not in p.parts
    }

    with terminal_session(repo, mac_env, "onboard", command=command) as actions:
        advance_to_plan(*actions, stop=stage)

    assert before == {
        p.relative_to(home): p.read_bytes()
        for p in home.rglob("*")
        if p.is_file() and ".git" not in p.parts
    }


def test_back_and_install_onboarding(onboarding_mac, mac_env):
    cmd, home, repo, command = onboarding_mac
    local = home / ".config/zbs/local"
    vs = home / "Library/Application Support/Code/User/settings.json"
    old = vs.read_bytes()

    with terminal_session(repo, mac_env, "onboard", command=command) as (
        wait_for,
        send,
    ):
        advance_to_plan(wait_for, send)
        send(b"h")
        wait_for(b"Skip migration")
        send(b"\r")
        assert b"4 / 4 selected" in wait_for(b"Esc Cancel")
        send(b"\r")
        wait_for(b"Review changes")
        send(b"j\r")
        detail = wait_for(b"Your installation plan")
        if b"Review changes" not in detail.split(b"Your installation plan")[-1]:
            wait_for(b"Review changes")
        assert (
            b"editor.tabSize" in detail
            and b"a.extra" in detail
            and b"hidden" not in detail
        )
        send(b"kk\r")
        wait_for(b"zbs doctor")

    assert (home / zbs.PROFILE).read_text().strip() == "shell,vscode"
    assert not (home / "executed").exists()
    assert json.loads(vs.read_bytes())["editor.tabSize"] == 3
    assert json.loads(vs.read_bytes())["editor.fontSize"] == 19
    assert (local / "extensions.txt").read_text() == "a.extra\n"
    assert (local / "packages.txt").read_text() == "# keep\nbrew explicit\ncask app\n"
    assert "explicit" not in (home / "bundle").read_text()
    assert "a.extra" not in (home / "tools.log").read_text()
    assert "Verified 1/1" in cmd("./install.sh", "backups", "--verify")
    with terminal_session(repo, mac_env, "onboard", command=command) as (
        wait_for,
        send,
    ):
        wait_for(b"Continue")
        send(b"\r")
        saved = wait_for(b"Esc Cancel")
        send(b"q")
    assert b"Current selection" in saved and b"2 / " in saved and b"Suggested" in saved
    cmd("./install.sh", "undo", answer="y\n")
    assert vs.read_bytes() == old
    assert (local / "packages.txt").read_text() == "# keep"
    assert (local / "packages.txt").stat().st_mode & 0o777 == 0o640
    assert not (local / "extensions.txt").exists()
    assert (local / "vscode.json").read_text() == '{"editor.fontSize":19}'


@pytest.mark.parametrize(
    "path", [".zshrc", ".config/zbs/local/packages.txt", "fakebrew/Caskroom/new-app"]
)
def test_stale_onboarding(onboarding_mac, mac_env, path):
    _, home, repo, command = onboarding_mac

    with terminal_session(repo, mac_env, "onboard", command=command, expected=1) as (
        wait_for,
        send,
    ):
        advance_to_plan(wait_for, send)
        if "Caskroom" in path:
            (home / path).mkdir()
        else:
            (home / path).write_text("late edit")
        send(b"kk\r")
        wait_for(b"changed")

    assert not (home / zbs.PROFILE).exists()
    assert not (home / "tools.log").exists()


@pytest.mark.parametrize("args", [("onboard",), ("setup",)])
def test_onboarding_rejects_legacy_profile(onboarding_mac, mac_env, args):
    _, home, repo, command = onboarding_mac
    old = home / ".config/mac-setup/components"
    old.parent.mkdir()
    old.symlink_to("missing")

    with terminal_session(repo, mac_env, *args, command=command, expected=1) as (
        wait_for,
        send,
    ):
        if args == ("setup",):
            wait_for(b"Choose components manually")
            send(b"\r")
        wait_for(b"mac-setup/components")

    assert not (home / zbs.PROFILE).exists()


def test_repeat_setup_still_opens_existing_selection(onboarding_mac, mac_env):
    _, home, repo, command = onboarding_mac
    (home / zbs.PROFILE).write_text("shell,git")

    with terminal_session(repo, mac_env, "setup", command=command) as (wait_for, send):
        screen = wait_for(b"Enter Preview")
        send(b"q")

    assert b"Choose components" in screen and b"Welcome" not in screen
    assert not (home / "tools.log").exists()


def test_onboard_checks_startup_before_install(onboarding_mac, mac_env):
    _, home, repo, command = onboarding_mac
    (home / ".rbenv").mkdir()

    with terminal_session(repo, mac_env, "onboard", command=command) as (
        wait_for,
        send,
    ):
        wait_for(b"Continue")
        send(b"\r")
        wait_for(b"Esc Cancel")
        send(b"m" + b"j" * 10 + b" \r")
        wait_for(b"Skip migration")
        send(b"j\r")
        wait_for(b"Review changes")
        send(b"kk\r")
        assert b"preserved the SDK" in wait_for(b"   Replace ")
        send(b"\r")

    assert not (home / "tools.log").exists()
    assert not (home / zbs.PROFILE).exists()


def test_first_install_skips_empty_migration(onboarding_mac, mac_env):
    _, home, repo, command = onboarding_mac
    mac_env["HOMEBREW_PREFIX"] = str(home / "empty")
    (home / ".gitconfig").unlink()
    (home / ".zshrc").unlink()
    (home / "Library/Application Support/Code/User/settings.json").unlink()
    (home / ".config/zbs/local/vscode.json").unlink()
    (home / ".config/zbs/local/packages.txt").unlink()

    with terminal_session(repo, mac_env, "setup", command=command) as (wait_for, send):
        wait_for(b"Choose components manually")
        send(b"\r")
        wait_for(b"Continue")
        send(b"\r")
        wait_for(b"Esc Cancel")
        send(b"m\r")
        preview = wait_for(b"Review changes")
        send(b"\r")

    assert b"Keep your preferences" not in preview
    assert b"Your installation plan" in preview
    assert not (home / zbs.PROFILE).exists()
    assert not (home / "tools.log").exists()


def test_protect_personal_git_config(onboarding_mac, mac_env):
    _, home, repo, command = onboarding_mac
    config = home / ".config/git/config"
    config.parent.mkdir()
    data = "[alias]\n mine = status\n[credential]\n helper = private-helper\n"
    config.write_text(data)

    with terminal_session(repo, mac_env, "onboard", command=command) as (
        wait_for,
        send,
    ):
        wait_for(b"Continue")
        send(b"\r")
        wait_for(b"Esc Cancel")
        send(b"m \r")
        output = wait_for(b"Change selection")
        send(b"q")

    assert b"Keep personal Git" in output and b"private-helper" not in output
    assert config.read_text() == data


def test_malformed_settings_manual_guidance(onboarding_mac, mac_env):
    _, home, repo, command = onboarding_mac
    path = home / "Library/Application Support/Code/User/settings.json"
    path.write_text("{ invalid private-content")

    with terminal_session(repo, mac_env, "onboard", command=command) as (
        wait_for,
        send,
    ):
        wait_for(b"Continue")
        send(b"\r")
        wait_for(b"Esc Cancel")
        send(b"mjj \r")
        output = wait_for(b"Skip migration")
        send(b"q")

    assert b"Cannot parse" in output and b"private-content" not in output
    assert path.read_text() == "{ invalid private-content"


def test_back_does_not_approve_new_setting_value(onboarding_mac, mac_env):
    _, home, repo, command = onboarding_mac
    path = home / "Library/Application Support/Code/User/settings.json"

    with terminal_session(repo, mac_env, "onboard", command=command, expected=1) as (
        wait_for,
        send,
    ):
        advance_to_plan(wait_for, send)
        send(b"h")
        wait_for(b"Skip migration")
        send(b"h")
        wait_for(b"Esc Cancel")
        path.write_text('{"editor.tabSize": 8}')
        send(b"\r")
        wait_for(b"Inputs changed")

    assert not (home / "tools.log").exists()
    assert not (home / zbs.PROFILE).exists()
    assert path.read_text() == '{"editor.tabSize": 8}'


def test_git_parent_link_allows_reselection(onboarding_mac, mac_env):
    _, home, repo, command = onboarding_mac
    link = home / ".config/git"
    link.symlink_to(home.parent)

    with terminal_session(repo, mac_env, "onboard", command=command) as (
        wait_for,
        send,
    ):
        wait_for(b"Continue")
        send(b"\r")
        wait_for(b"Esc Cancel")
        send(b"m \r")
        screen = wait_for(b"Change selection")
        send(b"\r")
        wait_for(b"Esc Cancel")
        send(b"q")

    assert b"Ownership conflict" in screen
    assert link.is_symlink()
    assert not (home / zbs.PROFILE).exists()


def test_partial_import_is_repeatable_and_reversible(onboarding_mac, mac_env):
    cmd, home, repo, command = onboarding_mac
    local = home / ".config/zbs/local"
    settings = "Library/Application Support/Code/User/settings.json"
    paths = [
        settings,
        ".zshrc",
        ".gitconfig",
        *(
            f".config/zbs/local/{name}"
            for name in ("vscode.json", "extensions.txt", "packages.txt")
        ),
    ]
    original = zbs.state(home, paths)

    for attempt in range(2):
        with terminal_session(repo, mac_env, "onboard", command=command) as (
            wait_for,
            send,
        ):
            wait_for(b"Continue")
            send(b"\r")
            wait_for(b"Esc Cancel")
            send(b"mjj \r")
            wait_for(b"Skip migration")
            send(b"\r")
            choices = wait_for(b"Esc Cancel")
            if attempt == 0:
                assert b"editor.tabSize" in choices
                send(b" \r")
            else:
                assert b"editor.tabSize" not in choices
                send(b"\r")
            wait_for(b"Review changes")
            send(b"kk\r")
            wait_for(b"zbs doctor")
        assert json.loads((local / "vscode.json").read_bytes()) == {
            "editor.fontSize": 19,
            "editor.tabSize": 3,
        }
        assert (local / "packages.txt").read_text() == "# keep"
        assert not (local / "extensions.txt").exists()
        assert not (home / "executed").exists()
        assert not cmd("chezmoi", "diff", "--include=files,symlinks")

    cmd("./install.sh", "undo", answer="y\n")
    assert zbs.state(home, paths) == original
    assert "Verified 3/3" in cmd("./install.sh", "backups", "--verify")
