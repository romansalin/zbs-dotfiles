"""Exercise release transitions against a local upstream and real chezmoi."""

import json
import shutil
import sys

import pytest

from zbs import snapshots as s
from zbs import transaction
from zbs.revisions import release_version, semver
from zbs.workspace import Workspace

macos = pytest.mark.skipif(sys.platform != "darwin", reason="macOS installation")


@pytest.mark.parametrize(
    "tag",
    [
        "v1.0.0-beta",
        "v2.1.1-rc.1+test",
        "01.0.1",
        "v1.2",
        "release1.2.3",
        "1.2.3+",
        "1.0.0+bad..id",
    ],
)
def test_skip_non_release(tag):
    assert semver(tag) is None


def test_release_sort_order():
    tags = ["v1.10.0", "v1.2.10", "1.2.9", "v1.2.10+build.2"]

    ordered = sorted(tags, key=release_version)

    assert ordered == ["1.2.9", "v1.2.10", "v1.2.10+build.2", "v1.10.0"]


def commit(mac, message="new"):
    cmd, _, _, remote = mac
    cmd("git", "add", ".", cwd=remote)
    cmd("git", "commit", "--allow-empty", "-qm", message, cwd=remote)
    return cmd("git", "rev-parse", "HEAD", cwd=remote)


@pytest.fixture
def installed(mac):
    if sys.platform != "darwin":
        pytest.skip("macOS installation")
    cmd, _, _, _ = mac
    cmd("./install.sh", "apply", "--components", "shell", answer="y\n")
    return mac


@pytest.fixture
def incoming(installed):
    _, _, _, remote = installed
    with (remote / "dot_zshrc").open("a") as file:
        file.write("# incoming\n")
    commit(installed)
    return installed


def test_channels_and_rollback(incoming):
    cmd, home, _, remote = incoming
    original = cmd("git", "rev-parse", "HEAD")
    cmd("git", "tag", "v1.2.0", cwd=remote)
    release = commit(incoming)
    cmd("git", "tag", "-am", "release", "v1.10.0", cwd=remote)
    tip = commit(incoming)
    cmd("git", "tag", "v2.0.0-rc.1", cwd=remote)

    cmd("./install.sh", "update", "--channel", "stable", answer="y\ny\n")

    assert cmd("git", "rev-parse", "HEAD") == release
    assert "up to date" in cmd("./install.sh", "update", "--check")
    assert transaction.channel(home) == "stable"
    assert tip in cmd("./install.sh", "update", "--channel", "main", "--check")
    assert transaction.channel(home) == "stable"
    cmd("./install.sh", "update", "--rollback", answer="y\n")
    assert cmd("git", "rev-parse", "HEAD") == original
    assert transaction.channel(home) is None
    assert "No update" in cmd("./install.sh", "update", "--rollback")


def test_no_tag_or_older_tag(incoming):
    cmd, _, _, remote = incoming
    original = cmd("git", "rev-parse", "HEAD")
    error = cmd("./install.sh", "update", "--channel", "stable", success=False)
    cmd("git", "tag", "1.0.0", original, cwd=remote)
    cmd("./install.sh", "update", "--channel", "main", answer="y\ny\n")
    head = cmd("git", "rev-parse", "HEAD")

    result = cmd("./install.sh", "update", "--check", "--channel", "stable")

    assert "No stable" in error
    assert "newer" in result
    assert cmd("git", "rev-parse", "HEAD") == head != original


@pytest.mark.parametrize(
    "answer,expected",
    [
        ("keep", "# local"),
        ("review\nincoming", "# remote"),
        ("manual", "# local"),
        ("", "# local"),
    ],
)
def test_conflict_resolution(installed, answer, expected):
    cmd, home, _, remote = installed
    old = cmd("git", "rev-parse", "HEAD")
    (home / ".zshrc").write_text("# local\n")
    (remote / "dot_zshrc").write_text("# remote\n")
    tip = commit(installed)

    report = cmd("./install.sh", "update", answer=f"y\n{answer}\ny\n")

    assert "1 conflicts" in report
    assert (home / ".zshrc").read_text().strip() == expected
    assert cmd("git", "rev-parse", "HEAD") == (old if answer in ("manual", "") else tip)


