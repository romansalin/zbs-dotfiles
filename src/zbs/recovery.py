"""Recover a file operation from a verified snapshot and a private staging area."""

import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import snapshots as s
from . import terminal, wizard
from .components import selected
from .local import DIRECTORY, ensure_directory
from .workspace import Workspace


def applied_files(ws, previous):
    """Recognize only confirmed render fingerprints, including older installs."""
    baseline = previous.get("applied", {})
    if "applied" not in previous and isinstance(previous.get("backup"), str):
        # Older installations recorded only the exact files. A restore or undo
        # can contain arbitrary edits and cannot establish a trusted base.
        try:
            backup = s.select(ws.home, previous["backup"])
            _, meta = s.load(backup, allowed_paths(ws))
        except (OSError, ValueError):
            pass
        else:
            if meta.get("reason") == "before install" or str(
                meta.get("reason")
            ).startswith("before update "):
                baseline = previous["files"]
    if not isinstance(baseline, dict):
        raise ValueError("Invalid applied file record.")
    return dict(baseline)


def allowed_paths(ws):
    # Imported preferences are recoverable, never chezmoi-managed.
    return ws.paths + [
        s.PROFILE,
        *(
            str(DIRECTORY / name)
            for name in ("vscode.json", "packages.txt", "extensions.txt", "theme.json")
        ),
    ]


@contextmanager
def guidance(home, ident):
    """Always give the backup ID for this attempt, even if undo points elsewhere."""
    try:
        yield
    except (Exception, KeyboardInterrupt):
        if pending(home):
            print(
                "File changes interrupted. Run ./install.sh --recover.", file=sys.stderr
            )
        else:
            print(
                f"To review file recovery, run ./install.sh --restore {ident}.",
                file=sys.stderr,
            )
        print("Packages and source history are outside file recovery.", file=sys.stderr)
        raise


def pending(home):
    return s.safe(home, s.PENDING + "/operation.json").parent.is_dir()


def stage(home, ident, folder, desired, origins, *, applied=None):
    """Publish a complete recovery journal before the first target write."""
    base = s.safe(home, s.PENDING + "/operation.json").parent
    if base.exists():
        raise ValueError("Recovery pending. Run ./install.sh --recover first.")
    with tempfile.TemporaryDirectory(dir=base.parent) as tmp:
        staged = Path(tmp) / "recovery"
        staged.mkdir(mode=0o700)
        for name, value in desired.items():
            if value is not None:
                s.copy_entry(s.safe(folder, name), s.safe(staged, name))
        if s.state(staged, desired) != desired:
            raise ValueError("Restore source changed. Preview again.")
        s.atomic_json(
            staged / "operation.json",
            {
                "version": 1,
                "backup": ident,
                "files": desired,
                "origins": origins,
                "previous": s.last(home),
                "applied": applied,
                "done": [],
            },
        )
        staged.rename(base)


def clear(folder):
    # Retire the journal atomically. A crash during cleanup cannot reactivate it.
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        folder.rename(Path(tmp) / "finished")


def ensure_parents(home, target):
    """Use the same private directory modes for installation, sync and recovery."""
    if target.parent == home / DIRECTORY:
        ensure_directory(home)
        return
    private = {"Library", "Library/Application Support/Code", ".config/zbs"}
    for parent in reversed(target.relative_to(home).parents):
        if parent.parts:
            (home / parent).mkdir(
                mode=0o700 if str(parent) in private else 0o755, exist_ok=True
            )


def _write(home, source, name, old, new):
    target = s.safe(home, name)
    if s.fingerprint(target) != old:
        raise ValueError(f"Target changed during recovery: {name}")
    if new is None:
        target.unlink()
        return
    ensure_parents(home, target)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / "entry"
        s.copy_entry(s.safe(source, name), staged)
        if s.fingerprint(staged) != new or s.fingerprint(s.safe(home, name)) != old:
            raise ValueError(f"File changed during recovery: {name}")
        os.replace(staged, target)


def apply_preferences(home, paths, before, after):
    """Write from the verified journal so an interruption can resume or roll back."""
    folder = s.safe(home, s.PENDING + "/operation.json").parent
    for name in paths:
        _write(home, folder, name, before[name], after[name])
        before[name] = after[name]


