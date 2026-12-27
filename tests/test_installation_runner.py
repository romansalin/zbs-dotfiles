"""Exercise the manual workflow's fixtures without running the installer."""

import os
import subprocess
from unittest.mock import Mock

import pytest

import check_installation as runner
from zbs import local, snapshots
from zbs.components import GIT_IGNORE, VSCODE


@pytest.fixture
def hosted_macos(monkeypatch):
    monkeypatch.setattr(runner.sys, "platform", "darwin")
    monkeypatch.setattr(runner.platform, "machine", lambda: "arm64")
    required = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "ZBS_RUNNER": "github-hosted",
        "RUNNER_ENVIRONMENT": "github-hosted",
    }
    for name, value in required.items():
        monkeypatch.setenv(name, value)
    return required


def test_only_manual_hosted_macos_runs(monkeypatch, hosted_macos):
    runner.require_host()
    for name in hosted_macos:
        with monkeypatch.context() as m:
            m.delenv(name)
            with pytest.raises(RuntimeError, match="GitHub-hosted"):
                runner.require_host()


def test_intel_cannot_opt_into_full_installation(monkeypatch, hosted_macos):
    monkeypatch.setattr(runner.platform, "machine", lambda: "x86_64")
    monkeypatch.setenv("EXPECTED_ARCH", "x86_64")
    with pytest.raises(RuntimeError, match="Apple silicon"):
        runner.require_host()


def test_seed_only_missing_files(tmp_path):
    (tmp_path / ".zshrc").write_text("# previous setup\n")
    (tmp_path / VSCODE).parent.mkdir(parents=True)
    (tmp_path / VSCODE).symlink_to("missing")
    before = snapshots.state(tmp_path, [".zshrc", VSCODE])

    added = runner.seed_settings(tmp_path)

    assert added.isdisjoint(before)
    assert snapshots.state(tmp_path, before) == before
    assert (tmp_path / GIT_IGNORE).stat().st_mode & 0o777 == 0o600
    assert os.readlink(tmp_path / runner.SKILL_LINK) == "previous-skill"
    assert not runner.seed_settings(tmp_path)


def test_seed_rejects_linked_parent(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (tmp_path / ".config").symlink_to(other)
    with pytest.raises(ValueError, match="Unsafe parent"):
        runner.seed_settings(tmp_path)
    assert not list(other.iterdir())


@pytest.mark.parametrize("existing", [False, True])
def test_active_preferences_preserve_git_author(tmp_path, monkeypatch, existing):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / ".config"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    gitconfig = tmp_path / ".gitconfig"
    if existing:
        gitconfig.write_text("[user]\n name = Existing\n email = me@example.invalid\n")
        gitconfig.chmod(0o600)
    before = snapshots.fingerprint(gitconfig)
    added = runner.seed_settings(tmp_path)
    author = runner.expected_author(tmp_path)
    assert author == (
        {"user.name": "Existing", "user.email": "me@example.invalid"}
        if existing
        else runner.AUTHOR
    )
    # Reproduce the managed Git include and render only the editor preferences.
    (tmp_path / ".config/git/config").write_text(
        "[include]\n path = ~/.config/zbs/local/git.config\n"
    )
    settings = tmp_path / VSCODE
    settings.write_text(local.render_settings(tmp_path, '{"editor.fontSize": 14}'))
    shell = Mock()
    monkeypatch.setattr(runner, "run", shell)
    runner.check_preferences(tmp_path, added, author)
    shell.assert_called_once()
    assert snapshots.fingerprint(gitconfig) == before

    settings.write_text('{"editor.fontSize": 14}')
    with pytest.raises(RuntimeError, match="VS Code"):
        runner.check_preferences(tmp_path, added, author)


@pytest.mark.parametrize("stage", ["backup", "pending", "complete", "restore-fails"])
def test_failed_apply_only_restores_completed_files(
    tmp_path, monkeypatch, hosted_macos, stage, capsys
):
    before = {snapshots.PROFILE: None}
    profile = tmp_path / snapshots.PROFILE
    profile.parent.mkdir(parents=True)
    ident = snapshots.backup(tmp_path, before, "before install")
    failure = subprocess.CalledProcessError(17, "./install.sh")
    commands = []

    def simulate(script, action, *args, **kwargs):
        commands.append((action, *args))
        if action == "--apply":
            if stage != "backup":
                profile.write_text("shell\n")
                snapshots.record(tmp_path, ident, snapshots.state(tmp_path, before), {})
            if stage == "pending":
                (tmp_path / snapshots.PENDING).mkdir()
            raise failure
        if action == "--restore":
            if stage == "restore-fails":
                raise RuntimeError("restore interrupted")
            profile.write_text(snapshots.INACTIVE)

    monkeypatch.setattr(runner, "run", simulate)
    managed = Mock(return_value="")
    monkeypatch.setattr(runner, "output", managed)
    with pytest.raises(subprocess.CalledProcessError) as err:
        with runner.installation(tmp_path, before, ("--components", "all")):
            pytest.fail("Unexpected successful installation")

    assert err.value is failure
    expected: list[tuple[str, ...]] = [("--apply", "--components", "all")]
    if stage in {"complete", "restore-fails"}:
        expected.extend([("--backups", "--verify"), ("--restore", ident)])
    assert commands == expected
    if stage == "complete":
        managed.assert_called_once_with("chezmoi", "managed")
    if stage == "restore-fails":
        assert "restore interrupted" in capsys.readouterr().err
