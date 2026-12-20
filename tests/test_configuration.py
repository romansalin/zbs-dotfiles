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


@pytest.mark.parametrize("step", ["repeat", "undo", "reinstall", "legacy"])
def test_sync_tracks_verified_editor_baseline(setup, step):
    cmd, home, _, _ = setup
    path = home / VSCODE
    local = home / DIRECTORY / "vscode.json"
    if step == "repeat":
        prefs = json.loads(path.read_bytes())
        prefs["editor.fontSize"] = 17
        path.write_text(json.dumps(prefs, indent=2, ensure_ascii=False) + "\n")
        cmd("./install.sh", "sync", "vscode", answer="personal\ny\n")
    elif step == "undo":
        (home / ".zshrc").write_text("# changed\n")
        cmd("./install.sh", "sync", "shell", answer="apply\ny\n")
        cmd("./install.sh", "undo", answer="y\n")
    else:
        record = s.last(home)
        record.pop("applied")
        s.atomic_json(home / s.LAST, record)
        if step == "reinstall":
            cmd("./install.sh", "apply", answer="y\n")
    previous = s.last(home)
    data = json.loads(path.read_bytes())
    data["editor.fontSize"] = 18
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")

    cmd("./install.sh", "sync", "vscode", answer="personal\ny\ny\n")

    assert json.loads(local.read_bytes())["editor.fontSize"] == 18
    assert s.last(home)["applied"][VSCODE] == s.fingerprint(path)
    assert s.last(home)["backup"] == previous["backup"]
    assert s.last(home)["files"] == previous["files"]
    if step == "undo":
        assert (home / ".zshrc").read_text() == "# changed\n"
        assert not cmd("chezmoi", "diff", path)
    else:
        assert not cmd("chezmoi", "diff", "--include=files,symlinks")


@pytest.mark.parametrize("file", ["config", "aliases.gitconfig"])
@pytest.mark.parametrize(
    "entry",
    [
        "[include]\n path = company.gitconfig",
        "[user]\n name = Private",
        "[core]\n excludesFile = mine",
    ],
)
def test_protected_git_sections_stay_in_place(setup, file, entry):
    cmd, home, _, _ = setup
    target = home / ".config/git" / file
    with target.open("a") as stream:
        stream.write(entry + "\n")
    before = target.read_bytes()

    result = cmd(
        "./install.sh", "sync", "git", answer="personal\ny\ny\n", success=False
    )

    assert "Git" in result and "Private" not in result
    assert target.read_bytes() == before
    assert not (home / DIRECTORY / "git.config").exists()


def test_comment_is_not_an_active_personal_alias(setup):
    cmd, home, _, _ = setup
    local = home / DIRECTORY / "shell.zsh"
    local.parent.mkdir()
    alias = "alias xx='git status'\n"
    local.write_text("# " + alias)
    target = home / ".config/zsh/aliases.zsh"
    original = target.read_text()
    target.write_text(original + alias)

    cmd("./install.sh", "sync", "shell", answer="personal\ny\ny\n")

    assert local.read_text().splitlines()[-1] == alias.strip()
    assert target.read_text() == original


def test_save_personal_git_alias(setup):
    cmd, home, _, _ = setup
    target = home / ".config/git/config"
    original = target.read_bytes()
    addition = "[alias]\n    mine = status\n"
    with target.open("a") as stream:
        stream.write(addition)

    cmd("./install.sh", "sync", "git", answer="personal\ny\ny\n")

    assert (home / DIRECTORY / "git.config").read_text() == addition
    assert cmd("git", "config", "--get", "alias.mine") == "status"
    assert target.read_bytes() == original


def test_partial_restore_preserves_later_component_originals(mac):
    cmd, home, _, _ = mac
    cmd("./install.sh", "apply", "--components", "shell", answer="y\n")
    shell = home / ".zshrc"
    shell.write_text("# earlier local edit\n")
    cmd("./install.sh", "sync", "shell", answer="apply\ny\n")
    partial = s.last(home)["backup"]
    init = home / ".config/nvim/init.lua"
    init.parent.mkdir(parents=True)
    init.write_text("-- before setup\n")
    init.chmod(0o600)
    original = s.fingerprint(init)
    cmd("./install.sh", "apply", "--components", "nvim", answer="y\n")
    origins = s.last(home)["origins"]
    active = s.state(home, [s.PROFILE, ".config/nvim/init.lua"])

    cmd("./install.sh", "restore", partial, answer="y\n")

    assert shell.read_text() == "# earlier local edit\n"
    assert s.state(home, active) == active
    assert s.last(home)["origins"] == origins
    cmd(
        "./install.sh",
        "apply",
        "--components",
        "shell",
        "--restore-removed",
        "nvim",
        answer="y\ny\n",
    )
    assert s.fingerprint(init) == original


def test_reapply_without_history_establishes_baseline_without_undo(setup):
    cmd, home, _, _ = setup
    (home / s.BASE).rename(home.parent / "old-backups")
    path = home / VSCODE
    previous = s.fingerprint(path)

    cmd("./install.sh", "apply", answer="y\n")

    assert "No completed operation" in cmd("./install.sh", "undo", success=False)
    assert s.last(home)["applied"][VSCODE] == previous
    data = json.loads(path.read_bytes())
    data["editor.fontSize"] = 23
    path.write_text(json.dumps(data))
    cmd("./install.sh", "sync", "vscode", answer="personal\ny\ny\n")
    assert json.loads((home / DIRECTORY / "vscode.json").read_bytes()) == {
        "editor.fontSize": 23
    }
    assert not cmd("chezmoi", "diff", path)


@pytest.mark.parametrize("action", ["apply", "sync", "update"])
def test_git_aliases_with_personal_identity_are_not_replaced(setup, action):
    cmd, home, _, remote = setup
    name = ".config/git/aliases.gitconfig"
    path = home / name
    path.write_text("[user]\n email = keep@example.invalid\n")
    assert (
        cmd("git", "config", "--includes", "user.email", cwd=home)
        == "keep@example.invalid"
    )
    head = cmd("git", "rev-parse", "HEAD")
    before = s.state(home, [name, s.PROFILE, s.LAST])
    if action == "update":
        (remote / "dot_config/git/aliases.gitconfig").write_text(
            "[alias]\n example = status\n"
        )
        cmd("git", "commit", "-qam", "change aliases", cwd=remote)
    answers = {"apply": "y\n", "sync": "apply\ny\n", "update": "y\nincoming\ny\n"}
    args = [action, "git"] if action == "sync" else [action]

    result = cmd("./install.sh", *args, answer=answers[action], success=False)

    assert "Preserve personal Git settings" in result
    assert "keep@example.invalid" not in result
    assert cmd("git", "rev-parse", "HEAD") == head
    assert s.state(home, before) == before
