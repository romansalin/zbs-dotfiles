"""Cleanup fixtures live entirely under temporary homes. Stub the Docker client."""

import os
import time
from argparse import Namespace
from unittest.mock import Mock

import pytest

from zbs import cleanup, cli, transaction, wizard
from zbs import snapshots as s
from zbs.workspace import Workspace


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)
    monkeypatch.setattr(
        cleanup, "docker", lambda *a, **kw: pytest.fail("Unexpected Docker invocation")
    )
    return Workspace(Workspace.locate().root, tmp_path.resolve())


def populate(folder):
    folder.mkdir(parents=True)
    (folder / "data").write_bytes(b"x" * 8192)
    return folder


@pytest.mark.parametrize("args,interactive", [(["--scan"], True), ([], False)])
def test_scan_never_changes_files(ws, args, interactive, monkeypatch, capsys):
    cache = populate(ws.home / cleanup.CACHES["npm"])
    monkeypatch.setattr(wizard, "interactive", lambda: interactive)
    monkeypatch.setattr(wizard, "checklist", lambda *a: pytest.fail("prompt"))

    assert cli.main(["cleanup", *args]) == 0

    assert "npm" in capsys.readouterr().out
    assert cache.exists() and not (ws.home / ".Trash").exists()


def test_selected_cache_moves_only_its_own_tree(ws):
    cache = populate(ws.home / cleanup.CACHES["npm"])
    other = populate(ws.home / cleanup.CACHES["Xcode"])
    (cache / "link").symlink_to(other)
    selected = [i for i in cleanup.scan(ws, False, False) if i.group == "npm"]

    cleanup.execute(ws, selected)

    (trash,) = (ws.home / ".Trash").iterdir()
    restored = trash / cleanup.CACHES["npm"]
    assert trash.stat().st_mode & 0o777 == 0o700
    assert (restored / "data").exists() and (restored / "link").is_symlink()
    assert not cache.exists() and (other / "data").is_file()


def test_projects_require_opt_in_and_lockfile(ws, capsys):
    project = ws.home / "Developer/app\x1b[2J"
    populate(project / "node_modules")
    (project / "package.json").touch()
    assert not cleanup.scan(ws, True, False)
    (project / "yarn.lock").touch()

    assert not cleanup.scan(ws, False, False)
    assert cli.main(["cleanup", "--scan", "--projects"]) == 0
    out = capsys.readouterr().out
    assert "node_modules" in out and "\x1b[2J" not in out


@pytest.mark.parametrize("link", [".npm", ".npm/_cacache", "Developer"])
def test_skips_links(ws, link):
    outside = populate(ws.home / "external")
    populate(outside / "_cacache")
    path = ws.home / link
    path.parent.mkdir(exist_ok=True)
    path.symlink_to(outside)

    assert not cleanup.scan(ws, True, False)
    assert (outside / "data").is_file()


@pytest.mark.parametrize("change", ["file", "link", "recovery", "trash"])
def test_changed_inputs_block_moves(ws, change):
    cache = populate(ws.home / cleanup.CACHES["npm"])
    other = populate(ws.home / cleanup.CACHES["Xcode"])
    plan = cleanup.scan(ws, False, False)
    if change == "file":
        (cache / "data").write_text("new")
    elif change == "link":
        cache.rename(cache.with_name("old"))
        cache.symlink_to(other)
    elif change == "recovery":
        (ws.home / s.PENDING).mkdir(parents=True)
    else:
        (ws.home / ".Trash").symlink_to(other)

    with pytest.raises((ValueError, OSError)):
        cleanup.execute(ws, plan)

    assert cache.exists() and other.exists()
    assert list(other.iterdir()) == [other / "data"]