def test_independent_and_local_only_changes(incoming):
    cmd, home, _, _ = incoming
    rc = home / ".zshrc"
    rc.write_text("# local\n" + rc.read_text())
    (home / ".zprofile").unlink()

    report = cmd("./install.sh", "update", answer="y\ny\n")

    assert "independent" in report and "local only" in report
    assert rc.read_text().startswith("# local") and rc.read_text().endswith(
        "# incoming\n"
    )
    assert not (home / ".zprofile").exists()


@macos
@pytest.mark.parametrize("skip", [True, False])
def test_migrate_selection_paths_and_rollback(mac, skip):
    cmd, home, repo, remote = mac
    cmd("./install.sh", "apply", "--components", "git,security", answer="y\n")
    (home / s.PROFILE).chmod(0o600)
    catalog = remote / "scripts/components.json"
    steps = remote / "scripts/migrations.json"
    groups = json.loads(catalog.read_text())
    groups["tools"] = groups.pop("security")
    groups["optional"] = {"label": "New component", "paths": [".optional"]}
    catalog.write_text(json.dumps(groups))
    history = [{"version": 1, "rename": {"security": "tools"}}]
    steps.write_text(json.dumps({"format": 1, "steps": history}))
    managed = remote / "scripts/managed.txt"
    managed.write_text(managed.read_text() + ".optional\n")
    (remote / "dot_optional").write_text("optional\n")
    commit(mac)
    if not skip:
        cmd("./install.sh", "update", answer="y\ny\n")
        assert "tools" in (home / s.PROFILE).read_text()
    before = s.state(home, Workspace(repo, home).paths + [s.PROFILE])
    previous = s.last(home)
    head = cmd("git", "rev-parse", "HEAD")
    history.append(
        {
            "version": 2,
            "rename": {"tools": "suite"},
            "remove": ["git"],
            "move": {".zprofile": ".newprofile"},
        }
    )
    groups["suite"] = groups.pop("tools")
    del groups["git"]
    catalog.write_text(json.dumps(groups))
    steps.write_text(json.dumps({"format": 1, "steps": history}))
    (remote / "dot_zprofile").rename(remote / "dot_newprofile")
    managed.write_text(managed.read_text().replace(".zprofile", ".newprofile"))
    commit(mac)

    cmd("./install.sh", "update", answer="y\ny\n")

    assert (home / s.PROFILE).read_text().strip() == "shell,suite"
    assert (home / s.PROFILE).stat().st_mode & 0o777 == 0o600
    assert (home / ".newprofile").read_bytes() == (home / ".zprofile").read_bytes()
    assert (home / ".config/git/config").exists() and not (home / ".optional").exists()
    cmd("./install.sh", "update", "--rollback", answer="y\n")
    assert cmd("git", "rev-parse", "HEAD") == head
    assert s.state(home, before) == before and s.last(home) == previous
    assert not (home / ".newprofile").exists()


def test_check_never_executes_new_templates(installed):
    cmd, home, _, remote = installed
    marker = home / "executed"
    (remote / "dot_zshrc").rename(remote / "dot_zshrc.tmpl")
    (remote / "dot_zshrc.tmpl").write_text(
        '{{ output "touch" "' + str(marker) + '" }}\n'
    )
    (remote / "scripts/migrations.json").write_text("invalid")
    tip = commit(installed)

    report = cmd("./install.sh", "update", "--check", answer="y\ny\n")

    assert tip in report and not marker.exists()
    assert cmd("git", "rev-parse", "HEAD") != tip


@pytest.mark.parametrize("change", ["target", "source", "backup"])
def test_rollback_refuses_later_changes_or_damage(incoming, change):
    cmd, home, repo, _ = incoming
    cmd("./install.sh", "update", answer="y\ny\n")
    head = cmd("git", "rev-parse", "HEAD")
    folder = s.select(home, s.last(home)["backup"])
    assert folder is not None
    path = {
        "target": home / ".zshrc",
        "source": repo / "dot_zshrc",
        "backup": folder / ".zshrc",
    }[change]
    path.write_text("# private-edit\n")

    report = cmd("./install.sh", "update", "--rollback", answer="y\n", success=False)

    assert cmd("git", "rev-parse", "HEAD") == head
    assert path.read_text() == "# private-edit\n"
    assert "private-edit" not in report


