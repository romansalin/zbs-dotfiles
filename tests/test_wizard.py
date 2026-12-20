"""Keyboard navigation and confirmation without touching the host terminal."""

import os
from contextlib import nullcontext

import pytest

from zbs import cli, wizard


@pytest.fixture
def components():
    return {name: {"label": name.upper()} for name in ("shell", "git", "vscode")}


@pytest.mark.parametrize(
    "events, expected",
    [
        (["enter"], ["keys"]),
        (["down", "enter"], ["insights"]),
        (["j", "j", "enter"], ["doctor"]),
        (["j", "j", "j", "enter"], ["update"]),
        (["up", "up", "enter", "enter"], ["audit", "--secrets"]),
        (["k", "k", "enter", "j", "enter"], ["audit"]),
        (["k", "enter", "enter"], ["backups", "--verify"]),
        (["k", "enter", "cancel", "k", "enter", "enter"], ["audit", "--secrets"]),
    ],
)
def test_menu_shortcuts(monkeypatch, events, expected, capsys):
    keys = iter(events)
    monkeypatch.setattr(wizard, "keyboard", lambda **_: nullcontext(0))
    monkeypatch.setattr(wizard, "key", lambda _: next(keys))
    monkeypatch.setattr(
        wizard.shutil, "get_terminal_size", lambda: os.terminal_size((80, 24))
    )

    command = cli.menu_command()

    assert command == expected
    assert "zbs " + " ".join(expected) in capsys.readouterr().out


def test_small_menu_does_not_accept_hidden_choice(monkeypatch):
    keys = iter(["enter", "q"])
    monkeypatch.setattr(wizard, "keyboard", lambda **_: nullcontext(0))
    monkeypatch.setattr(wizard, "key", lambda _: next(keys))
    monkeypatch.setattr(
        wizard.shutil, "get_terminal_size", lambda: os.terminal_size((40, 8))
    )

    with pytest.raises(wizard.Cancelled):
        cli.menu_command()


@pytest.mark.parametrize(
    "events, expected",
    [
        (["a"], ["shell", "git", "vscode"]),
        (["m"], ["shell"]),
        (["up", " "], ["shell", "git"]),
        ([" ", "down", " "], ["shell", "vscode"]),
        (["k", "k", " "], ["shell", "git", "vscode"]),
    ],
)
def test_selection(monkeypatch, components, events, expected):
    keys = iter([*events, "enter"])
    monkeypatch.setattr(wizard, "keyboard", lambda **_: nullcontext(0))
    monkeypatch.setattr(wizard, "key", lambda _: next(keys))
    monkeypatch.setattr(
        wizard.shutil, "get_terminal_size", lambda: os.terminal_size((80, 24))
    )

    chosen = wizard.choose(components, ["shell", "git"])

    assert chosen == expected


@pytest.mark.parametrize(
    "events, expected",
    [
        (["enter"], False),
        (["right", "cancel"], False),
        (["right", "left", "enter"], False),
        (["right", "enter"], True),
    ],
)
def test_explicit_confirmation(monkeypatch, events, expected):
    keys = iter(events)
    monkeypatch.setattr(wizard, "keyboard", lambda: nullcontext(0))
    monkeypatch.setattr(wizard, "key", lambda _: next(keys))

    decision = wizard.approve()

    assert decision is expected


def test_small_terminal(components):
    menu = wizard.Menu(list(components), {"shell"})

    text = wizard.screen(menu, components, os.terminal_size((38, 10)))

    assert "Esc" in text
    assert "Enter Preview" not in text


@pytest.mark.parametrize(
    "events, expected",
    [(["enter"], "keep"), (["down", "enter"], "restore"), (["cancel"], None)],
)
def test_remove_component_menu(monkeypatch, events, expected):
    options = [("keep", "Keep settings"), ("restore", "Restore originals")]
    keys = iter(events)
    monkeypatch.setattr(wizard, "interactive", lambda: True)
    monkeypatch.setattr(wizard, "keyboard", lambda: nullcontext(0))
    monkeypatch.setattr(wizard, "key", lambda _: next(keys))

    if expected is None:
        with pytest.raises(wizard.Cancelled):
            wizard.action("Remove Git", options, default="keep")
    else:
        decision = wizard.action("Remove Git", options, default="keep")

        assert decision == expected
