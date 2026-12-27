"""File recovery on macOS and Linux. All targets live under tmp_path."""

from pathlib import Path

import pytest

from zbs import snapshots as store
from zbs.recovery import restore


@pytest.fixture
def saved(tmp_path, monkeypatch):
    home = tmp_path.resolve()
    names = ["a", "b", "nested/link"]
    (home / "a").write_text("first")
    (home / "a").chmod(0o600)
    (home / "nested").mkdir()
    (home / "nested/link").symlink_to("../missing")
    first = store.state(home, names)
    folder = store.select(home, store.backup(home, first, "test"))
    (home / "a").write_text("second")
    (home / "b").write_text("local changes")
    (home / "nested/link").unlink()
    monkeypatch.setattr("builtins.input", lambda _: "y")
    return home, folder, first


def test_restore_files_modes_links_and_absence(saved):
    home, folder, expected = saved

    restore(home, folder, expected)

    assert store.state(home, expected) == expected


def test_restore_uppercase_backup_alongside_new_backups(saved):
    home, folder, expected = saved
    old = folder.rename(folder.parent / "ZBS.previous")
    latest = store.backup(home, store.state(home, expected), "current")

    restore(home, store.select(home, old.name), expected)

    assert latest.startswith("zbs.")
    assert store.select(home, latest).is_dir()
    assert store.state(home, expected) == expected


def test_undo_restore_keeps_later_edits(saved):
    home, folder, original = saved
    later = store.state(home, original)
    restore(home, folder, original)
    (undo,) = [d for d in store.backups(home) if d != folder]

    restore(home, undo, original)

    assert store.state(home, original) == later


def test_cancel_changes_nothing(saved, monkeypatch):
    home, folder, names = saved
    current = store.state(home, names)
    monkeypatch.setattr("builtins.input", lambda _: "")

    restore(home, folder, names)

    assert store.state(home, names) == current
    assert store.backups(home) == [folder]


def test_only_interactive_backup_selection_can_be_cancelled(saved, monkeypatch):
    home, folder, _ = saved
    monkeypatch.setattr(store.os, "isatty", lambda _: False)
    monkeypatch.setattr("builtins.input", lambda _: "")

    cancelled = store.select(home)
    selected = store.select(home, folder.name)

    assert cancelled is None
    assert selected == folder


def test_unverified_backup_requires_manual_recovery(saved):
    home, folder, names = saved
    folder = folder.rename(folder.parent / "ZBS.legacy")
    (folder / "snapshot.json").unlink()

    with pytest.raises(ValueError, match="metadata is missing"):
        restore(home, folder, names)

    assert (home / "a").read_text() == "second"
    assert (home / "b").read_text() == "local changes"


@pytest.mark.parametrize(
    "fault",
    ["missing", "modified", "manifest", "link", "directory", "metadata", "not_object"],
)
def test_refuse_unsafe_restore(saved, fault):
    home, folder, names = saved
    if fault == "metadata":
        (folder / "snapshot.json").unlink()
    if fault == "not_object":
        (folder / "snapshot.json").write_text("null")
    if fault == "missing":
        (folder / "a").unlink()
    if fault == "modified":
        (folder / "a").write_text("corrupt")
    if fault == "manifest":
        (folder / "manifest.txt").write_text("../wrong")
    if fault == "link":
        (home / "nested").rmdir()
        (home / "nested").symlink_to(folder)
    if fault == "directory":
        (home / "b").unlink()
        (home / "b").mkdir()

    with pytest.raises(ValueError):
        restore(home, folder, names)

    assert (home / "a").read_text() == "second"
    assert store.backups(home) == [folder]


@pytest.mark.parametrize("path", ["../etc", "/etc", "a/../b", "./a", ""])
def test_reject_invalid_paths(tmp_path, path):
    home = Path(tmp_path)

    with pytest.raises(ValueError) as error:
        store.safe(home, path)

    assert "Invalid target" in str(error.value)


def test_detect_changes_after_preview(saved):
    home, folder, obsolete = saved

    with pytest.raises(ValueError, match="changed after the preview"):
        store.backup(home, obsolete, "test")

    assert store.backups(home) == [folder]


@pytest.fixture
def interrupted(saved, monkeypatch):
    from zbs import recovery

    home, folder, target = saved
    before = store.state(home, target)
    write = recovery._write

    def interrupt(home, source, name, old, new):
        if name == "b":
            raise KeyboardInterrupt
        write(home, source, name, old, new)

    with monkeypatch.context() as patch:
        patch.setattr(recovery, "_write", interrupt)
        with pytest.raises(KeyboardInterrupt):
            restore(home, folder, target)
    assert recovery.pending(home)
    assert (home / "a").read_text() == "first"
    assert (home / "b").read_text() == "local changes"
    return home, before, target


@pytest.mark.parametrize("mode", ["resume", "rollback"])
def test_finish_interrupted_restore(interrupted, mode):
    from zbs import recovery

    home, before, target = interrupted

    recovery.finish(home, before, mode)

    assert not recovery.pending(home)
    assert store.state(home, target) == (before if mode == "rollback" else target)
    assert bool(store.last(home)) == (mode == "resume")