def test_backup_protection_follows_recovery_references(ws):
    (ws.home / ".zshrc").write_text("fixture")
    identifiers = []
    for index in range(10):
        ident = s.backup(ws.home, s.state(ws.home, [".zshrc"]), "before install")
        folder = ws.home / s.BASE / ident
        stamp = time.time() - (60 - index) * 86400
        os.utime(folder, (stamp, stamp))
        identifiers.append(ident)
    s.record(ws.home, identifiers[0], {}, {"git": identifiers[1]})
    transaction.publish(
        ws.home,
        dict(
            version=1,
            root=str(ws.root),
            backup=identifiers[2],
            previous={"backup": identifiers[3], "origins": {"nvim": identifiers[4]}},
            origins={"shell": identifiers[5]},
        ),
        "complete",
    )

    items = cleanup.scan(ws, False, False)

    assert [item.name for item in items] == [s.BASE + "/" + identifiers[6]]
    s.record(ws.home, identifiers[6], {}, {})
    with pytest.raises(ValueError, match="changed"):
        cleanup.execute(ws, items)
    (ws.home / s.BASE / identifiers[0] / ".zshrc").write_text("corrupt")
    assert not cleanup.scan(ws, False, False)


@pytest.mark.parametrize("remote", ["ssh://host", "tcp://host:2375"])
def test_no_remote_engine(ws, remote, monkeypatch):
    monkeypatch.setenv("DOCKER_HOST", remote)

    assert not cleanup.scan(ws, False, True)


def test_docker_requires_same_local_engine_and_exact_id(ws, monkeypatch):
    ident = "sha256:" + "a" * 64
    socket = "unix:///test.sock"
    monkeypatch.setenv("DOCKER_HOST", socket)
    client = Mock(side_effect=[ident, "123", ident, "123", ident, "123", ""])
    monkeypatch.setattr(cleanup, "docker", client)

    items = cleanup.scan(ws, False, True)
    cleanup.execute(ws, items)

    client.assert_called_with("image", "rm", "--no-prune", ident, socket=socket)
    monkeypatch.setenv("DOCKER_HOST", "unix:///different.sock")
    client.side_effect = [ident, "123"]
    with pytest.raises(ValueError, match="changed"):
        cleanup.execute(ws, items)


def test_separate_confirmation_before_any_moves(ws, monkeypatch):
    first = populate(ws.home / cleanup.CACHES["npm"])
    second = populate(ws.home / cleanup.CACHES["Xcode"])
    monkeypatch.setattr(wizard, "interactive", lambda: True)

    def choose(title, menu, *args):
        assert not menu.enabled
        menu.move("a")

    monkeypatch.setattr(wizard, "checklist", choose)
    confirm = Mock(side_effect=[True, False])
    monkeypatch.setattr(wizard, "confirm", confirm)

    assert cleanup.run(ws, Namespace(scan=False, projects=False, docker=False)) == 0

    assert confirm.call_count == 2
    assert first.exists() and second.exists() and not (ws.home / ".Trash").exists()


@pytest.mark.parametrize("linked", ["package.json", "package-lock.json"])
def test_project_manifest_and_lock_must_be_regular_files(ws, linked):
    root = ws.home / "Developer/app"
    populate(root / "node_modules")
    for name in ["package.json", "package-lock.json"]:
        if name == linked:
            (root / name).symlink_to("absent")
        else:
            (root / name).touch()

    assert not cleanup.scan(ws, True, False)


def test_trash_parent_stays_anchored_after_rename(ws, monkeypatch):
    populate(ws.home / cleanup.CACHES["npm"])
    trash = ws.home / ".Trash"
    trash.mkdir()
    outside = ws.home / "other"
    outside.mkdir()
    original = cleanup.move

    def swap(home, item, batch):
        trash.rename(ws.home / "renamed")
        trash.symlink_to(outside)
        original(home, item, batch)

    monkeypatch.setattr(cleanup, "move", swap)
    cleanup.execute(ws, cleanup.scan(ws, False, False))

    assert not list(outside.iterdir())
    (batch,) = (ws.home / "renamed").iterdir()
    assert (batch / cleanup.CACHES["npm"] / "data").is_file()


def test_uv_preserves_archives_and_unknown_cache_contents(ws):
    root = ws.home / ".cache/uv"
    for name in ("wheels-v8", "simple-v12", "archive-v0", "wheels-private"):
        populate(root / name)

    items = cleanup.scan(ws, False, False)

    assert {i.name for i in items} == {".cache/uv/wheels-v8", ".cache/uv/simple-v12"}