@pytest.mark.parametrize("source_only", [False, True])
def test_rollback_after_undo(installed, source_only):
    cmd, home, _, remote = installed
    original = cmd("git", "rev-parse", "HEAD")
    record = s.last(home)
    if not source_only:
        (remote / "dot_zshrc").write_text("# incoming\n")
    commit(installed)
    cmd("./install.sh", "update", answer="y\ny\n")
    cmd("./install.sh", "theme", "latte", answer="y\n")
    cmd("./install.sh", "undo", answer="y\n")
    latest = s.last(home)
    cmd("./install.sh", "update", "--rollback", answer="\n")
    assert s.last(home) == latest

    cmd("./install.sh", "update", "--rollback", answer="y\n")

    assert cmd("git", "rev-parse", "HEAD") == original
    assert s.last(home) == record
    assert s.state(home, record["files"]) == record["files"]
    assert not (home / ".config/zbs/local/theme.json").exists()
    assert s.select(home, latest["backup"]).is_dir()


@pytest.mark.parametrize(
    "initial,changed", [("shell", "shell,vscode"), ("shell,vscode", "shell")]
)
def test_rollback_after_undoing_component_selection(mac, initial, changed):
    cmd, home, _, remote = mac
    cmd("./install.sh", "apply", "--components", initial, answer="y\n")
    head = cmd("git", "rev-parse", "HEAD")
    vscode = home / "Library/Application Support/Code/User/settings.json"
    original = vscode.read_bytes()
    (remote / "dot_zshrc").write_text("# updated\n")
    commit(mac)
    cmd("./install.sh", "update", answer="y\ny\n")
    cmd("./install.sh", "apply", "--components", changed, answer="y\n")
    assert (home / s.PROFILE).read_text().strip() == changed
    cmd("./install.sh", "undo", answer="y\n")
    assert (home / s.PROFILE).read_text().strip() == initial
    if initial == "shell":
        vscode.write_text('{"editor.fontSize": 17}')
        error = cmd("./install.sh", "update", "--rollback", success=False)
        assert "settings.json" in error and "fontSize" not in error
        assert vscode.read_text() == '{"editor.fontSize": 17}'
        vscode.write_bytes(original)
    cmd("./install.sh", "update", "--rollback", answer="y\n")
    assert cmd("git", "rev-parse", "HEAD") == head
    assert vscode.read_bytes() == original


def test_rollback_checks_local_only_operations(incoming):
    cmd, home, _, _ = incoming
    cmd("./install.sh", "update", answer="y\ny\n")
    head = cmd("git", "rev-parse", "HEAD")
    cmd(
        "./install.sh",
        "theme",
        "latte",
        "--exclude",
        "starship",
        "--exclude",
        "iterm",
        answer="y\n",
    )
    theme = home / ".config/zbs/local/theme.json"
    assert json.loads(theme.read_text()) == {"zbs": "latte"}
    report = cmd("./install.sh", "update", "--rollback", answer="y\n", success=False)
    assert "theme.json" in report
    assert cmd("git", "rev-parse", "HEAD") == head
    cmd("./install.sh", "undo", answer="y\n")
    (home / ".zshrc").write_text("# later edit\n")
    report = cmd("./install.sh", "update", "--rollback", answer="y\n", success=False)
    assert ".zshrc" in report
    assert (home / ".zshrc").read_text() == "# later edit\n"
    assert cmd("git", "rev-parse", "HEAD") == head


def test_rollback_rechecks_undo_record_at_confirmation(incoming, monkeypatch):
    cmd, home, repo, _ = incoming
    cmd("./install.sh", "update", answer="y\ny\n")
    head = cmd("git", "rev-parse", "HEAD")
    completed = s.last(home)
    cmd("./install.sh", "theme", "latte", answer="y\n")
    cmd("./install.sh", "undo", answer="y\n")

    def concurrent_restore(*args):
        s.atomic_json(home / s.LAST, completed)
        return True

    monkeypatch.setattr(transaction.wizard, "confirm", concurrent_restore)
    with pytest.raises(ValueError, match="Recovery inputs changed"):
        transaction.recover(Workspace(repo, home), "rollback")
    assert cmd("git", "rev-parse", "HEAD") == head
    assert s.last(home) == completed


def interrupt_git(home, step):
    binary = shutil.which("git")
    wrapper = home.parent / "bin/git"
    wrapper.write_text(f'''#!/bin/sh
for arg in "$@"; do
  if [ "$arg" = "{step}" ]; then
    "{binary}" "$@" || exit 1
    exit 71
  fi
done
exec "{binary}" "$@"
''')
    wrapper.chmod(0o755)
    return wrapper


