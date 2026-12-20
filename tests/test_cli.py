"""Check CLI contracts independently of external applications or live accounts."""

import subprocess

import pytest

from zbs import cli, doctor
from zbs.workspace import Workspace


@pytest.fixture
def ws(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return Workspace(Workspace.locate().root, tmp_path / "home")


def test_doctor_omits_unselected_tools(ws, monkeypatch):
    monkeypatch.setattr(doctor.shutil, "which", lambda _: None)

    messages = list(doctor.problems(ws, ["shell"]))

    assert "Missing brew" in messages
    assert "Missing nvim" not in messages
    assert "Missing gitleaks" not in messages
    assert not any("Git user" in m or "VS Code" in m for m in messages)


@pytest.mark.parametrize(
    "args",
    [
        ["audit", "--apply"],
        ["update", "--components", "go"],
        ["apply", "--select", "--components", "go"],
    ],
)
def test_reject_incompatible_options(args):
    parser = cli.parser()

    with pytest.raises(SystemExit) as exc:
        parser.parse_args(args)

    assert exc.value.code == 2


def test_unknown_source_returns_error(tmp_path, capsys):
    argv = ["--source", str(tmp_path), "plan"]

    status = cli.main(argv)

    assert status == 1
    assert "No zbs source" in capsys.readouterr().err


@pytest.mark.parametrize("argv", [[], ["menu"]])
def test_menu_without_terminal_prints_help(monkeypatch, tmp_path, capsys, argv):
    monkeypatch.setattr(cli.wizard, "interactive", lambda: False)

    status = cli.main(["--source", str(tmp_path), *argv])

    assert status == 0
    assert "zbs setup" in capsys.readouterr().out


def test_setup_uses_interactive_apply():
    parser = cli.parser()

    args = parser.parse_args(["setup", "--diff"])

    assert args == parser.parse_args(["apply", "--select", "--diff"])


def test_menu_keeps_explicit_source(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli.wizard, "interactive", lambda: True)
    monkeypatch.setattr(cli, "menu_command", lambda: ["setup"])

    status = cli.main(["--source", str(tmp_path)])

    assert status == 1
    assert "No zbs source" in capsys.readouterr().err


@pytest.mark.parametrize(
    "tty, opt_out, expected",
    [(True, False, True), (True, True, False), (False, False, False)],
)
def test_colors_obey_terminal_and_no_color(monkeypatch, tty, opt_out, expected):
    from zbs import terminal

    monkeypatch.setattr(terminal.sys.stdout, "isatty", lambda: tty)
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.delenv("NO_COLOR", raising=False)
    if opt_out:
        monkeypatch.setenv("NO_COLOR", "1")

    result = terminal.paint("zbs", "teal")

    assert ("\033[" in result) == expected
    assert "zbs" in result


def test_checkout_version_matches_project():
    from pathlib import Path

    import tomllib

    root = Path(__file__).resolve().parents[1]
    version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]

    result = subprocess.check_output([root / "install.sh", "--version"], text=True)

    assert result.strip() == f"zbs {version}"


def test_recovery_help_explains_interrupted_operations(capsys):
    parser = cli.parser()
    assert "interrupted operation" in " ".join(parser.format_help().split())
    with pytest.raises(SystemExit) as result:
        parser.parse_args(["recover", "--help"])

    assert result.value.code == 0
    help_text = " ".join(capsys.readouterr().out.split())
    assert "Finish the approved operation" in help_text
    assert "Keep current files" in help_text
