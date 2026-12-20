"""The deep checks use the real selection, stub processes and fake home paths."""

import json
from pathlib import Path
from unittest.mock import Mock

import pytest

import check_installation
import check_vscode
from zbs import audit, diagnostics, doctor
from zbs.components import check_exports, packages
from zbs.snapshots import PROFILE
from zbs.workspace import Workspace, git_environment


@pytest.fixture
def ws(tmp_path):
    return Workspace(Workspace.locate().root, tmp_path)


@pytest.mark.parametrize("marker", ["CODEX_SANDBOX", "APP_SANDBOX_CONTAINER_ID"])
def test_restricted_control_is_inconclusive(monkeypatch, marker):
    monkeypatch.setenv(marker, "restricted")
    probe = Mock(side_effect=AssertionError("No system probe permitted"))
    monkeypatch.setattr(audit, "execute", probe)

    results = [audit.control(*row) for row in audit.CONTROLS]

    assert all(row.status == "INCOMPLETE" for row in results)
    probe.assert_not_called()


def test_restricted_host_skips_font_fallback(ws, monkeypatch):
    monkeypatch.setenv("CODEX_SANDBOX", "seatbelt")
    monkeypatch.setattr(diagnostics, "homebrew", lambda *_: "OK")
    monkeypatch.setattr(diagnostics, "probe", Mock(side_effect=AssertionError))

    rows = list(diagnostics.checks(ws, ["shell"]))

    assert [(name, status) for name, status, _ in rows] == [
        ("Homebrew", "PASS"),
        ("CoreText", "INCOMPLETE"),
    ]


def test_selected_bundle_never_installs_other_packages(ws, monkeypatch):
    captured = {}

    def capture(*cmd, **kwargs):
        captured["args"] = cmd
        captured["file"] = Path(cmd[-1].split("=", 1)[1]).read_text()

    monkeypatch.setattr(diagnostics, "probe", capture)

    diagnostics.homebrew(ws, ["shell", "python"])

    assert captured["args"][:4] == ("brew", "bundle", "check", "--no-upgrade")
    assert 'brew "python"' in captured["file"]
    assert 'brew "rustup"' not in captured["file"]
    assert 'cask "visual-studio-code"' not in captured["file"]
    assert 'cask "iterm2"' in captured["file"]


def test_pins_distinguish_missing_and_changed(tmp_path, monkeypatch):
    root = tmp_path / "dot_config/nvim"
    root.mkdir(parents=True)
    lock = {name: {"commit": "a" * 40} for name in ["lazy.nvim", "missing"]}
    (root / "lazy-lock.json").write_text(json.dumps(lock))
    (tmp_path / "lazy/lazy.nvim/.git").mkdir(parents=True)
    monkeypatch.setattr(diagnostics, "probe", lambda *_: "b" * 40)

    with pytest.raises(ValueError) as error:
        diagnostics.plugins(Workspace(tmp_path, tmp_path), tmp_path)

    assert "Missing checkout: missing" in str(error.value)
    assert "Different commit: lazy.nvim" in str(error.value)


def test_deep_checks_continue_after_mason_failure(ws, monkeypatch):
    monkeypatch.setenv("PATH", str(ws.home / "bin"))
    monkeypatch.setattr(diagnostics, "restricted_host", lambda: False)
    monkeypatch.setattr(diagnostics, "homebrew", lambda *_: "OK")
    monkeypatch.setattr(diagnostics, "fonts", lambda *_: "OK")
    monkeypatch.setattr(diagnostics, "plugins", lambda *_: "OK")
    monkeypatch.setattr(
        diagnostics, "probe", Mock(side_effect=["2.7.0", "invalid", "3.19.4"])
    )

    results = {
        name: status for name, status, _ in diagnostics.checks(ws, ["shell", "nvim"])
    }

    assert results["stylua"] == results["lua-language-server"] == "PASS"
    assert results["shfmt"] == "REVIEW"
    assert "Rust" not in results


def test_conflicting_rust_compiler(monkeypatch):
    probe = Mock(side_effect=["stable (default)", "/toolchain/bin/rustc", "/other"])
    monkeypatch.setattr(diagnostics, "probe", probe)
    monkeypatch.setattr(diagnostics.shutil, "which", lambda _: "/bin/rustup")

    with pytest.raises(ValueError, match="different sysroot"):
        diagnostics.rust()

    assert probe.call_count == 3


def test_missing_rustup_proxy_is_reported(monkeypatch):
    probe = Mock(side_effect=AssertionError("No probe without rustup"))
    monkeypatch.setattr(diagnostics, "probe", probe)
    monkeypatch.setattr(diagnostics.shutil, "which", lambda _: None)

    with pytest.raises(ValueError, match="Missing rustup"):
        diagnostics.rust()

    probe.assert_not_called()


@pytest.mark.parametrize("standalone", [False, True])
def test_compose_supports_plugin_and_homebrew_binary(monkeypatch, standalone):
    responses = [ValueError("plugin missing"), "5.8.1"] if standalone else ["5.8.1"]
    probe = Mock(side_effect=responses)
    monkeypatch.setattr(diagnostics, "probe", probe)

    message = diagnostics.compose()

    prefix = ("docker-compose",) if standalone else ("docker", "compose")
    probe.assert_called_with(*prefix, "version", "--short", timeout=5)
    assert " ".join(prefix) in message