def finish(home, allowed, mode=None, *, initial=False):
    journal = s.safe(home, s.PENDING + "/operation.json")
    folder = journal.parent
    if not folder.exists():
        print("No interrupted recovery.")
        return
    if mode == "dismiss":
        # Dismiss must also work for an incomplete or malformed journal.
        identity = folder.stat()
        contents = s.fingerprint(journal)
        if wizard.confirm(
            "Keep the current files and discard the pending recovery?", "Discard"
        ):
            current_journal = s.safe(home, s.PENDING + "/operation.json")
            if folder.stat() != identity or s.fingerprint(current_journal) != contents:
                raise ValueError("Recovery inputs changed. Preview again.")
            clear(folder)
        return
    op = s.read_json(journal)
    backup_id = op.get("backup")
    if (
        op.get("version") != 1
        or not isinstance(backup_id, str)
        or not isinstance(op.get("files"), dict)
        or not isinstance(op.get("origins"), dict)
        or not isinstance(op.get("done"), list)
        or not isinstance(op.get("previous"), dict)
        or (op.get("applied") is not None and not isinstance(op["applied"], dict))
        or any(
            not isinstance(name, str) or name not in op["files"] for name in op["done"]
        )
        or not isinstance(op.get("rollback", False), bool)
    ):
        raise ValueError("Invalid recovery journal.")
    if op["previous"]:
        s.validate_record(op["previous"])
    original = s.select(home, backup_id)
    before, metadata = s.load(original, allowed)
    after = op["files"]
    if before.keys() != after.keys() or s.state(folder, after) != after:
        raise ValueError("Recovery data is incomplete. Inspect the backup.")
    current = s.state(home, before)
    changed = [k for k in before if before[k] != after[k]]
    if not initial:
        record = s.last(home)
        terminal.title("Interrupted recovery")
        terminal.row(
            "Restored",
            f"{sum(current[k] == after[k] for k in changed)} / {len(changed)} paths",
        )
        terminal.row("Before recovery", original.name)
    for name, value in current.items():
        expected = before if op.get("rollback") else after
        if value not in (before[name], after[name]) or (
            name in op["done"] and value != expected[name]
        ):
            raise ValueError(
                f"Personal change detected: {name}. Save your edit before recovery or use --recover --dismiss."
            )
    if mode is None:
        mode = wizard.action(
            "Recovery options",
            [
                ("rollback", "Roll back interrupted recovery"),
                ("resume", "Resume recovery"),
            ],
        )
    rollback = mode == "rollback"
    source, target = (original, before) if rollback else (folder, after)
    if not initial:
        s.preview(home, source, current, target)
        if not wizard.confirm("Apply these file changes?", "Apply"):
            return
        # A prompt can stay open while an editor or another recovery runs.
        # Recheck the whole plan before changing even its first path.
        if (
            s.read_json(s.safe(home, s.PENDING + "/operation.json")) != op
            or s.select(home, backup_id) != original
            or s.last(home) != record
            or s.load(original, allowed) != (before, metadata)
            or s.state(folder, after) != after
            or s.state(home, before) != current
        ):
            raise ValueError("Recovery inputs changed. Preview again.")
    if bool(op.get("rollback")) != rollback:
        op.update(rollback=rollback, done=[])
        s.atomic_json(journal, op)
    # Change the selection last, after all files and links are in place.
    for name in sorted(changed, key=lambda k: k == s.PROFILE):
        if current[name] != target[name]:
            _write(home, source, name, current[name], target[name])
        if name not in op["done"]:
            op["done"].append(name)
            s.atomic_json(journal, op)
    if s.state(home, target) != target:
        raise ValueError("Recovery verification failed.")
    if rollback:
        previous = op["previous"]
        if previous:
            s.atomic_json(s.safe(home, s.LAST), previous)
        else:
            s.safe(home, s.LAST).unlink(missing_ok=True)
    elif changed:
        s.record(home, original.name, target, op["origins"], applied=op.get("applied"))
    elif metadata.get("reason") == "before install" and op.get("applied"):
        # A verified no-op install refreshes the baseline without inventing an undo.
        previous = op["previous"] or {"files": {}, "origins": {}}
        applied = {**previous.get("applied", {}), **op["applied"]}
        if applied != previous.get("applied"):
            s.atomic_json(s.safe(home, s.LAST), dict(previous, applied=applied))
    clear(folder)
    if not initial:
        print("Recovery complete. Open a new terminal tab.")