def test_rollback_after_undo_survives_source_interruption(incoming):
    cmd, home, repo, _ = incoming
    original = cmd("git", "rev-parse", "HEAD")
    cmd("./install.sh", "update", answer="y\ny\n")
    cmd("./install.sh", "theme", "latte", answer="y\n")
    cmd("./install.sh", "undo", answer="y\n")
    wrapper = interrupt_git(home, "update-ref")
    cmd("./install.sh", "update", "--rollback", answer="y\n", success=False)
    wrapper.unlink()
    assert cmd("git", "rev-parse", "HEAD") == original
    op = transaction.read(Workspace(repo, home))
    assert op["phase"] == "rolling back"
    assert s.last(home) == transaction.completed_record(op)
    cmd("./install.sh", "update", "--rollback", answer="y\n")
    assert s.last(home) == op["previous"]


@pytest.mark.parametrize("step", ["read-tree", "update-ref"])
def test_interrupted_source_transition(incoming, step):
    cmd, home, _, _ = incoming
    head = cmd("git", "rev-parse", "HEAD")
    before = s.last(home)
    wrapper = interrupt_git(home, step)
    cmd("./install.sh", "update", answer="y\ny\n", success=False)
    wrapper.unlink()

    cmd("./install.sh", "update", "--rollback", answer="y\n")

    assert cmd("git", "rev-parse", "HEAD") == head
    assert not cmd("git", "status", "--porcelain")
    assert s.last(home) == before
    assert not (home / s.PENDING).exists()


@macos
def test_nested_setting_migration_keeps_user_input(mac):
    cmd, home, _, remote = mac
    private = home / ".config/zbs/local/vscode.json"
    private.parent.mkdir(parents=True)
    original = '{"old.format":false,"old.private":"private-string"}'
    private.write_text(original)
    cmd("./install.sh", "apply", "--components", "vscode", answer="y\n")
    path = remote / "scripts/migrations.json"
    path.write_text(
        json.dumps(
            {
                "format": 1,
                "steps": [
                    {
                        "version": 1,
                        "vscode": {"old.format": ["[python]", "editor.formatOnSave"]},
                    }
                ],
            }
        )
    )
    commit(mac)

    report = cmd("./install.sh", "update", answer="y\ny\n")

    data = json.loads(
        (home / "Library/Application Support/Code/User/settings.json").read_text()
    )
    assert "old.format" not in data and data["[python]"]["editor.formatOnSave"] is False
    assert private.read_text() == original and "private-string" not in report
    assert cmd("./install.sh", "diff", "vscode") == "In sync."


def test_custom_upstream_is_preserved(incoming):
    cmd, _, _, remote = incoming
    cmd("git", "checkout", "-qb", "team", cwd=remote)
    tip = commit(incoming)
    cmd("git", "fetch", "origin")
    cmd("git", "branch", "--set-upstream-to", "origin/team")

    cmd("./install.sh", "update", answer="y\ny\n")

    assert cmd("git", "rev-parse", "HEAD") == tip
    assert cmd("git", "rev-parse", "--abbrev-ref", "@{u}") == "origin/team"


def test_do_not_promote_kept_file_to_baseline(incoming):
    cmd, home, _, remote = incoming
    rc = home / ".zshrc"
    rc.write_text("# local\n")
    cmd("./install.sh", "update", answer="y\nkeep\ny\n")
    head = cmd("git", "rev-parse", "HEAD")
    (remote / "dot_zshrc").write_text("# different\n")
    commit(incoming)

    result = cmd("./install.sh", "update", answer="y\n\n")

    assert "Conflict in .zshrc" in result
    assert cmd("git", "rev-parse", "HEAD") == head
    assert rc.read_text() == "# local\n"


def test_source_only_update_refreshes_base_and_preserves_undo(installed):
    cmd, home, _, remote = installed
    before = s.last(home)
    target = home / ".zshrc"
    original = target.read_bytes()
    target.write_text("# matched\n")
    source = remote / "dot_zshrc"
    source.write_bytes(target.read_bytes())
    middle = commit(installed)
    cmd("./install.sh", "update", answer="y\ny\n")
    assert s.last(home)["backup"] == before["backup"]
    assert s.last(home)["applied"][".zshrc"] == s.fingerprint(target)
    target.write_bytes(original)
    source.write_text("# newer\n")
    commit(installed)

    report = cmd("./install.sh", "update", answer="y\ny\n")

    assert "Conflict in .zshrc" in report
    assert cmd("git", "rev-parse", "HEAD") == middle
    assert target.read_bytes() == original


