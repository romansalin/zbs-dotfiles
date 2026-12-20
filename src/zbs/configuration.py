"""Read-only plans shared by inspection, synchronization and upgrades."""

from __future__ import annotations

import difflib
import json
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from . import recovery, terminal
from . import snapshots as s
from .components import packages, selected, targets
from .installer import render, render_again
from .local import Local, settings
from .software import extension_lists, personal_packages
from .stacks import Tools
from .workspace import Workspace, output

VSCODE = "Library/Application Support/Code/User/settings.json"
LABELS = {
    "shell": "Shell",
    "git": "Git",
    "vscode": "VS Code",
    "nvim": "Neovim",
    "ai": "AI skills",
}
UPDATE = s.BASE + "/update.json"


def version(text):
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    return match[1] if match else None


def revision(ws):
    try:
        ws.require_repository()
        return output(
            "git", "-C", ws.root, "rev-parse", "HEAD", stderr=subprocess.DEVNULL
        )
    except (ValueError, OSError, subprocess.SubprocessError):
        return None


def owners(ws, groups):
    if not groups:
        raise ValueError("zbs is inactive. Run zbs setup.")
    mapping = {
        name: key for key in groups for name in recovery.component_files(ws, key)
    }
    return {name: mapping.get(name, "shell") for name in targets(ws, groups)}


@dataclass(frozen=True)
class Plan:
    ws: Workspace
    groups: list[str]
    local: Local
    folder: Path
    before: dict
    after: dict
    owners: dict

    @property
    def changes(self):
        return [name for name in self.owners if self.before[name] != self.after[name]]

    def verify_inputs(self):
        self.local.verify(self.ws.home)
        if s.state(self.ws.home, self.before) != self.before:
            raise ValueError("Targets changed. Preview again.")

    def verify(self):
        self.verify_inputs()
        if targets(self.ws, self.groups) != list(self.owners):
            raise ValueError("Target selection changed. Preview again.")
        with tempfile.TemporaryDirectory() as tmp:
            if (
                render_again(
                    self.ws, Path(tmp), self.groups, list(self.owners), self.local
                )
                != self.after
            ):
                raise ValueError("Source changed. Preview again.")
        self.verify_inputs()


@contextmanager
def plan(ws, groups=None, local=None):
    groups = selected(ws) if groups is None else groups
    mapping = owners(ws, groups)
    local = local or Local.load(ws.home)
    names = list(mapping)
    before = s.state(ws.home, [*names, s.PROFILE])
    with tempfile.TemporaryDirectory(prefix="zbs-plan-") as tmp:
        folder = Path(tmp)
        after = render(ws, folder, groups, names, local)
        yield Plan(
            ws,
            groups,
            local,
            folder,
            before,
            after,
            mapping,
        )


def lines(root, name):
    path = s.safe(root, name)
    if path.is_symlink():
        return ["link " + os.readlink(path)]
    return (
        path.read_bytes().decode(errors="replace").splitlines(keepends=True)
        if path.exists()
        else []
    )


def printable(text):
    return "".join(c if c.isprintable() else "?" for c in text)


def difference(left, right, name, *, old="expected", new="local", private=False):
    """Compare original lines before hiding values, so redaction cannot hide a change."""
    a, b = lines(left, name), lines(right, name)
    left_id, right_id = (s.fingerprint(s.safe(root, name)) for root in (left, right))
    if left_id == right_id:
        return
    print(f"  {old}/{name} → {new}/{name}")
    if a == b:
        print("  File type, permissions or empty file changed.")
    patch = difflib.unified_diff(
        a,
        b,
        f"{old}/{name}" if left_id else "/dev/null",
        f"{new}/{name}" if right_id else "/dev/null",
        n=3 if private else 0,
    )
    for index, line in enumerate(patch):
        color = {"+": "green", "-": "red", "@": "teal"}.get(line[:1], "mauve")
        if index > 1 and line[0] in "+- " and not private:
            # Only expose known scalar preferences. Local lines can contain anything.
            if not re.fullmatch(
                r'[+ -]\s*"(?:editor|terminal\.integrated)\.(?:fontSize|lineHeight|fontLigatures|formatOnSave|tabSize)"\s*:\s*(?:true|false|\d{1,3}),?\s*',
                line,
            ):
                line = line[0] + "[private line]\n"
        print(terminal.paint(printable(line.rstrip("\n")), color))
        if not line.endswith("\n"):
            print(r"\ No newline at end of file")


def diff(p, component, private=False):
    if component and component not in p.groups:
        raise ValueError("Choose a selected component.")
    names = [n for n in p.changes if not component or p.owners[n] == component]
    if not names:
        print("In sync.")
    for name in names:
        difference(p.folder, p.ws.home, name, private=private)
    if names and not private:
        print("Values hidden. Use zbs diff --private only in a private terminal.")


