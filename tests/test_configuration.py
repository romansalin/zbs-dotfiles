"""Use real rendered homes and check for externally observable side effects."""

import json
import sys

import pytest

from zbs import snapshots as s
from zbs.configuration import VSCODE
from zbs.local import DIRECTORY

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS installation")


@pytest.fixture
def setup(mac):
    cmd, home, _, _ = mac
    cmd("./install.sh", "apply", "--components", "git,vscode", answer="y\n")
    return mac


def test_status_is_offline_and_scoped(setup):
    cmd, home, _, _ = setup
    tools = (home / "tools.log").read_bytes()
    clean = json.loads(cmd("./install.sh", "status", "--json"))
    (home / ".zshrc").unlink()
    (home / ".config/git/config").write_text("[user]\n name = private-string\n")

    report = cmd("./install.sh", "status", "--json")
    patch = cmd("./install.sh", "diff", "git")

    assert set(clean["components"]) == {"git", "shell", "vscode"}
    assert not any(
        row["missing"] or row["modified"] for row in clean["components"].values()
    )
    assert json.loads(report)["components"]["shell"]["missing"] == [".zshrc"]
    assert ".config/git/config" in patch and ".zshrc" not in patch
    assert "private-string" not in report + patch
    assert (home / "tools.log").read_bytes() == tools


def test_personal_delta_round_trip(setup):
    cmd, home, repo, _ = setup
    (home / DIRECTORY).mkdir()
    override = home / DIRECTORY / "vscode.json"
    override.write_text('{"editor.fontSize":19}')
    target = home / VSCODE
    data = json.loads(target.read_text())
    data["editor.fontSize"] = 19
    data["[python]"] = {"editor.formatOnSave": False}
    target.write_text(json.dumps(data))

    cmd("./install.sh", "sync", "vscode", answer="personal\ny\ny\n")

    assert json.loads(override.read_text()) == {
        "editor.fontSize": 19,
        "[python]": {"editor.formatOnSave": False},
    }
    assert json.loads(target.read_text()) == data
    assert not cmd("git", "status", "--porcelain", cwd=repo)
    assert cmd("./install.sh", "diff", "vscode") == "In sync."


@pytest.mark.parametrize("direction", ["apply", "shared", "personal", ""])
def test_alias_sync(setup, direction):
    cmd, home, repo, _ = setup
    source = repo / "dot_config/zsh/aliases.zsh"
    target = home / ".config/zsh/aliases.zsh"
    original = source.read_text()
    alias = "alias gss='git status -s'\n"
    target.write_text(original + alias)

    cmd("./install.sh", "sync", "shell", answer=direction + "\ny\ny\n")

    assert target.read_text() == (
        original if direction in ("apply", "personal") else original + alias
    )
    assert source.read_text() == (
        original + alias if direction == "shared" else original
    )
    assert len(s.backups(home)) == (2 if direction in ("apply", "personal") else 1)
    if direction == "personal":
        assert (home / DIRECTORY / "shell.zsh").read_text() == alias


@pytest.mark.parametrize(
    "name,line",
    [
        (VSCODE, '{"key":"private-string"}'),
        (".zshrc", "export TOKEN=private-string\n"),
        (".config/git/config", "[user]\n name = private-string\n"),
    ],
)
def test_never_import_private_or_generated_data(setup, name, line):
    cmd, home, _, _ = setup
    with (home / name).open("a") as file:
        file.write(line)

    report = cmd("./install.sh", "sync", answer="shared\ny\n", success=False)

    assert "private-string" not in report
    assert "manually" in report
    assert not cmd("git", "status", "--porcelain")


def test_edit_uses_visual_with_arguments(setup, mac_env):
    cmd, home, _, _ = setup
    editor = home / "editor"
    editor.write_text('#!/bin/sh\ntest "$1" = --wait && echo "# test" > "$2"\n')
    editor.chmod(0o700)
    mac_env.update(VISUAL=f"{editor} --wait", EDITOR="false")

    cmd("./install.sh", "edit", "shell", answer="personal\n")

    assert (home / DIRECTORY / "shell.zsh").read_text() == "# test\n"


def test_edit_shared_software_uses_catalog_only(setup, mac_env):
    cmd, home, repo, _ = setup
    editor = home / "editor"
    editor.write_text("""#!/bin/sh
sed -i '' 's/"chezmoi",/"chezmoi", "example-tool",/' "$1"
""")
    editor.chmod(0o700)
    mac_env["VISUAL"] = str(editor)
    (home / DIRECTORY).mkdir()
    (home / DIRECTORY / "packages.txt").write_text("brew private-package")
    log = (home / "tools.log").read_bytes()

    preview = cmd("./install.sh", "edit", "packages", answer="shared\ny\nn\n")

    shared = (repo / "dot_config/private_zbs/Brewfile").read_text()
    assert 'brew "example-tool"' in shared
    assert "private-package" not in shared + preview
    assert (home / "tools.log").read_bytes() == log


def test_edit_can_repair_broken_personal_file(setup, mac_env):
    cmd, home, _, _ = setup
    directory = home / DIRECTORY
    directory.mkdir()
    (directory / "vscode.json").write_text("{")
    editor = home / "editor"
    editor.write_text("""#!/bin/sh
echo '{"editor.fontSize":18}' > "$1"
""")
    editor.chmod(0o700)
    mac_env["VISUAL"] = str(editor)

    cmd("./install.sh", "edit", "vscode", answer="personal\ny\n")

    assert json.loads((home / VSCODE).read_text())["editor.fontSize"] == 18


def test_personal_sync_preserves_pending_keys_when_apply_declined(setup):
    cmd, home, _, _ = setup
    private = home / DIRECTORY / "vscode.json"
    private.parent.mkdir()
    pending = {
        "editor.fontFamily": "pending family",
        "files.exclude": {"pending": True},
    }
    private.write_text(json.dumps(pending))
    live = home / VSCODE
    data = json.loads(live.read_bytes())
    data["editor.fontSize"] = 19
    data.setdefault("files.exclude", {})["live"] = True
    live.write_text(json.dumps(data))

    preview = cmd("./install.sh", "sync", "vscode", answer="personal\ny\nn\n")

    assert json.loads(private.read_bytes()) == {
        "editor.fontFamily": "pending family",
        "editor.fontSize": 19,
        "files.exclude": {"pending": True, "live": True},
    }
    assert "pending family" not in preview
    assert json.loads(live.read_bytes()) == data


def test_personal_sync_rejects_same_key_conflict(setup):
    cmd, home, _, _ = setup
    private = home / DIRECTORY / "vscode.json"
    private.parent.mkdir()
    private.write_text('{"editor.fontSize":18}')
    live = home / VSCODE
    data = json.loads(live.read_bytes())
    data["editor.fontSize"] = 19
    live.write_text(json.dumps(data))

    preview = cmd(
        "./install.sh", "sync", "vscode", answer="personal\ny\ny\n", success=False
    )

    assert "Conflicting pending settings" in preview
    assert private.read_text() == '{"editor.fontSize":18}'
    assert json.loads(live.read_bytes()) == data