@pytest.mark.parametrize("mode", ["resume", "rollback"])
def test_interrupted_restore_preserves_new_edits(interrupted, mode):
    from zbs import recovery

    home, before, _ = interrupted
    (home / "a").write_text("personal edit")

    with pytest.raises(ValueError, match="Personal change"):
        recovery.finish(home, before, mode)
    recovery.finish(home, before, "dismiss")

    assert not recovery.pending(home)
    assert (home / "a").read_text() == "personal edit"


def test_verify_checks_all_backups(saved, capsys):
    home, folder, paths = saved
    store.backup(home, store.state(home, paths), "before restore")
    (folder / "a").write_text("corrupt")

    code = store.list_backups(home, paths, verify=True)

    text = capsys.readouterr().out
    assert code == 1 and "Verified 1/2" in text
    assert "before restore" in text and "REVIEW" in text


@pytest.mark.parametrize("existing", [False, True])
def test_resume_preserves_private_editor_parents(tmp_path, existing):
    from zbs import recovery
    from zbs.components import VSCODE

    home = tmp_path / "home"
    home.mkdir()
    library = home / "Library"
    if existing:
        library.mkdir(mode=0o750)
    original = library.stat().st_mode if existing else None
    source = tmp_path / "preview"
    target = source / VSCODE
    target.parent.mkdir(parents=True)
    target.write_text('{"editor.fontSize": 17}')
    ident = store.backup(home, {VSCODE: None}, "before sync")
    desired = store.state(source, [VSCODE])
    recovery.stage(home, ident, source, desired, {})

    recovery.finish(home, [VSCODE], "resume", initial=True)

    assert store.state(home, [VSCODE]) == desired
    assert (library / "Application Support/Code").stat().st_mode & 0o777 == 0o700
    if existing:
        assert library.stat().st_mode == original
    else:
        assert library.stat().st_mode & 0o777 == 0o700


@pytest.mark.parametrize("changed", ["journal", "backup", "staged", "target", "record"])
def test_recheck_recovery_after_confirmation(interrupted, monkeypatch, changed):
    from zbs import recovery

    home, before, _ = interrupted
    folder = home / store.PENDING
    journal = folder / "operation.json"
    backup = store.select(home, store.read_json(journal)["backup"])

    def confirm(*args):
        if changed == "target":
            (home / "nested/link").write_text("later edit")
        elif changed == "record":
            store.record(home, "later", {}, {})
        elif changed == "journal":
            store.atomic_json(journal, dict(store.read_json(journal), done=[]))
        else:
            (backup if changed == "backup" else folder).joinpath("a").write_text(
                "changed"
            )
        return True

    monkeypatch.setattr(recovery.wizard, "confirm", confirm)
    with pytest.raises(ValueError):
        recovery.finish(home, before, "resume")

    assert (home / "b").read_text() == "local changes"
    assert recovery.pending(home)


def test_invalid_applied_metadata_cannot_poison_last_record(interrupted):
    from zbs import recovery

    home, before, _ = interrupted
    journal = home / store.PENDING / "operation.json"
    store.atomic_json(journal, dict(store.read_json(journal), applied=["malformed"]))

    with pytest.raises(ValueError, match="Invalid recovery journal"):
        recovery.finish(home, before, "resume")

    assert store.last(home) == {}
    assert (home / "b").read_text() == "local changes"


def test_update_metadata_rejects_dangling_links(tmp_path):
    from zbs import transaction
    from zbs.workspace import Workspace

    ws = Workspace(tmp_path, tmp_path)
    (tmp_path / store.BASE).mkdir(parents=True)
    for name, read in (
        (transaction.UPDATE, lambda: transaction.pending(ws)),
        (transaction.CHANNEL, lambda: transaction.channel(ws.home)),
    ):
        (tmp_path / name).symlink_to("missing")
        with pytest.raises(ValueError, match="Unsafe metadata"):
            read()


def test_preview_escapes_control_characters(saved, capsys):
    home, folder, previous = saved
    (home / "a").write_text("local\x1b[2Jedit\n")
    store.preview(home, folder, store.state(home, previous), previous, True)

    assert "local?[2Jedit" in capsys.readouterr().out


def test_dismiss_cannot_discard_a_replacement_operation(interrupted, monkeypatch):
    from zbs import recovery

    home, before, _ = interrupted
    folder = home / store.PENDING

    def replace_operation(*args):
        folder.rename(folder.with_name("retired"))
        folder.mkdir()
        (folder / "operation.json").write_text("replacement")
        return True

    monkeypatch.setattr(recovery.wizard, "confirm", replace_operation)
    with pytest.raises(ValueError, match="changed"):
        recovery.finish(home, before, "dismiss")

    assert (folder / "operation.json").read_text() == "replacement"


def test_restore_keeps_newer_undo_point(saved, monkeypatch):
    from zbs import recovery

    home, folder, target = saved
    before = store.state(home, target)

    def replace_record(*args):
        store.record(home, "later", {}, {})
        return True

    monkeypatch.setattr(recovery.wizard, "confirm", replace_record)
    with pytest.raises(ValueError, match="changed"):
        restore(home, folder, target)

    assert store.last(home)["backup"] == "later"
    assert store.state(home, target) == before
    assert store.backups(home) == [folder]
