"""Exercise the palette picker and real chezmoi renders in disposable homes."""

import json
import sys

import pytest

from zbs import palette, terminal, theme
from zbs import snapshots as s
from zbs.local import theme_settings


def test_catalog_has_consistent_color_roles():
    for name in palette.NAMES:
        colors = palette.colors(name)
        assert len(colors) == len(palette.ROLES)
        assert all(len(bytes.fromhex(value)) == 3 for value in colors.values())


@pytest.mark.parametrize(
    "value",
    [
        b'{"zbs":"other"}',
        b'{"unknown":"latte"}',
        b'{"iterm":false}',
        b"[]",
        b'{"iterm":"latte","iterm":"mocha"}',
    ],
)
def test_invalid_choices_are_rejected(value):
    with pytest.raises(ValueError, match="theme.json"):
        theme_settings(value)


def test_colors_obey_no_color_and_reset(tmp_path, monkeypatch):
    target = tmp_path / theme.PREFERENCE
    target.parent.mkdir(parents=True)
    target.write_text('{"zbs": "latte"}')
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.delenv("NO_COLOR", raising=False)
    try:
        terminal.configure(tmp_path)
        assert "136;57;239" in terminal.paint("test", "mauve")
        assert "48;2;239;241;245" in theme.swatch("latte")
        monkeypatch.setenv("NO_COLOR", "1")
        assert "\033" not in theme.swatch("latte")
    finally:
        terminal.configure(tmp_path / "absent")


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS installer")
def test_theme_apply_exclude_preview_and_undo(mac):
    cmd, home, repo, _ = mac
    cmd("./install.sh", "apply", "--components", "shell,nvim,vscode", answer="y\n")
    targets = [n for n in palette.TARGETS.values() if n] + [theme.PREFERENCE]
    previous = s.state(home, targets)
    backup = s.last(home)
    profile = home / palette.TARGETS["iterm"]
    iterm = json.loads(profile.read_text())["Profiles"][0]

    output = cmd("./install.sh", "theme", "latte", "--preview")
    assert all(label in output for label in theme.APPS.values())
    cmd("./install.sh", "theme", "latte", answer="\n")
    assert s.state(home, targets) == previous and s.last(home) == backup
    cmd("./install.sh", "theme", "latte", "--exclude", "nvim", answer="y\n")

    after = json.loads(profile.read_text())["Profiles"][0]
    assert after["Background Color"] != iterm["Background Color"]
    for key in ("Guid", "Normal Font", "Keyboard Map"):
        assert after[key] == iterm[key]
    assert "Catppuccin Latte" in (home / palette.TARGETS["vscode"]).read_text()
    assert "#1e66f5" in (home / palette.TARGETS["starship"]).read_text()
    assert 'flavour = "mocha"' in (home / palette.TARGETS["nvim"]).read_text()
    assert cmd("./install.sh", "diff") == "In sync."
    assert cmd("git", "status", "--porcelain", cwd=repo) == ""
    assert (home / theme.PREFERENCE).stat().st_mode & 0o777 == 0o600
    cmd("./install.sh", "undo", answer="y\n")
    assert s.state(home, targets) == previous


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS installer")
def test_keep_personal_theme_and_modified_files(mac):
    cmd, home, _, _ = mac
    override = (home / theme.PREFERENCE).with_name("vscode.json")
    override.parent.mkdir(parents=True)
    override.write_text('{"workbench.colorTheme":"My personal theme"}')
    cmd("./install.sh", "apply", "--components", "shell,vscode", answer="y\n")
    starship = home / palette.TARGETS["starship"]
    starship.write_text("# personal edit")
    report = cmd("./install.sh", "theme", "frappe", answer="y\n")

    assert "Keep personal color theme" in report and "Keep local edits" in report
    assert "My personal theme" not in report
    assert starship.read_text() == "# personal edit"
    assert "My personal theme" in (home / palette.TARGETS["vscode"]).read_text()
    assert json.loads((home / theme.PREFERENCE).read_text()) == {
        "iterm": "frappe",
        "zbs": "frappe",
    }


def test_legacy_update_fingerprints_survive_until_a_theme_is_saved(tmp_path):
    from zbs.local import Local

    initial = Local.load(tmp_path)
    assert initial.fingerprints == ("absent",) * 5
    target = tmp_path / theme.PREFERENCE
    target.parent.mkdir(parents=True)
    target.write_text('{"iterm":"frappe"}')
    with pytest.raises(ValueError, match="Local configuration changed"):
        initial.verify(tmp_path)
    assert len(Local.load(tmp_path).fingerprints) == 6


def test_reject_replaced_theme_before_backup(tmp_path):
    from types import SimpleNamespace

    preference = tmp_path / theme.PREFERENCE
    preference.parent.mkdir(parents=True)
    proposed = SimpleNamespace(folder=tmp_path, local=SimpleNamespace(theme=b"{}"))
    other = tmp_path / "other"
    other.write_bytes(b"{}")
    other.chmod(0o644)
    preference.symlink_to(other)
    with pytest.raises(ValueError, match="preference changed"):
        theme.verified_preference(proposed)
    assert other.stat().st_mode & 0o777 == 0o644


def test_themed_starship_shares_only_the_boolean(tmp_path):
    from types import SimpleNamespace

    from zbs import sync
    from zbs.workspace import Workspace

    root = tmp_path / "repo"
    home = tmp_path / "home"
    rendered = tmp_path / "render"
    name = palette.TARGETS["starship"]
    base = root / palette.SOURCES[name]
    base.parent.mkdir(parents=True)
    original = 'add_newline = true\nstyle = "#89b4fa"\n'
    base.write_text(original)
    themed = palette.render("starship", "latte", original)
    for folder in (home, rendered):
        (folder / name).parent.mkdir(parents=True)
    (rendered / name).write_text(themed)
    (home / name).write_text(themed.replace("true", "false"))
    plan = SimpleNamespace(ws=Workspace(root, home), folder=rendered)

    patch = sync.extract(plan, [name], shared=True)

    assert patch == {palette.SOURCES[name]: original.replace("true", "false").encode()}


def test_theme_preview_lists_four_palettes_without_writing(
    tmp_path, monkeypatch, capsys
):
    from zbs import cli

    monkeypatch.setenv("HOME", str(tmp_path))
    assert cli.main(["theme", "--preview"]) == 0
    text = capsys.readouterr().out
    assert all(name in text for name in palette.NAMES.values())
    assert not list(tmp_path.iterdir())
