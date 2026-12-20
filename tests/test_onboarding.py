"""Synthetic homes only. Make accidental reads, process starts and network calls fail."""

import json
import os
import socket
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from zbs import cli, discovery, stacks, toolchains
from zbs.configuration import VSCODE
from zbs.discovery import discover
from zbs.local import DIRECTORY, Local
from zbs.preferences import Options, differences, jsonc
from zbs.recommendations import recommend
from zbs.snapshots import PROFILE
from zbs.workspace import Workspace


@pytest.fixture
def ws(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(
        os,
        "environ",
        {
            "HOME": str(home),
            "PATH": str(home / "bin"),
            "HOMEBREW_PREFIX": str(home / "brew"),
        },
    )
    monkeypatch.setattr(stacks, "APPLICATIONS", tmp_path / "Applications")
    monkeypatch.setattr(stacks, "LIBRARY", tmp_path / "Library")
    monkeypatch.setattr(toolchains, "DOTNET_SYSTEM", tmp_path / "dotnet")
    return Workspace(Workspace.locate().root, home)


def write(path, text="decoy"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def binary(path):
    write(path, '#!/bin/sh\ntouch "$HOME/executed"\n').chmod(0o755)
    return path


def choices(ws):
    return {
        name
        for name, item in recommend(ws.components, discover(ws)).items()
        if item.selected
    }


def test_clean_mac(ws):
    result = choices(ws)

    assert result == {"shell"}
    assert not list(ws.home.iterdir())


@pytest.mark.parametrize(
    "group,tools,files",
    [
        ("web", "node npm", ""),
        ("python", "uv", ".local/share/uv/python/cpython-3.13/bin/python3"),
        ("rust", "rustup", ".rustup/toolchains/stable/bin/rustc"),
        ("go", "go", ""),
        ("cpp", "cmake ninja", ""),
        ("ruby", "rbenv", ".rbenv/versions/3.3/bin/ruby"),
        ("ios", "", "Applications/Xcode.app/Contents/Developer/usr/bin/xcodebuild"),
        ("android", "", "Applications/Android Studio.app/Contents/launcher"),
        (
            "jvm",
            "",
            "Library/Java/JavaVirtualMachines/a/Contents/Home/bin/java:Library/Java/JavaVirtualMachines/a/Contents/Home/bin/javac",
        ),
        ("flutter", "", "flutter/bin/flutter"),
        ("dotnet", "", ".dotnet/dotnet:.dotnet/sdk/8/dotnet.dll"),
        ("php", "php", ""),
        ("devops", "kubectl", ""),
        ("elixir", "elixir", ""),
        ("lua", "lua", ""),
        ("zig", "zig", ""),
        ("containers", "docker", ""),
    ],
)
def test_stack_evidence(ws, group, tools, files):
    for name in tools.split():
        binary(ws.home / "bin" / name)
    for path in filter(None, files.split(":")):
        binary(ws.home / path)

    result = choices(ws)

    assert result == {"shell", group}
    assert not (ws.home / "executed").exists()


def test_weak_signals(ws, monkeypatch):
    for name in (
        "rustup",
        "cargo",
        "rustc",
        "mise",
        "asdf",
        "pyenv",
        "rbenv",
        "npm",
        "dotnet",
        "clang++",
        "fvm",
    ):
        binary(ws.home / "bin" / name)
    for name in ("ruby", "python3"):
        (ws.home / "bin" / name).symlink_to("/usr/bin/" + name)
    (ws.home / ".vscode/extensions/golang.go-1.2.0").mkdir(parents=True)
    (stacks.LIBRARY / "Developer/CommandLineTools").mkdir(parents=True)
    folder = ws.home / "brew/Cellar/lua/1"
    write(folder / "INSTALL_RECEIPT.json", '{"installed_on_request": false}')
    (ws.home / "bin/lua").symlink_to(binary(folder / "bin/lua"))

    found = discover(ws)
    result = recommend(ws.components, found)

    assert choices(ws) == {"shell"}
    assert "Extension only" in result["go"].reason
    assert "lua" in found.weak
    assert "Apple Command Line Tools" in found.configuration


def test_nonstandard_sdk_and_shim(ws, monkeypatch):
    sdk = ws.home / "Other SDK"
    binary(sdk / "installs/zig/1/bin/zig")
    binary(sdk / "shims/go")
    monkeypatch.setenv("MISE_DATA_DIR", str(sdk))
    monkeypatch.setenv("PATH", str(sdk / "shims"))

    found = discover(ws)

    assert "go" in found.weak
    assert choices(ws) == {"shell", "zig"}
    assert ("zig", "Managed zig") in found.sdks


def test_configuration_and_ownership(ws):
    for path in (
        ".p10k.zsh",
        ".zpreztorc",
        ".zprofile",
        ".vimrc",
        ".gitconfig",
        VSCODE,
    ):
        write(ws.home / path)
    for path in (
        ".oh-my-zsh",
        ".local/share/zinit",
        ".local/share/chezmoi",
        ".local/share/yadm/repo.git",
        ".config/nvim",
        ".local/share/nvim/lazy/LazyVim",
    ):
        (ws.home / path).mkdir(parents=True)
    for name in (
        "stow",
        "yadm",
        "chezmoi",
        "atuin",
        "zoxide",
        "fzf",
        "starship",
        "vim",
        "nvim",
        "zsh",
    ):
        binary(ws.home / "bin" / name)
    (ws.home / ".zshrc").symlink_to("../dotfiles/.zshrc")
    (ws.home / ".config/git").symlink_to("../private")

    found = discover(ws)

    assert {
        "Other chezmoi source",
        "Oh My Zsh",
        "Powerlevel10k",
        "Zinit",
        "Prezto",
        ".vimrc",
    } <= set(found.configuration)
    assert {".zshrc", ".config/git/config"} <= set(found.conflicts)
    assert choices(ws) == {"shell", "git", "vscode", "nvim"}


def test_scan_cannot_open_decoys_or_start_processes(ws, monkeypatch, capsys):
    for file in (
        ".zsh_history",
        ".bash_history",
        ".local/share/atuin/history.db",
        ".ssh/id_ed25519",
        ".gnupg/private",
        ".kube/config",
        ".aws/credentials",
        ".codex/auth.json",
        ".gitconfig",
        ".zshrc",
        "Developer/private/settings.json",
        VSCODE,
        PROFILE,
        str(DIRECTORY / "vscode.json"),
    ):
        write(ws.home / file, "sensitive decoy")
    for tool in (
        "brew",
        "code",
        "xcode-select",
        "docker",
        "kubectl",
        "chezmoi",
        "uv",
        "nvim",
        "asdf",
        "rustup",
        "terraform",
        "git",
    ):
        binary(ws.home / "bin" / tool)
    before = set(ws.home.rglob("*"))
    original = Path.open

    def guarded(path, *args, **kw):
        assert ws.home not in path.parents
        return original(path, *args, **kw)

    def forbidden(*args, **kw):
        pytest.fail("External operation")

    monkeypatch.setattr(Path, "open", guarded)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(os, "open", forbidden)
    args = ["--source", str(ws.root), "onboard", "--scan"]

    assert cli.main(args) == 0
    first = capsys.readouterr().out
    assert cli.main(args) == 0
    second = capsys.readouterr().out

    assert first == second and "Recommended components" in first
    assert "sensitive" not in first
    assert set(ws.home.rglob("*")) == before


def test_synthetic_rules(ws):
    found = replace(
        discover(ws),
        commands=("node", "npm", "uv", "python3", "ruby", "docker", "helm"),
        weak=("ruby", "python3"),
    )

    suggested = recommend(ws.components, found)

    assert {k for k, v in suggested.items() if v.selected} == {
        "shell",
        "containers",
        "web",
        "devops",
    }
    assert all(item.reason for item in suggested.values())


def test_jsonc_and_preservation(ws):
    data = b"""{ // comment
      "editor.fontSize": 20,
      "editor.lineHeight": 24,
      "editor.quickSuggestions": {"strings": "inline", "other": true,},
      "[python]": {"editor.tabSize": 2, "editor.formatOnSave":true,},
      "editor.defaultFormatter":"private.exec",
      "terminal.integrated.env.osx":{"TOKEN":"private"},
      "editor.fontFamily":"${env:TOKEN}",
      "unknown": "https://host/* */", /* comment */
    }"""
    original = {
        "editor.fontSize": 18,
        "editor.quickSuggestions": {"other": False},
        "x": [1, 2],
    }
    dest = write(ws.home / DIRECTORY / "vscode.json", json.dumps(original))
    local = Local.load(ws.home)

    pairs = tuple(differences(jsonc(data), {"editor.lineHeight": 24}, original))
    options = Options(pairs, (), ())
    changes = options.select(ws.home, local, set(options.labels[:-1]))

    assert len(pairs) == 3
    assert changes.desired.vscode is not None
    assert json.loads(changes.desired.vscode) == {
        **original,
        "editor.quickSuggestions": {"other": False, "strings": "inline"},
        "[python]": {"editor.tabSize": 2},
    }
    assert json.loads(dest.read_bytes()) == original


@pytest.mark.parametrize(
    "raw",
    [
        b"{,}",
        b"{",
        b"[]",
        b'{"a":1,"a":2}',
        b'{"a":NaN}',
        b'{"n":1/**/2}',
        b"{}/*",
        b'{"a":"oops}',
        b"\xff",
    ],
)
def test_corrupt_settings(raw):
    with pytest.raises(ValueError):
        jsonc(raw)


def test_no_interactive_installation_over_pipe(ws, monkeypatch, capsys):
    monkeypatch.setattr(cli.wizard, "interactive", lambda: False)
    monkeypatch.setattr(discovery, "discover", lambda _: pytest.fail("automatic scan"))

    status = cli.main(["--source", str(ws.root), "onboard"])

    assert status == 1 and "--scan" in capsys.readouterr().err
    assert not list(ws.home.iterdir())


def test_profile_index_excludes_old_and_builtin_extensions(ws):
    root = ws.home / ".vscode/extensions"
    for name in ("a.old", "b.live", "c.builtin", "d.obsolete"):
        (root / (name + "-1.0.0")).mkdir(parents=True)
    write(
        root / "extensions.json",
        json.dumps(
            [
                {"identifier": {"id": "B.Live"}},
                {"identifier": {"id": "d.obsolete"}},
                {"identifier": {"id": "c.builtin"}, "metadata": {"isBuiltin": True}},
            ]
        ),
    )
    write(root / ".obsolete", '{"d.obsolete-1.0.0":true}')

    result = discover(ws)

    assert result.extensions == {"b.live"}


def test_flutter_shim_is_not_an_sdk(ws, monkeypatch):
    path = binary(ws.home / "shims/flutter")
    monkeypatch.setenv("PATH", str(path.parent))

    result = discover(ws)

    assert result.weak == ("flutter",)
    assert choices(ws) == {"shell"}


def test_inventory_symlinks_cannot_read_private_files(ws, monkeypatch):
    secret = write(ws.home / ".private", '{"installed_on_request":true}')
    for path in (
        ".vscode/extensions/extensions.json",
        "brew/Cellar/fake/1/INSTALL_RECEIPT.json",
    ):
        target = ws.home / path
        target.parent.mkdir(parents=True)
        target.symlink_to(secret)
    monkeypatch.setattr(os, "open", lambda *_: pytest.fail("followed a link"))

    result = discover(ws)

    assert not result.requested


@pytest.mark.parametrize("mode", ["resume", "rollback", "damaged", "personal edit"])
def test_recover_partial_import(ws, tmp_path, monkeypatch, mode):
    from zbs import recovery, snapshots, wizard

    local = ws.home / DIRECTORY
    write(local / "packages.txt", "# keep").chmod(0o640)
    choices = Options((), ("demo.ext",), ("brew demo",))
    edits = choices.select(ws.home, Local.load(ws.home), set(choices.labels))
    stage = tmp_path / "stage"
    edits.stage(stage)
    before = snapshots.state(ws.home, edits.paths)
    after = snapshots.state(stage, edits.paths)
    ident = snapshots.backup(ws.home, before, "before install")
    recovery.stage(ws.home, ident, stage, after, {})
    recovery.apply_preferences(ws.home, edits.paths[:1], dict(before), after)
    monkeypatch.setattr(wizard, "confirm", lambda *_: True)
    allowed = recovery.allowed_paths(ws)

    if mode == "damaged":
        (snapshots.select(ws.home, ident) / DIRECTORY / "packages.txt").write_text(
            "corrupt"
        )
        with pytest.raises(ValueError, match="damaged"):
            recovery.finish(ws.home, allowed, "rollback")
    elif mode == "personal edit":
        write(local / "extensions.txt", "other.edit")
        with pytest.raises(ValueError, match="Personal change"):
            recovery.finish(ws.home, allowed, "resume")
        assert (local / "extensions.txt").read_text() == "other.edit"
    else:
        recovery.finish(ws.home, allowed, mode)
        assert snapshots.state(ws.home, edits.paths) == (
            after if mode == "resume" else before
        )

    assert recovery.pending(ws.home) == (mode in ("damaged", "personal edit"))


def test_xdg_yadm_and_personal_applications(ws, monkeypatch):
    data = ws.home / "custom data"
    monkeypatch.setenv("XDG_DATA_HOME", str(data))
    (data / "yadm/repo.git").mkdir(parents=True)
    (ws.home / "Applications/Visual Studio Code.app").mkdir(parents=True)

    found = discover(ws)

    assert "$XDG_DATA_HOME/yadm/repo.git" in found.configuration
    assert choices(ws) == {"shell", "vscode"}


def test_user_vscode_launcher_outside_path(ws):
    from zbs.software import code_cli

    launcher = binary(
        ws.home / "Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"
    )

    path = code_cli()

    assert path == str(launcher)
    assert not (ws.home / "executed").exists()


def test_shell_scan_entry_points(mac, mac_env):
    cmd, home, repo, _ = mac
    # Isolate the absolute macOS roots in this private copy of the entry point.
    main = repo / "src/zbs/__main__.py"
    main.write_text(
        """from pathlib import Path
from . import stacks, toolchains
stacks.APPLICATIONS = Path.home()/'test-apps'
stacks.LIBRARY = Path.home()/'test-library'
toolchains.DOTNET_SYSTEM = Path.home()/'test-dotnet'
"""
        + main.read_text()
    )
    tools = home.parent / "bin"
    import shutil

    (tools / "python3").symlink_to(shutil.which("python3"))
    mac_env.update(
        PATH=f"{tools}:/usr/bin:/bin", HOMEBREW_PREFIX=str(home / "fakebrew")
    )
    binary(tools / "chezmoi")
    binary(tools / "git")

    before = cmd("./install.sh", "onboard", "--scan")
    after = cmd(
        "zsh", "-dfc", "source ./dot_config/zsh/aliases.zsh; zbs onboard --scan"
    )

    assert "Recommended components" in before and before == after
    assert not (home / "executed").exists()
    assert not (home / "tools.log").exists()


@pytest.mark.parametrize("resume", [False, True])
def test_first_import_creates_private_parents(ws, tmp_path, monkeypatch, resume):
    from zbs import recovery, snapshots, wizard

    local = ws.home / DIRECTORY
    options = Options((), ("demo.extra",), ())
    edits = options.select(ws.home, Local.load(ws.home), set(options.labels))
    source = tmp_path / "staged"
    edits.stage(source)
    write(source / ".config/zbs/Brewfile", "# catalog")
    names = [".config/zbs/Brewfile", *edits.paths]
    before = snapshots.state(ws.home, names)
    after = snapshots.state(source, names)
    ident = snapshots.backup(ws.home, before, "before install")
    recovery.stage(ws.home, ident, source, after, {})
    monkeypatch.setattr(wizard, "confirm", lambda *_: True)
    old = os.umask(0o022)
    try:
        if resume:
            recovery.finish(ws.home, recovery.allowed_paths(ws), "resume")
        else:
            recovery.apply_preferences(ws.home, edits.paths, before, after)
    finally:
        os.umask(old)

    assert local.parent.stat().st_mode & 0o777 == 0o700
    assert local.stat().st_mode & 0o777 == 0o700
    assert (local / "extensions.txt").stat().st_mode & 0o777 == 0o600


def test_damaged_extension_index_cannot_confirm_stale_install(ws, capsys):
    from zbs.onboarding import report

    directory = ws.home / ".vscode/extensions"
    (directory / "golang.go-1.0.0").mkdir(parents=True)
    write(directory / "extensions.json", "{private-unreadable")

    found = discover(ws)
    report(found)
    screen = capsys.readouterr().out

    assert found.extension_error and not found.extensions
    assert "Cannot verify" in screen and "private-unreadable" not in screen
    with pytest.raises(ValueError, match="extension index"):
        discovery.extension_ids(ws.home)


@pytest.mark.parametrize("custom", ["source", "relative"])
def test_shell_scan_rejects_ambiguous_source(mac, mac_env, custom):
    cmd, home, repo, _ = mac
    if custom == "relative":
        mac_env["XDG_DATA_HOME"] = "../"
    else:
        write(home / ".config/chezmoi/chezmoi.toml", 'sourceDir = "/other"')
    binary(repo / "install.sh")

    result = cmd(
        "zsh",
        "-dfc",
        "source ./dot_config/zsh/aliases.zsh; zbs onboard --scan",
        success=False,
    )

    assert "trusted zbs checkout" in result
    assert not (home / "executed").exists()


def test_onboard_review_hides_existing_personal_software(ws, monkeypatch, capsys):
    from types import SimpleNamespace

    from zbs import onboarding, wizard
    from zbs.software import Software

    write(ws.home / DIRECTORY / "packages.txt", "brew personal-pkg")
    write(ws.home / DIRECTORY / "extensions.txt", "private.tool")
    plan = SimpleNamespace(
        before=(),
        after=(),
        groups=("shell", "vscode"),
        startup=(),
        local=Local.load(ws.home),
        preferences=SimpleNamespace(counts=(0, 0, 0), labels=()),
        software=Software(
            ('brew "personal-pkg"', 'brew "fzf"'),
            ("private.tool", "redhat.vscode-yaml"),
            (),
            (),
        ),
    )
    actions = iter(["review", "install"])
    monkeypatch.setattr(wizard, "action", lambda *args, **kw: next(actions))

    onboarding.confirm(plan)

    report = capsys.readouterr().out
    assert "fzf" in report and "redhat.vscode-yaml" in report
    assert "personal-pkg" not in report and "private.tool" not in report


def test_managed_sdk_recommendations_and_installation_agree(ws):
    root = ws.home / ".local/share/mise/installs"
    for path in (
        "ruby/3/bin/ruby",
        "java/21/bin/java",
        "java/21/bin/javac",
        "flutter/3/bin/flutter",
    ):
        binary(root / path)

    groups = choices(ws)
    skip = stacks.Tools(ws.home).exclusions(groups)

    assert {"ruby", "jvm", "flutter"} <= groups
    assert {"rbenv", "ruby-build", "openjdk@21", "flutter"} <= skip.keys()


def test_fvm_cache_avoids_another_sdk(ws, monkeypatch):
    cache = ws.home / "custom-cache"
    monkeypatch.setenv("FVM_CACHE_PATH", str(cache))
    binary(cache / "3/bin/flutter")

    groups = choices(ws)

    assert "flutter" in groups
    assert "flutter" in stacks.Tools(ws.home).exclusions(groups)


def test_manager_startup_consent_covers_discovered_sdks(ws):
    for path in (
        ".nvm/versions/node/v22/bin/node",
        ".pyenv/versions/v3/bin/python",
        ".rustup/toolchains/stable/bin/rustc",
    ):
        binary(ws.home / path)

    groups = choices(ws)

    assert {"web", "python", "rust"} <= set(stacks.Tools(ws.home).shell_tools(groups))


def test_requested_node_without_path_on_older_catalog(ws):
    write(
        ws.home / "brew/Cellar/node/22/INSTALL_RECEIPT.json",
        '{"installed_on_request":true}',
    )
    catalog = {key: ws.components[key] for key in ("shell", "web")}

    result = recommend(catalog, discover(ws))

    assert result["web"].selected
    assert result.keys() == catalog.keys()


def test_active_sdk_startup_consent(ws):
    for name in ("node", "npm", "go", "python3", "uv", "rustc", "cargo"):
        binary(ws.home / "bin" / name)

    groups = choices(ws)

    assert {"web", "python", "go", "rust"} <= set(
        stacks.Tools(ws.home).shell_tools(groups)
    )


@pytest.mark.parametrize("available", [True, False])
def test_welcome_points_to_usable_preview(monkeypatch, capsys, available):
    from zbs import onboarding

    monkeypatch.setattr(
        onboarding.shutil, "which", lambda name: name if available else None
    )
    monkeypatch.setattr(
        onboarding.wizard, "action", lambda title, options, default: default
    )

    assert onboarding.welcome() is available

    guidance = capsys.readouterr().out
    assert ("install chezmoi first" in guidance) == (not available)


@pytest.mark.parametrize(
    "folder", ["fvm/versions", ".local/share/mise/installs/flutter"]
)
@pytest.mark.parametrize("linked", [False, True])
def test_flutter_shim_does_not_hide_installed_sdk(ws, monkeypatch, folder, linked):
    shim = binary(ws.home / "shims/flutter")
    if linked:
        (ws.home / "bin").mkdir()
        (ws.home / "bin/flutter").symlink_to(shim)
    else:
        monkeypatch.setenv("PATH", str(shim.parent))
    sdk = binary(ws.home / folder / "3/bin/flutter")

    inventory = discover(ws)
    groups = choices(ws)

    assert "flutter" in inventory.weak
    assert "flutter" in groups
    assert stacks.Tools(ws.home).flutter == sdk
    assert "flutter" in stacks.Tools(ws.home).exclusions(groups)
    assert not (ws.home / "executed").exists()