def restore(home, folder, allowed, detail=False, *, undo=False, root=None):
    if folder is None:
        return
    saved, meta = s.load(folder, allowed)
    record = s.last(home)
    before = s.state(home, saved)
    terminal.title(f"{'Undo with' if undo else 'Restore'} {folder.name}")
    with tempfile.TemporaryDirectory(prefix="zbs-restore-") as tmp:
        source = Path(tmp)
        for name, value in saved.items():
            if value is not None:
                s.copy_entry(s.safe(folder, name), s.safe(source, name))
        if s.state(source, saved) != saved:
            raise ValueError("Backup changed during preview.")
        inactive = (
            s.PROFILE in saved
            and saved[s.PROFILE] is None
            and meta.get("reason") == "before install"
        )
        if inactive:
            profile = source / s.PROFILE
            profile.parent.mkdir(parents=True, exist_ok=True)
            profile.write_text(s.INACTIVE + "\n")
            saved[s.PROFILE] = s.fingerprint(profile)
        if saved.get(s.PROFILE) is not None:
            if root is None:
                raise ValueError(
                    "Cannot validate the saved component selection without a source."
                )
            try:
                selected(Workspace(root, source))
            except ValueError:
                raise ValueError(
                    "The saved component selection is incompatible with this source. Use zbs update --rollback for the last update."
                ) from None
        if not s.preview(home, source, before, saved, detail):
            print("No changes.")
            return
        if inactive:
            print("zbs will be inactive. Run ./install.sh to select components again.")
        elif s.PROFILE in saved and saved[s.PROFILE] is None:
            print(
                "This restores a previous setup without a profile. Review chezmoi diff before applying."
            )
        if undo:
            previous = record["files"]
            edits = [
                k
                for k in saved
                if k in previous and before[k] != previous[k] and before[k] != saved[k]
            ]
            if edits and not wizard.confirm(
                "Keep a backup and replace later edits to " + ", ".join(edits) + "?",
                "Replace",
            ):
                return
        print(
            "zbs saves your current files first. Packages and Git history stay unchanged."
        )
        if not wizard.confirm(
            f"Restore {folder.name} and make the changes above?", "Restore"
        ):
            return
        if s.last(home) != record or pending(home):
            raise ValueError("Recovery inputs changed. Preview again.")
        ident = s.backup(home, before, "before undo" if undo else "before restore")
        # Do not promote restored user edits to a trusted render baseline.
        applied = {k: v for k, v in record.get("applied", {}).items() if k not in saved}
        applied.update({k: v for k, v in meta.get("applied", {}).items() if k in saved})
        # A sync snapshot does not change the selection or its original backups.
        selection = meta if s.PROFILE in saved else record
        stage(home, ident, source, saved, selection.get("origins", {}), applied=applied)
    finish(home, allowed, "resume", initial=True)
    print("Restored. Open a new terminal tab.")


def undo(ws, allowed, detail=False):
    home = ws.home
    row = s.last(home)
    if not isinstance(row.get("backup"), str):
        raise ValueError(
            "No completed operation to undo. Choose a backup with zbs restore."
        )
    restore(
        home, s.select(home, row["backup"]), allowed, detail, undo=True, root=ws.root
    )


def component_files(ws, name):
    roots = ws.components[name].get("paths", [])
    return [
        path
        for path in ws.paths
        if any(path == r or path.startswith(r + "/") for r in roots)
    ]


def removed_files(ws, groups, requested, menu):
    """Offer originals only for exclusive file targets with a recorded origin."""
    profile = s.safe(ws.home, s.PROFILE)
    removed = set(selected(ws)) - set(groups) if profile.exists() else set()
    explicit = (
        {x.strip() for x in requested.split(",")} if requested is not None else set()
    )
    if not explicit <= removed:
        raise ValueError("Only deselected components can be restored.")
    if not explicit and not menu:
        return {}
    origins = s.last(ws.home).get("origins", {})
    sources = {}
    for name in sorted(removed):
        if requested is not None and name not in explicit:
            continue
        paths = component_files(ws, name)
        ident = origins.get(name)
        if not paths or not isinstance(ident, str):
            if name in explicit:
                raise ValueError(f"No separate original settings recorded for {name}.")
            if paths:
                print(f"  {name}: keeping files. No original settings recorded.")
            continue
        try:
            folder = s.select(ws.home, ident)
            saved, _ = s.load(folder, allowed_paths(ws))
            owned = [p for p in paths if p in saved]
            if not owned:
                raise ValueError("No verified originals.")
        except (OSError, ValueError) as exc:
            if name in explicit:
                raise ValueError(f"Cannot restore {name}: {exc}") from exc
            print(f"  {name}: keeping files. Original backup unavailable.")
            continue
        if name not in explicit:
            choice = wizard.action(
                f"Remove {name} from the selection",
                [
                    ("keep", "Keep settings and stop managing these files"),
                    ("restore", "Restore previous settings"),
                ],
                default="keep",
            )
            if choice == "keep":
                continue
        print(f"  Restore {name} from {ident}. Installed software stays in place.")
        for p in owned:
            sources[p] = (folder, saved[p])
    return sources


def add_originals(folder, sources):
    for name, (source, value) in sources.items():
        if value is not None:
            s.copy_entry(s.safe(source, name), s.safe(folder, name))
    if s.state(folder, sources) != {k: v[1] for k, v in sources.items()}:
        raise ValueError("Original settings changed. Preview again.")


def origins_after_install(ws, groups, ident, restored):
    """Keep the first backup until the user restores that component."""
    origins = s.last(ws.home).get("origins", {})
    for name in ws.components:
        paths = component_files(ws, name)
        if restored.intersection(paths):
            origins.pop(name, None)
        elif name in groups and paths:
            origins.setdefault(name, ident)
    return origins
