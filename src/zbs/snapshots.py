"""Local backups of managed files. Never follow a target symlink."""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import overload

from . import terminal
from .local import DIRECTORY

PROFILE = ".config/zbs/components"
BASE = ".local/state/zbs/backups"
INACTIVE = "inactive"
LAST = BASE + "/last.json"
PENDING = BASE + "/.recovery"


def safe(root, name):
    """Reject directory links, ambiguous paths and special files."""
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not path.parts or str(path) != name:
        raise ValueError(f"Invalid target: {name}")
    current = root
    for part in path.parts[:-1]:
        current /= part
        if current.is_symlink() or (current.exists() and not current.is_dir()):
            raise ValueError(f"Unsafe parent: {current}")
    p = root / path
    if not p.is_symlink() and p.exists() and not p.is_file():
        raise ValueError(f"Expected a file or link: {p}")
    return p


def fingerprint(p):
    if p.is_symlink():
        return "link " + os.readlink(p)
    if not p.exists():
        return None
    return (
        f"{stat.S_IMODE(p.stat().st_mode):o} "
        + hashlib.sha256(p.read_bytes()).hexdigest()
    )


def state(home, paths):
    return {name: fingerprint(safe(home, name)) for name in paths}


def copy_entry(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_symlink():
        dst.symlink_to(os.readlink(src))
    else:
        shutil.copy2(src, dst)


def read_json(path):
    if path.is_symlink():
        raise ValueError(f"Unsafe metadata: {path.name}")
    data = json.loads(path.read_text())
    if not isinstance(data, dict):
        raise ValueError(f"Invalid metadata: {path.name}")
    return data


def atomic_json(path, data):
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / "metadata"
        staged.write_text(json.dumps(data, indent=2) + "\n")
        staged.chmod(0o600)
        os.replace(staged, path)


def last(home):
    path = safe(home, LAST)
    if not path.exists() and not path.is_symlink():
        return {}
    return validate_record(read_json(path))


def validate_record(data):
    if not isinstance(data.get("applied", {}), dict):
        raise ValueError("Invalid applied file record.")
    if not isinstance(data.get("origins"), dict) or not isinstance(
        data.get("files"), dict
    ):
        raise ValueError("Invalid operation record.")
    return data


def record(home, ident, files, origins, *, applied=None):
    data = {"backup": ident, "files": files, "origins": origins}
    if applied is not None:
        data["applied"] = applied
    atomic_json(safe(home, LAST), data)


def backup(home, before, reason):
    base = safe(home, BASE + "/placeholder").parent
    base.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    base.mkdir(mode=0o700, exist_ok=True)
    if state(home, before) != before:
        raise ValueError("Targets changed after the preview. Start again.")
    folder = Path(tempfile.mkdtemp(dir=base, prefix=".pending-"))
    for name, value in before.items():
        if value is not None:
            copy_entry(safe(home, name), safe(folder, name))
    if state(folder, before) != before:
        raise ValueError("Backup verification failed. No targets changed.")
    (folder / "manifest.txt").write_text("\n".join(before) + "\n")
    previous = last(home)
    (folder / "snapshot.json").write_text(
        json.dumps(
            {
                "version": 1,
                "reason": reason,
                "files": before,
                "origins": previous.get("origins", {}),
                "applied": {
                    key: value
                    for key, value in previous.get("applied", {}).items()
                    if key in before
                },
            },
            indent=2,
        )
        + "\n"
    )
    name = datetime.now().strftime("zbs.%Y%m%d-%H%M%S-") + folder.name[9:]
    folder.rename(base / name)
    print(f"Backup: {base / name}", flush=True)
    return name


def backups(home):
    base = safe(home, BASE + "/placeholder").parent
    return sorted(
        (
            p
            for p in base.glob("*.*")
            if re.fullmatch(r"(?:zbs|ZBS)\.[a-zA-Z0-9_-]+", p.name)
            and not p.is_symlink()
            and p.is_dir()
        ),
        key=lambda p: p.stat().st_mtime_ns,
        reverse=True,
    )


@overload
def select(home: Path, ident: str) -> Path: ...


@overload
def select(home: Path, ident: None = None) -> Path | None: ...


def select(home: Path, ident: str | None = None) -> Path | None:
    """Only an interactive selection can return None on cancellation."""
    folders = {p.name: p for p in backups(home)}
    if not folders:
        raise ValueError("No zbs backups found.")
    if ident is None:
        if shutil.which("fzf") and os.isatty(0):
            pick = subprocess.run(
                ["fzf", "--no-multi", "--prompt=Restore > "],
                check=False,
                input="\n".join(describe(p) for p in folders.values()),
                text=True,
                stdout=subprocess.PIPE,
            )
            if pick.returncode:
                return None
            ident = pick.stdout.split()[0]
        else:
            print(*(describe(p) for p in folders.values()), sep="\n")
            ident = input("Backup ID (blank to cancel): ").strip()
            if not ident:
                return None
    if not isinstance(ident, str) or ident not in folders:
        raise ValueError("Unknown backup ID. Use zbs backups.")
    return folders[ident]


def preview(home, folder, before, after, detail=False):
    changes = []
    for name, new in after.items():
        old = before[name]
        if old == new:
            continue
        changes.append(name)
        action = "remove" if new is None else "create" if old is None else "replace"
        color = {"create": "green", "replace": "peach", "remove": "red"}[action]
        print("    " + terminal.paint(f"{action:8}", color) + " " + name)
        if detail and DIRECTORY not in Path(name).parents:

            def lines(root, value, name=name):
                if value is None:
                    return []
                if value.startswith("link "):
                    return [value]
                return safe(root, name).read_text(errors="replace").splitlines()

            for line in difflib.unified_diff(
                lines(home, old), lines(folder, new), "current", "proposed", lineterm=""
            ):
                print(terminal.printable(line))
    return changes


def manifest(folder, allowed):
    path = safe(folder, "manifest.txt")
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or unsafe backup manifest.")
    names = path.read_text().splitlines()
    if not names or len(set(names)) != len(names) or not set(names) <= set(allowed):
        raise ValueError("Unexpected backup manifest. Inspect the backup manually.")
    return names


def load(folder, allowed):
    names = manifest(folder, allowed)
    saved = state(folder, names)
    meta = safe(folder, "snapshot.json")
    if meta.exists() or meta.is_symlink():
        data = read_json(meta)
        if (
            data.get("version") != 1
            or data.get("files") != saved
            or not isinstance(data.get("origins", {}), dict)
            or not isinstance(data.get("applied", {}), dict)
        ):
            raise ValueError("Backup is damaged or incomplete.")
        return saved, data
    raise ValueError("Backup metadata is missing. Inspect the copies manually.")


def describe(folder):
    stamp = datetime.fromtimestamp(folder.stat().st_mtime)
    try:
        meta = safe(folder, "snapshot.json")
        if meta.exists() or meta.is_symlink():
            data = read_json(meta)
            reason = str(data["reason"])
            count = sum(value is not None for value in data["files"].values())
            if reason.startswith("before update "):
                reason = reason[:26]
            reason = terminal.printable(reason)
            if len(reason) > 64:
                reason = reason[:63] + "…"
        else:
            reason, count = "Missing metadata", "?"
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        reason, count = "Invalid metadata", "?"
    return f"{folder.name:<29}  {stamp:%Y-%m-%d %H:%M:%S}  {count!s:>5}  {reason}"


def list_backups(home, allowed, verify=False):
    folders = backups(home)
    if not folders:
        print("No zbs backups found.")
        return 0
    print(f"{'Backup ID':<29}  {'Created (local)':<19}  Files  Reason")
    failures = 0
    for folder in folders:
        print(describe(folder))
        if verify:
            try:
                load(folder, allowed)
                print("  OK")
            except (OSError, ValueError) as exc:
                failures += 1
                print(f"  REVIEW · {exc}")
    if verify:
        print(f"Verified {len(folders) - failures}/{len(folders)} backups.")
    return int(bool(failures))
