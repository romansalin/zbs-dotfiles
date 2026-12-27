"""Use a disposable Zsh startup tree and never launch personal shell files."""

import os
import shutil
from unittest.mock import Mock

import pytest

from zbs import bench, cli, snapshots
from zbs.workspace import Workspace


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setattr(
        os,
        "environ",
        {"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "TERM": "xterm-256color"},
    )
    return Workspace(Workspace.locate().root, tmp_path)


def test_measure_ready_with_phase_markers_and_existing_hook(ws, capsys):
    home = ws.home
    shutil.copytree(ws.root / "dot_config/zsh", home / ".config/zsh")
    shutil.copyfile(ws.root / "dot_zshrc", home / ".zshrc")
    (home / ".zshenv").write_text("print private-startup-text\n")
    (home / ".zlogin").write_text(
        'existing() { print hooked > "$HOME/hook"; }\nzle -N zle-line-init existing\n'
    )

    result = bench.shell(home, timeout=8)

    assert result["ready"] >= result["completion"] >= 0
    assert set(result) == set(bench.LABELS) - {"cli"}
    assert (home / "hook").read_text().strip() == "hooked"
    assert "private" not in capsys.readouterr().out


def test_first_sample_excluded_and_baseline_optional(ws, monkeypatch, capsys):
    times = iter((900, 20, 30, 40, 500, 25))
    monkeypatch.setattr(bench, "sample", lambda ws: {"ready": next(times), "cli": 12})

    assert cli.main(["bench", "--runs", "3"]) == 0
    state = ws.home / bench.STATE
    assert snapshots.read_json(state) == {"ready": 30, "cli": 12}
    assert state.stat().st_mode & 0o777 == 0o600
    assert cli.main(["bench", "--runs", "1", "--no-save"]) == 0
    assert snapshots.read_json(state)["ready"] == 30
    assert "-5.0 ms" in capsys.readouterr().out


def test_incomplete_startup_never_replaces_baseline(ws):
    (ws.home / ".zshrc").write_text("exit 1\n")
    with pytest.raises(ValueError, match="exited"):
        bench.shell(ws.home, timeout=3)
    assert not (ws.home / bench.STATE).exists()


def test_early_exit_during_group_cleanup(ws, monkeypatch):
    (ws.home / ".zshrc").write_text("exit 1\n")
    kill_group = Mock(side_effect=PermissionError)
    monkeypatch.setattr(os, "killpg", kill_group)
    # Model a shell which closes its timing pipe just before poll sees exit.
    monkeypatch.setattr(bench.subprocess.Popen, "poll", lambda self: None)
    with pytest.raises(ValueError, match="exited"):
        bench.shell(ws.home, timeout=3)
    kill_group.assert_called_once()


def test_group_cleanup_falls_back_to_live_child(monkeypatch):
    proc = Mock(pid=123)
    proc.poll.return_value = None
    proc.wait.side_effect = [bench.subprocess.TimeoutExpired("zsh", 0.5), 0]
    monkeypatch.setattr(os, "killpg", Mock(side_effect=PermissionError))
    bench._reap_shell(proc)
    proc.kill.assert_called_once_with()
    assert proc.wait.call_count == 2
    proc.wait.assert_called_with(timeout=1)


def test_no_prompt_timeout(ws):
    (ws.home / ".zshrc").write_text("read -r answer\n")
    with pytest.raises(ValueError, match="first input line"):
        bench.shell(ws.home, timeout=0.25)


@pytest.mark.parametrize("name", [".local", bench.STATE])
def test_refuse_linked_state(ws, name):
    dest = ws.home / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.symlink_to("missing")
    with pytest.raises(ValueError, match="Unsafe"):
        bench.run(ws, 1, True)


@pytest.mark.parametrize("runs", ["0", "21", "x"])
def test_validate_repeat_count(runs):
    with pytest.raises(SystemExit):
        cli.parser().parse_args(["bench", "--runs", runs])


def test_cleanup_if_pipe_allocation_fails(ws, monkeypatch):
    pair = os.openpty()
    monkeypatch.setattr(os, "openpty", lambda: pair)

    def fail():
        raise OSError("no pipe")

    monkeypatch.setattr(os, "pipe", fail)

    with pytest.raises(OSError, match="no pipe"):
        bench.shell(ws.home)
    for fd in pair:
        with pytest.raises(OSError):
            os.fstat(fd)


def test_stalled_shell_group_is_terminated(ws, monkeypatch):
    (ws.home / ".zshrc").write_text("sleep 30\n")
    signals = []
    kill = os.killpg

    def record(group, sig):
        signals.append(sig)
        kill(group, sig)

    monkeypatch.setattr(os, "killpg", record)
    with pytest.raises(ValueError, match="first input line"):
        bench.shell(ws.home, timeout=0.3)
    assert bench.signal.SIGKILL in signals