def override_counts(p):
    local = p.local
    counts = {
        "shell": int(local.fingerprints[2] != "absent")
        + int((p.ws.home / ".config/zsh/local.zsh").is_file()),
        "git": int(local.fingerprints[1] != "absent"),
        "vscode": len(settings(local.vscode)) + len(local.extensions),
    }
    return {
        g: counts.get(g, 0) + (len(local.packages) if g == "shell" else 0)
        for g in p.groups
    }


def software(p):
    """Use local installation records. Do not start Homebrew, VS Code or SDKs."""
    tools = Tools(p.ws.home)
    prefix = tools.prefix
    have = set()
    if prefix:
        for directory in ("Cellar", "opt"):
            have.update(
                path.name for path in (prefix / directory).glob("*") if path.is_dir()
            )
    skip = tools.exclusions(p.groups, have)

    def missing(kind, name, app=None):
        if kind == "brew":
            return name.rsplit("/", 1)[-1] not in have
        return not (
            (app and Path(app).is_dir())
            or (prefix and (prefix / "Caskroom" / name).is_dir())
        )

    catalog = list(packages(p.ws, p.groups, skip=skip))
    absent = [name for kind, name, app, _ in catalog if missing(kind, name, app)]
    extras = personal_packages(p.ws, p.groups, p.local)
    shared, personal = extension_lists(p.ws, p.groups, p.local)
    installed = set()
    if shared or personal:
        directory = p.ws.home / ".vscode/extensions"
        index = directory / "extensions.json"
        if index.is_file():
            try:
                installed = {
                    row["identifier"]["id"].lower()
                    for row in json.loads(index.read_text())
                }
            except (ValueError, KeyError, TypeError, AttributeError):
                raise ValueError("Cannot read the VS Code extension index.") from None
        else:
            installed = {
                re.split(r"-\d+\.", path.name.lower())[0]
                for path in directory.glob("*")
                if path.is_dir()
            }
    return {
        "missing_packages": absent,
        "missing_extensions": sorted(set(shared) - installed),
        "missing_personal_packages": sum(missing(*entry) for entry in extras),
        "missing_personal_extensions": len(set(personal) - installed),
    }


def status(ws, as_json):
    journal = s.safe(ws.home, UPDATE)
    pending = journal.exists() and s.read_json(journal).get("phase") != "complete"
    # A migration can leave the old selection beside the new catalog.
    # Recovery information must remain available even in that interval.
    groups = [] if pending else selected(ws)
    with plan(ws, groups) if groups else nullcontext() as current:
        report_status(ws, current, pending, as_json)


def report_status(ws, p, pending, as_json):
    project = ws.root / "pyproject.toml"
    backups = s.backups(ws.home)
    counts = override_counts(p) if p else {}
    rows = {}
    for key in counts:
        names = [n for n in p.changes if p.owners[n] == key]
        rows[key] = {
            "modified": [n for n in names if p.before[n]],
            "missing": [n for n in names if not p.before[n]],
            "overrides": counts[key],
        }
    report = {
        "version": version(project.read_text()) if project.exists() else None,
        "revision": revision(ws),
        "components": rows,
        "last_backup": backups[0].name if backups else None,
        "last_backup_time": datetime.fromtimestamp(backups[0].stat().st_mtime)
        .astimezone()
        .isoformat(timespec="seconds")
        if backups
        else None,
        "recovery_pending": recovery.pending(ws.home),
        "update_pending": pending,
        "active": None if pending else bool(p),
        **(software(p) if p else {}),
    }
    if as_json:
        print(json.dumps(report))
        return
    terminal.title("Environment status")
    for key, row in rows.items():
        drift = len(row["modified"]) + len(row["missing"])
        labels = [
            f"{v if isinstance(v, int) else len(v)} {k}" for k, v in row.items() if v
        ]
        terminal.row(
            LABELS.get(key, key),
            ", ".join(labels) or "In sync",
            "!" if drift else "●" if labels else "✓",
            "peach" if drift else "teal" if labels else "green",
        )
    if not p and not pending:
        terminal.row("Configuration", "Inactive. Run zbs setup.")
    for key in ("packages", "extensions") if p else ():
        if key == "extensions" and "vscode" not in p.groups:
            continue
        count = len(report["missing_" + key]) + report["missing_personal_" + key]
        terminal.row(
            "Homebrew" if key == "packages" else "VS Code extensions",
            f"{count} missing" if count else "In sync",
            "↑" if count else "✓",
            "peach" if count else "green",
        )
    terminal.row(
        "Configuration",
        f"{report['version'] or 'checkout'} · {(report['revision'] or 'unknown')[:12]}",
    )
    terminal.row("Last backup", report["last_backup_time"] or "None")
    if report["update_pending"] or report["recovery_pending"]:
        terminal.row(
            "Recovery pending",
            "zbs update --rollback" if report["update_pending"] else "zbs recover",
            "!",
            "red",
        )