def test_rollback_source_only_update_restores_metadata(incoming):
    cmd, home, repo, remote = incoming
    old = cmd("git", "rev-parse", "HEAD")
    before = s.last(home)
    (home / ".zshrc").write_bytes((remote / "dot_zshrc").read_bytes())
    cmd("./install.sh", "update", answer="y\ny\n")

    cmd("./install.sh", "update", "--rollback", answer="y\n")

    assert cmd("git", "rev-parse", "HEAD") == old
    assert s.last(home) == before
    assert (home / ".zshrc").read_bytes() != (repo / "dot_zshrc").read_bytes()


@macos
@pytest.mark.parametrize("operation", ["undo", "restore"])
def test_incompatible_profile_requires_update_rollback(mac, operation):
    cmd, home, _, remote = mac
    cmd("./install.sh", "apply", "--components", "security", answer="y\n")
    catalog = remote / "scripts/components.json"
    groups = json.loads(catalog.read_bytes())
    groups["tools"] = groups.pop("security")
    catalog.write_text(json.dumps(groups))
    (remote / "scripts/migrations.json").write_text(
        json.dumps(
            {"format": 1, "steps": [{"version": 1, "rename": {"security": "tools"}}]}
        )
    )
    tip = commit(mac)
    cmd("./install.sh", "update", answer="y\ny\n")
    before = s.last(home)
    backups = s.backups(home)
    args = ["restore", before["backup"]] if operation == "restore" else ["undo"]

    report = cmd("./install.sh", *args, answer="y\n", success=False)

    assert "zbs update --rollback" in report
    assert s.last(home) == before and s.backups(home) == backups
    assert cmd("git", "rev-parse", "HEAD") == tip
    assert "tools" in json.loads(cmd("./install.sh", "status", "--json"))["components"]
    cmd("./install.sh", "update", "--rollback", answer="y\n")
    assert (home / s.PROFILE).read_text().strip() == "shell,security"


@pytest.mark.parametrize("nested", [False, True])
def test_removed_ignore_rule_stops_before_index_change(installed, nested):
    cmd, home, repo, remote = installed
    old = cmd("git", "rev-parse", "HEAD")
    backups = s.backups(home)
    notes = repo / "scripts/notes.log"
    notes.write_text("local data")
    if nested:
        (remote / "scripts/.gitignore").write_text("!notes.log\n")
    else:
        ignore = remote / ".gitignore"
        ignore.write_text(ignore.read_text().replace("*.log\n", ""))
    commit(installed)

    msg = cmd("./install.sh", "update", answer="y\ny\n", success=False)

    assert "ignore rules" in msg
    assert notes.read_text() == "local data"
    assert not cmd("git", "status", "--porcelain")
    assert cmd("git", "rev-parse", "HEAD") == old
    assert s.backups(home) == backups
    assert not transaction.pending(Workspace(repo, home))


def test_unchanged_ignored_paths_do_not_block_new_rule(installed):
    cmd, _, repo, remote = installed
    (repo / "scripts/notes.log").write_text("private")
    with (remote / ".gitignore").open("a") as rules:
        rules.write("\n*.example\n")
    tip = commit(installed)

    cmd("./install.sh", "update", answer="y\ny\n")

    assert cmd("git", "rev-parse", "HEAD") == tip
    assert (repo / "scripts/notes.log").read_text() == "private"


def test_relocated_source_allows_sync_but_rejects_foreign_rollback(incoming):
    cmd, home, repo, _ = incoming
    cmd("./install.sh", "update", answer="y\ny\n")
    moved = home / "moved"
    repo.rename(moved)
    repo.symlink_to(moved, target_is_directory=True)

    report = cmd("./install.sh", "sync")

    assert "In sync." in report
    assert "different checkout" in cmd(
        "./install.sh", "update", "--rollback", answer="y\n", success=False
    )
    assert "incoming" in (home / ".zshrc").read_text()


def test_moving_pending_source_cannot_bypass_recovery(tmp_path):
    home = tmp_path / "home"
    (home / s.BASE).mkdir(parents=True)
    transaction.publish(
        home, {"root": str(tmp_path / "old"), "version": 1}, "switching"
    )
    moved = Workspace(tmp_path / "new", home)

    with pytest.raises(ValueError, match="different checkout"):
        transaction.pending(moved)


