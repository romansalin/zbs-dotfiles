"""Append-only component and path migrations, interpreted after revision trust."""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass

from . import snapshots as s
from . import wizard
from .configuration import VSCODE, difference
from .local import DIRECTORY, project_settings, settings, unique
from .workspace import git_environment


def history(ws):
    path = ws.root / "scripts/migrations.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(), object_pairs_hook=unique)
    if (
        not isinstance(data, dict)
        or data.get("format") != 1
        or not isinstance(data.get("steps"), list)
    ):
        raise ValueError("Unsupported migration format.")
    for number, step in enumerate(data["steps"], 1):
        if (
            not isinstance(step, dict)
            or step.get("version") != number
            or step.keys() - {"version", "rename", "move", "remove", "vscode"}
        ):
            raise ValueError("Invalid migration sequence.")
        for key in ("rename", "move"):
            mapping = step.get(key, {})
            if (
                not isinstance(mapping, dict)
                or not all(isinstance(v, str) and v for v in mapping.values())
                or len(set(mapping.values())) != len(mapping)
            ):
                raise ValueError("Invalid migration map.")
        removed = step.get("remove", [])
        if not isinstance(removed, list) or not all(
            isinstance(n, str) for n in removed
        ):
            raise ValueError("Invalid component removal.")
    project_settings({}, data["steps"])
    return data["steps"]


def remap(values, mapping, remove=()):
    result = {mapping.get(k, k): v for k, v in values.items() if k not in remove}
    if len(result) != len(values.keys() - set(remove)):
        raise ValueError("Ambiguous migration. Review the mapping.")
    return result


def validate(ws):
    if "shell" not in ws.components or any(
        not re.fullmatch("[a-z0-9_-]+", key) for key in ws.components
    ):
        raise ValueError("Invalid component catalog.")
    if len(set(map(str.casefold, ws.paths))) != len(ws.paths):
        raise ValueError("Duplicate target.")
    for name in ws.paths:
        path = name.casefold()
        if (
            not name.isprintable()
            or path
            in (
                s.PROFILE,
                ".gitconfig",
                ".zsh_history",
                ".zshenv",
                ".config/zsh/local.zsh",
                ".git-credentials",
                ".netrc",
            )
            or path.startswith(
                (
                    str(DIRECTORY),
                    ".local/",
                    ".ssh/",
                    ".aws/",
                    ".codex/",
                    ".gnupg/",
                    ".git/",
                )
            )
            or path.startswith(".claude/")
            and not path.startswith(".claude/skills/")
        ):
            raise ValueError("Protected target in managed.txt.")
        # Check every path for traversal without probing inactive home directories.
        s.safe(ws.root, name)


@dataclass(frozen=True)
class Migration:
    groups: list
    paths: dict
    origins: dict

    @classmethod
    def build(cls, current, incoming):
        validate(incoming)
        previous = history(current.ws)
        steps = history(incoming)
        if steps[: len(previous)] != previous:
            raise ValueError("Migration history changed. Manual review required.")
        if "vscode" in current.groups:
            project_settings(settings(current.local.vscode), steps)
        components = {g: g for g in current.ws.components}
        paths = {n: n for n in current.ws.paths}
        for step in steps[len(previous) :]:
            print(f"  Migration {step['version']}")
            components = remap(
                components, step.get("rename", {}), step.get("remove", ())
            )
            paths = remap(paths, step.get("move", {}))
        if any(
            key != original and key not in incoming.components
            for key, original in components.items()
        ) or any(
            key != original and key not in incoming.paths
            for key, original in paths.items()
        ):
            raise ValueError("Missing migration destination.")
        groups = [g for g in incoming.components if components.get(g) in current.groups]
        if "shell" not in groups:
            raise ValueError("Cannot migrate the required shell.")
        prior = s.last(current.ws.home).get("origins", {})
        origins = {
            key: prior[old]
            for key, old in components.items()
            if key in incoming.components and old in prior
        }
        return cls(groups, paths, origins)


def merge_file(local, base, incoming):
    """Only combine nonoverlapping changes with an exact, regular-file base."""
    if any(p.is_symlink() or not p.is_file() for p in (local, base, incoming)):
        return None
    if (
        local.stat().st_mode != base.stat().st_mode
        or incoming.stat().st_mode != base.stat().st_mode
    ):
        return None
    result = subprocess.run(
        ["git", "merge-file", "-p", local, base, incoming],
        env=git_environment(),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    if result.returncode:
        return None
    return result.stdout


@dataclass
class Change:
    name: str
    kind: str
    source: str
    merged: bytes | None = None

    def resolve(self, current, incoming):
        home = current.ws.home
        target = incoming.folder / self.name
        if self.kind == "conflict":
            while True:
                choice = wizard.action(
                    f"Conflict in {self.name}",
                    [
                        ("keep", "Keep local"),
                        ("incoming", "Use incoming"),
                        ("review", "Review diff"),
                        ("private", "Review full diff including private values"),
                        ("manual", "Resolve manually and run update again"),
                    ],
                )
                if choice == "manual":
                    print(
                        "Update cancelled. Save your changes with zbs edit or zbs sync, then retry."
                    )
                    raise wizard.Cancelled
                if choice in ("review", "private"):
                    difference(
                        home,
                        incoming.folder,
                        self.name,
                        old="Mac",
                        new="incoming",
                        private=choice == "private",
                    )
                    print(
                        "Use zbs diff --private to inspect local edits before retrying."
                    )
                    continue
                self.kind = "keep local" if choice == "keep" else "use incoming"
                break
        if self.kind in ("keep local", "local only"):
            target.unlink(missing_ok=True)
            keep = self.name
            if incoming.before[self.name] is None and self.source in current.owners:
                keep = self.source
            if s.fingerprint(s.safe(home, keep)) is not None:
                s.copy_entry(s.safe(home, keep), target)
                if keep != self.name:
                    print(f"  Keep original and copy ~/{keep} → ~/{self.name}")
        elif self.merged is not None:
            target.write_bytes(self.merged)
            if self.name == VSCODE:
                settings(self.merged)
            elif self.name.endswith((".zsh", ".zshrc", ".zprofile")):
                if subprocess.call(
                    ["zsh", "-dfn", target],
                    stderr=subprocess.DEVNULL,
                    env=git_environment(),
                ):
                    raise ValueError("Merged shell syntax failed. Resolve manually.")


def classify(current, incoming, migration, baseline):
    """The live file is not evidence of what was last installed."""
    for name in incoming.owners:
        source = migration.paths.get(name, name)
        new = incoming.after[name]
        local = incoming.before[name]
        base = current.after.get(source)
        old = current.before.get(source)
        if local == new:
            continue
        if source != name:
            # Never consume or delete the old path. Review edits at either end.
            if local is not None or old != base or baseline.get(source, base) != base:
                yield Change(name, "conflict", source)
            else:
                yield Change(name, "move", source)
        elif name not in current.owners:
            yield Change(name, "added" if local is None else "conflict", name)
        elif local == base or local == baseline.get(name, base):
            yield Change(name, "upstream only", name)
        elif new == base:
            yield Change(name, "local only", name)
        elif baseline.get(name) == base and base is not None:
            merged = merge_file(
                current.ws.home / name, current.folder / name, incoming.folder / name
            )
            yield Change(
                name, "independent" if merged is not None else "conflict", name, merged
            )
        else:
            yield Change(name, "conflict", name)
