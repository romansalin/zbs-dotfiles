"""Preview and apply local palette choices through the verified recovery journal."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

from . import palette, recovery, terminal, transaction, wizard
from . import snapshots as s
from .configuration import plan
from .installer import render_again, source_check
from .local import DIRECTORY, Local, digest, inputs, settings, theme_settings

PREFERENCE = str(DIRECTORY / "theme.json")
APPS = {
    "iterm": "iTerm2",
    "starship": "Starship",
    "nvim": "Neovim",
    "vscode": "VS Code",
    "zbs": "zbs menu",
}


def swatch(name):
    colors = palette.colors(name)
    label = palette.NAMES[name].ljust(11)
    if (
        not sys.stdout.isatty()
        or "NO_COLOR" in os.environ
        or os.getenv("TERM") == "dumb"
    ):
        return f"{label}  #{colors['base']}  #{colors['text']}  #{colors['blue']}"
    bg = palette.rgb(colors["base"])
    sample = [
        ("blue", "  ~/project  "),
        ("mauve", "main  "),
        ("green", "❯  "),
        ("text", "zbs  "),
        ("peach", "●  "),
    ]
    return (
        label
        + f"  \033[48;2;{bg}m"
        + "".join(
            f"\033[38;2;{palette.rgb(colors[role])}m{text}" for role, text in sample
        )
        + "\033[0m"
    )


def available(current, excluded):
    apps = []
    for app, path in palette.TARGETS.items():
        if app in excluded or (path and path not in current.owners):
            continue
        if app == "vscode" and "workbench.colorTheme" in settings(current.local.vscode):
            terminal.row(APPS[app], "Keep personal color theme")
        elif path and current.before[path] is None:
            terminal.row(APPS[app], "Missing file. Run zbs plan first.")
        elif path and current.before[path] != current.after[path]:
            terminal.row(APPS[app], "Keep local edits. Review with zbs diff.")
        else:
            apps.append(app)
    return apps


def verified_preference(proposed):
    expected = "600 " + digest(proposed.local.theme)
    if s.fingerprint(s.safe(proposed.folder, PREFERENCE)) != expected:
        raise ValueError("Theme preference changed. Preview again.")
    return expected


def apply(current, proposed, paths, record, preference):
    ws = current.ws
    source_check(ws)
    current.verify()
    if (
        transaction.pending(ws)
        or recovery.pending(ws.home)
        or s.last(ws.home) != record
    ):
        raise ValueError("Operation changed. Preview the theme again.")
    with tempfile.TemporaryDirectory() as tmp:
        if (
            render_again(
                ws,
                Path(tmp),
                current.groups,
                list(current.owners),
                proposed.local,
                original=current.local,
            )
            != proposed.after
        ):
            raise ValueError("Theme sources changed. Preview again.")
    current.verify_inputs()
    before = {name: current.before[name] for name in paths}
    before[PREFERENCE] = preference
    desired = {name: proposed.after[name] for name in paths}
    desired[PREFERENCE] = verified_preference(proposed)
    applied = recovery.applied_files(ws, record)
    applied.update({name: desired[name] for name in paths})
    ident = s.backup(ws.home, before, "before theme")
    with recovery.guidance(ws.home, ident):
        recovery.stage(
            ws.home,
            ident,
            proposed.folder,
            desired,
            record.get("origins", {}),
            applied=applied,
        )
        current.verify_inputs()
        recovery.finish(ws.home, recovery.allowed_paths(ws), "resume", initial=True)
    print(
        "Theme saved. Reopen the affected apps and terminal tabs. Use zbs undo to reverse this change."
    )


def run(ws, args):
    terminal.title("Appearance")
    name = args.palette
    if not name:
        for key in palette.NAMES:
            print("  " + swatch(key))
        if args.preview or not wizard.interactive():
            return 0
        name = wizard.action("Choose a palette", list(palette.NAMES.items()))
    print("  " + swatch(name))
    with plan(ws) as current:
        choices = theme_settings(current.local.theme)
        apps = available(current, args.exclude)
        if not apps:
            print("  No eligible applications.")
            return 0
        if wizard.interactive() and not args.preview:
            menu = wizard.Menu(apps, set(apps), 0)
            try:
                wizard.checklist(
                    "Appearance",
                    menu,
                    {a: APPS[a] for a in apps},
                    ["Space toggles applications. Enter reviews."],
                )
            except wizard.Back:
                return 0
            apps = [app for app in apps if app in menu.enabled]
        changed = []
        for app in apps:
            old = choices.get(app, "mocha")
            if old != name:
                terminal.row(APPS[app], f"{palette.NAMES[old]} → {palette.NAMES[name]}")
                choices[app] = name
                changed.append(app)
        if not changed:
            print("  No changes.")
            return 0
        data = (json.dumps(choices, sort_keys=True, indent=2) + "\n").encode()
        current.verify_inputs()
        local = Local.parse({**inputs(ws.home), "theme.json": data})
        with plan(ws, current.groups, local) as proposed:
            paths = [palette.TARGETS[app] for app in changed if palette.TARGETS[app]]
            for path in paths:
                if current.after[path] == proposed.after[path]:
                    raise ValueError(
                        f"No palette change in {path}. Review the template."
                    )
                print("    " + path)
            verified_preference(proposed)
            print("    " + PREFERENCE)
            if args.preview:
                return 0
            record = s.last(ws.home)
            preference = s.fingerprint(s.safe(ws.home, PREFERENCE))
            if wizard.confirm("Back up and apply these colors on this Mac?", "Apply"):
                apply(current, proposed, paths, record, preference)
    return 0
