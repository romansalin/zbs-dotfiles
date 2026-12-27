"""Review a fixed set of regenerable directories and verified old snapshots."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import stat
import subprocess
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from . import recovery, terminal, transaction, wizard
from . import snapshots as s

CACHES = {
    "Homebrew": "Library/Caches/Homebrew/downloads",
    "npm": ".npm/_cacache",
    "pip HTTP": "Library/Caches/pip/http-v2",
    "pip wheels": "Library/Caches/pip/wheels",
    "Cargo": ".cargo/registry/cache",
    "Xcode": "Library/Developer/Xcode/DerivedData",
}
FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


@dataclass(frozen=True)
class Item:
    group: str
    name: str
    size: int
    stamp: str

    @property
    def label(self):
        return (
            self.name
            if self.group == "Docker"
            else "~/" + (self.name if self.name.isprintable() else ascii(self.name))
        )


def human(size):
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{size:.1f} {unit}"
        size /= 1024


@contextmanager
def directory(root, path, *, create=False):
    """Keep the checked parent open through rename. Never traverse a link."""
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Expected a relative cleanup path.")
    fd = os.dup(root) if isinstance(root, int) else os.open(root, FLAGS)
    device = os.fstat(fd).st_dev
    try:
        for part in path.parts:
            if create:
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
            if os.fstat(fd).st_dev != device:
                raise OSError("Cleanup does not cross volumes.")
        yield fd
    finally:
        os.close(fd)


def measure(parent, name):
    digest = hashlib.sha256()
    device = os.fstat(parent).st_dev

    def visit(fd, entry, depth):
        if depth > 128:
            raise ValueError("Directory tree is too deep.")
        meta = os.stat(entry, dir_fd=fd, follow_symlinks=False)
        if meta.st_dev != device:
            raise ValueError("Nested volume.")
        digest.update(
            repr(
                (
                    entry,
                    depth,
                    meta.st_ino,
                    meta.st_size,
                    meta.st_mtime_ns,
                    meta.st_ctime_ns,
                )
            ).encode("utf-8", "surrogateescape")
        )
        if stat.S_ISDIR(meta.st_mode):
            child = os.open(entry, FLAGS, dir_fd=fd)
            try:
                return sum(
                    visit(child, part, depth + 1) for part in sorted(os.listdir(child))
                )
            finally:
                os.close(child)
        if depth == 0:
            raise ValueError("Expected a real directory.")
        if stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1:
            return meta.st_blocks * 512
        return 0

    return visit(parent, name, 0), digest.hexdigest()


def uv_caches(home):
    # Exclude archive buckets. Virtual environments can link directly into them.
    for root in (Path(".cache/uv"), Path("Library/Caches/uv")):
        try:
            with directory(home, root) as fd:
                for name in sorted(os.listdir(fd)):
                    if re.fullmatch(r"(simple|wheels)-v[0-9]+", name):
                        yield "uv", str(root / name)
        except FileNotFoundError:
            continue
        except OSError:
            print("  Skipped uv. Check permissions and links.")


def projects(home):
    """Only offer dependency trees in projects with a manifest and lockfile."""

    def walk(fd, path):
        names = set(os.listdir(fd))

        def regular(name):
            return name in names and stat.S_ISREG(
                os.stat(name, dir_fd=fd, follow_symlinks=False).st_mode
            )

        if (
            "node_modules" in names
            and regular("package.json")
            and any(
                map(
                    regular,
                    {
                        "package-lock.json",
                        "yarn.lock",
                        "pnpm-lock.yaml",
                        "bun.lock",
                        "bun.lockb",
                    },
                )
            )
        ):
            yield str(path / "node_modules")
        if len(path.parts) >= 7:
            return
        for name in sorted(names):
            if name.startswith(".") or name in {
                "node_modules",
                "vendor",
                "target",
                "build",
                "dist",
            }:
                continue
            meta = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISDIR(meta.st_mode) and meta.st_dev == os.fstat(fd).st_dev:
                with directory(fd, Path(name)) as child:
                    yield from walk(child, path / name)

    with directory(home, Path("Developer")) as root:
        yield from walk(root, Path("Developer"))


def old_backups(ws):
    home = ws.home
    if recovery.pending(home) or s.safe(home, transaction.UPDATE).is_symlink():
        raise ValueError("Review pending recovery.")
    update = transaction.read(ws, allow_completed_elsewhere=True)
    if update and update["phase"] != "complete":
        raise ValueError("Review pending update.")
    folders = s.backups(home)
    if len(folders) <= 3:
        return set()
    last = s.last(home)
    if not last:
        raise ValueError("Missing undo metadata.")
    protected = set()
    for record in (last, update, update.get("previous", {})):
        if "backup" in record:
            protected.add(record["backup"])
        protected.update(record.get("origins", {}).values())
    # A restore can reinstate earlier origin pointers. Protect those too.
    for folder in folders:
        _, meta = s.load(folder, recovery.allowed_paths(ws))
        protected.update(meta.get("origins", {}).values())
    cutoff = time.time() - 30 * 86400
    return {
        str(p.relative_to(home))
        for p in folders[3:]
        if p.name not in protected and p.stat().st_mtime < cutoff
    }


def docker(*args, socket=None):
    env = (
        {
            k: v
            for k, v in os.environ.items()
            if k not in ("DOCKER_CONTEXT", "DOCKER_HOST")
        }
        if socket
        else dict(os.environ)
    )
    cmd = ["docker", *(["--host", socket] if socket else []), *args]
    try:
        return subprocess.run(
            cmd,
            env=env,
            check=True,
            timeout=15,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "Docker request failed. Review the local engine and rescan."
        ) from exc


def images(only=None):
    socket = os.getenv("DOCKER_HOST") if not os.getenv("DOCKER_CONTEXT") else None
    socket = socket or docker(
        "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"
    )
    if not socket.startswith("unix:///"):
        raise ValueError("Only local Docker sockets are supported.")
    ids = docker(
        "image",
        "ls",
        "--filter",
        "dangling=true",
        "--no-trunc",
        "--quiet",
        socket=socket,
    )
    for name in sorted(set(ids.splitlines())):
        if not re.fullmatch("sha256:[0-9a-f]{64}", name):
            raise ValueError("Unexpected Docker image ID.")
        if only is not None and name != only:
            continue
        size = docker("image", "inspect", "--format", "{{.Size}}", name, socket=socket)
        yield Item("Docker", name, int(size), socket)


def scan(ws, include_projects, include_docker):
    candidates = list(CACHES.items())
    candidates.extend(uv_caches(ws.home))
    if include_projects:
        try:
            candidates.extend(("node_modules", name) for name in projects(ws.home))
        except OSError:
            print("  Project scan incomplete. Check ~/Developer.")
    try:
        candidates.extend(("Backup", name) for name in sorted(old_backups(ws)))
    except (ValueError, OSError, TypeError, AttributeError):
        print("  Backups protected. Review zbs status and zbs backups --verify.")
    items = []
    for group, name in candidates:
        path = Path(name)
        try:
            with directory(ws.home, path.parent) as parent:
                size, stamp = measure(parent, path.name)
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            print(f"  Skipped {group}. Check permissions, links and volumes.")
            continue
        if size:
            items.append(Item(group, name, size, stamp))
    if include_docker:
        try:
            items.extend(list(images()))
        except ValueError:
            print("  Docker skipped. Check the active local engine.")
    return sorted(items, key=lambda item: (-item.size, item.name))


def move(home, item, trash):
    path = Path(item.name)
    with (
        directory(home, path.parent) as parent,
        directory(trash, path.parent, create=True) as dest,
    ):
        if measure(parent, path.name) != (item.size, item.stamp):
            raise ValueError("Cleanup target changed. Scan again.")
        os.rename(path.name, path.name, src_dir_fd=parent, dst_dir_fd=dest)


def execute(ws, selected):
    if (
        recovery.pending(ws.home)
        or s.safe(ws.home, transaction.UPDATE).is_symlink()
        or transaction.pending(ws)
    ):
        raise ValueError("Resolve pending recovery before cleanup.")
    if not set(selected) <= set(
        scan(
            ws,
            any(i.group == "node_modules" for i in selected),
            any(i.group == "Docker" for i in selected),
        )
    ):
        raise ValueError("Cleanup selection changed. Scan again.")
    folders = [item for item in selected if item.group != "Docker"]
    if folders:
        name = "zbs-" + secrets.token_hex(8)
        with directory(ws.home, Path(".Trash"), create=True) as trash:
            os.mkdir(name, 0o700, dir_fd=trash)
            with directory(trash, Path(name)) as batch:
                print(f"  Restore moved folders from ~/.Trash/{name}", flush=True)
                for item in folders:
                    if item.group == "Backup":
                        if recovery.pending(ws.home) or transaction.pending(ws):
                            raise ValueError("Backup protection changed. Scan again.")
                        last = s.last(ws.home)
                        if Path(item.name).name in (
                            last.get("backup"),
                            *last.get("origins", {}).values(),
                        ):
                            raise ValueError("Undo point changed. Scan again.")
                    move(ws.home, item, batch)
                    print("  Moved " + item.label, flush=True)
    for item in selected:
        if item.group == "Docker":
            if item not in images(only=item.name):
                raise ValueError("Docker images changed. Scan again.")
            docker("image", "rm", "--no-prune", item.name, socket=item.stamp)
            print("  Removed " + item.label, flush=True)


def run(ws, args):
    terminal.title("Cleanup preview")
    items = scan(ws, args.projects, args.docker)
    if not items:
        print("  No eligible items found.")
        return 0
    labels = {}
    for index, item in enumerate(items, 1):
        title = f"{index} {item.group} · {human(item.size)}"
        labels[title] = item
        print(f"  {title}  {item.label}")
    print(
        f"  Estimated total {human(sum(i.size for i in items))}. Shared storage can reduce savings."
    )
    if args.scan or not wizard.interactive():
        return 0
    menu = wizard.Menu(list(labels), set(), 0)
    try:
        wizard.checklist(
            "Cleanup",
            menu,
            {k: v.label for k, v in labels.items()},
            ["Space selects items for review."],
        )
    except wizard.Back:
        return 0
    selected = [item for key, item in labels.items() if key in menu.enabled]
    if not selected:
        return 0
    terminal.section("Selected · " + human(sum(i.size for i in selected)))
    for item in selected:
        print(f"  {item.group}  {item.label}")
    print("  Close related apps first. Empty Trash manually to reclaim disk space.")
    if not wizard.confirm("Proceed with the selected items?", "Continue"):
        return 0
    for group, warning in (
        ("Backup", "Move old verified backups to Trash?"),
        (
            "node_modules",
            "Move project dependencies, including any local edits, to Trash?",
        ),
        ("Xcode", "Move Xcode build products and indexes to Trash?"),
        ("Docker", "Permanently remove the selected dangling Docker images?"),
    ):
        if any(i.group == group for i in selected) and not wizard.confirm(
            warning, "Remove" if group == "Docker" else "Move"
        ):
            return 0
    execute(ws, selected)
    return 0