@pytest.mark.parametrize(
    "endpoint,status",
    [
        ("unix:///tmp/test.sock", "PASS"),
        ("unix:///tmp/stopped.sock", "REVIEW"),
        ("ssh://private", "INCOMPLETE"),
        ("tcp://private:2376", "INCOMPLETE"),
    ],
)
def test_engine_probe_only_targets_local_sockets(ws, monkeypatch, endpoint, status):
    monkeypatch.setattr(diagnostics, "homebrew", lambda *_: "OK")
    monkeypatch.setattr(diagnostics, "fonts", lambda *_: "OK")
    version = ValueError("private") if status == "REVIEW" else "29.0"
    probe = Mock(side_effect=["5.8", endpoint, version])
    monkeypatch.setattr(diagnostics, "probe", probe)

    rows = list(diagnostics.checks(ws, ["shell", "containers"]))

    assert rows[-2][:2] == ("Compose", "PASS")
    assert rows[-1][:2] == ("Docker engine", status)
    assert "private" not in str(rows)
    assert probe.call_args_list[1].args[:3] == ("docker", "context", "inspect")
    if status == "INCOMPLETE":
        assert probe.call_count == 2
    else:
        probe.assert_called_with(
            "docker",
            "--host",
            endpoint,
            "version",
            "--format",
            "{{.Server.Version}}",
            timeout=5,
        )


def test_missing_container_tools_do_not_leak_diagnostics(ws, monkeypatch):
    monkeypatch.setattr(diagnostics, "homebrew", lambda *_: "OK")
    monkeypatch.setattr(diagnostics, "fonts", lambda *_: "OK")
    monkeypatch.setattr(
        diagnostics, "probe", Mock(side_effect=FileNotFoundError("private"))
    )

    rows = list(diagnostics.checks(ws, ["shell", "containers"]))

    assert [r[1] for r in rows[-2:]] == ["REVIEW", "REVIEW"]
    assert "private" not in str(rows)


@pytest.mark.parametrize("profile", [None, "shell", "shell,containers"])
def test_doctor_requires_saved_container_selection(ws, monkeypatch, profile):
    if profile:
        target = ws.home / PROFILE
        target.parent.mkdir(parents=True)
        target.write_text(profile)
    monkeypatch.setattr(doctor, "problems", lambda *_: [])
    checks = Mock(return_value=[])
    monkeypatch.setattr(diagnostics, "checks", checks)

    status = doctor.doctor(ws, deep=True)

    assert status == 0
    assert ("containers" in checks.call_args.args[1]) == (profile == "shell,containers")


@pytest.mark.parametrize("deep", [False, True])
def test_doctor_exit_status_tracks_incomplete_checks(ws, monkeypatch, deep):
    monkeypatch.setattr(doctor, "problems", lambda *_: [])
    checks = Mock(return_value=[("CoreText", "INCOMPLETE", "unavailable")])
    monkeypatch.setattr(diagnostics, "checks", checks)

    code = doctor.doctor(ws, deep)

    assert code == int(deep)
    assert checks.call_count == int(deep)


def test_git_environment_keeps_transport_and_removes_context(monkeypatch):
    monkeypatch.setenv("GIT_SSH_COMMAND", "ssh -v")
    monkeypatch.setenv("GIT_DIR", "foreign")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.worktree")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "elsewhere")

    env = git_environment()

    assert env["GIT_SSH_COMMAND"] == "ssh -v"
    assert not {"GIT_DIR", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0"}.intersection(env)
    assert "GIT_DIR" in diagnostics.os.environ


def test_catalog_matches_both_exports(ws):
    check_exports(ws)

    assert all(package != "github" for _, package, *_ in packages(ws, ws.components))


@pytest.mark.parametrize(
    "field,value", [("packages", ['bad"']), ("casks", {"app": "/other/dir"})]
)
def test_catalog_rejects_unsafe_brew_declarations(ws, field, value):
    ws.components["shell"][field] = value

    with pytest.raises(ValueError, match="Invalid"):
        list(packages(ws, ["shell"]))


def test_editor_suite_refuses_personal_macs(tmp_path, monkeypatch):
    monkeypatch.delenv("RUNNER_ENVIRONMENT", raising=False)
    host = Mock(side_effect=AssertionError("Unexpected editor launch"))
    monkeypatch.setattr(check_vscode, "run_host", host)

    with pytest.raises(ValueError, match="GitHub-hosted"):
        check_vscode.check(tmp_path)

    host.assert_not_called()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("issue", [None, "missing-compose", "extra", "wrong-engine"])
def test_installation_accepts_only_the_expected_engine_warning(
    tmp_path, monkeypatch, issue
):
    basic = Mock()
    monkeypatch.setattr(check_installation, "run", basic)
    lines = [
        "  PASS       Compose             docker-compose is available.",
        "  REVIEW     Docker engine       Local Docker engine unavailable. Check your runtime and context.",
        "1 item(s) to review.",
    ]
    if issue == "missing-compose":
        lines.pop(0)
    elif issue == "extra":
        lines[-1] = "2 item(s) to review."
    elif issue == "wrong-engine":
        lines[1] = "  REVIEW Docker engine Cannot inspect the active Docker context."
    deep = Mock(return_value=Mock(returncode=1, stdout="\n".join(lines)))
    monkeypatch.setattr(check_installation.subprocess, "run", deep)

    if issue:
        with pytest.raises(RuntimeError, match="unavailable Docker engine"):
            check_installation.check_doctor(tmp_path)
    else:
        check_installation.check_doctor(tmp_path)

    basic.assert_called_once_with("zsh", "-lic", "zbs doctor", cwd=tmp_path)
    env = deep.call_args.kwargs["env"]
    assert env["DOCKER_CONTEXT"] == ""
    assert env["DOCKER_HOST"].startswith("unix:///tmp/zbs-check-")