@macos
def test_restore_removed_after_update_requires_consent(mac):
    cmd, home, _, remote = mac
    cmd("./install.sh", "apply", "--components", "nvim", answer="y\n")
    init = home / ".config/nvim/init.lua"
    init.write_text("-- local edit")
    with (remote / "dot_zshrc").open("a") as script:
        script.write("# update\n")
    commit(mac)
    cmd("./install.sh", "update", answer="y\ny\n")
    previous = s.last(home)

    out = cmd(
        "./install.sh",
        "apply",
        "--components",
        "shell",
        "--restore-removed",
        "nvim",
        answer="y\nn\n",
    )

    assert "Personal changes" in out
    assert s.last(home) == previous
    assert init.read_text() == "-- local edit"


def test_source_update_keeps_private_selection(installed):
    cmd, home, _, _ = installed
    profile = home / s.PROFILE
    profile.chmod(0o600)
    before = s.fingerprint(profile)
    commit(installed)

    cmd("./install.sh", "update", answer="y\ny\n")

    assert s.fingerprint(profile) == before


@pytest.mark.parametrize("show", ["y", "n"])
def test_merged_diff_needs_permission(incoming, show):
    cmd, home, _, _ = incoming
    path = home / ".zshrc"
    text = path.read_text()
    path.write_text("# private-context\n" + text)
    # The incoming change is at the end, so use a nearby local context
    # marker that does not overlap the incoming hunk.
    lines = path.read_text().splitlines(keepends=True)
    lines.insert(-2, "# private-marker\n")
    path.write_text("".join(lines))
    before = path.read_bytes()

    report = cmd("./install.sh", "update", "--diff", answer=f"y\n{show}\nn\n")

    assert "Show the merged diff" in report
    assert ("private-marker" in report) == (show == "y")
    assert path.read_bytes() == before


@macos
@pytest.mark.parametrize("added", [True, False])
def test_legacy_selection_matches_reviewed_components(mac, added):
    cmd, home, repo, remote = mac
    from zbs.components import selected

    groups = selected(Workspace(repo, home))
    cmd("./install.sh", "apply", answer="y\ny\n")
    profile = home / s.PROFILE
    profile.unlink()
    if added:
        catalog = remote / "scripts/components.json"
        data = json.loads(catalog.read_bytes())
        data["optional"] = {"label": "New component", "paths": [".optional"]}
        catalog.write_text(json.dumps(data))
        (remote / "dot_optional").write_text("optional\n")
        with (remote / "scripts/managed.txt").open("a") as manifest:
            manifest.write(".optional\n")
    commit(mac)

    report = cmd("./install.sh", "update", answer="y\ny\n")

    assert ("Save selection" in report) == added
    assert profile.exists() == added
    assert selected(Workspace(repo, home)) == groups
    assert ".optional" not in cmd("chezmoi", "managed")
    assert not (home / ".optional").exists()


@pytest.mark.parametrize("mode", [0o644, 0o600])
def test_reinstall_after_update_preserves_rollback(incoming, mode):
    cmd, home, _, _ = incoming
    profile = home / s.PROFILE
    profile.chmod(mode)
    head = cmd("git", "rev-parse", "HEAD")
    original = s.state(home, [".zshrc", s.PROFILE])
    cmd("./install.sh", "update", answer="y\ny\n")
    assert s.fingerprint(profile) == original[s.PROFILE]
    record = s.last(home)

    cmd("./install.sh", "apply", answer="y\n")

    assert s.fingerprint(profile) == original[s.PROFILE]
    assert s.last(home) == record
    cmd("./install.sh", "update", "--rollback", answer="y\n")
    assert cmd("git", "rev-parse", "HEAD") == head
    assert s.state(home, original) == original


def test_unavailable_remote_leaves_source_and_settings_untouched(installed):
    cmd, home, repo, remote = installed
    paths = [*Workspace(repo, home).paths, s.PROFILE, s.LAST]
    before = s.state(home, paths)
    head = cmd("git", "rev-parse", "HEAD")
    missing = remote.with_name("offline")
    cmd("git", "remote", "set-url", "origin", missing.as_uri())

    report = cmd("./install.sh", "update", "--check", success=False)

    assert "ls-remote failed" in report
    assert cmd("git", "rev-parse", "HEAD") == head
    assert s.state(home, paths) == before
    assert not transaction.pending(Workspace(repo, home))
    cmd("git", "remote", "set-url", "origin", remote.as_uri())
    assert "up to date" in cmd("./install.sh", "update", "--check")
