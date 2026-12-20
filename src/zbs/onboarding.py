"""The opt-in wizard coordinates discovery, preference review and installation."""

from __future__ import annotations

import io
import os
import shutil
from contextlib import redirect_stdout

from . import configuration, installer, preferences, terminal, wizard
from .components import check_exports, omitted, selected, targets
from .discovery import FRAMEWORKS, GIT, SHELL, discover
from .recommendations import recommend
from .snapshots import PROFILE, state
from .software import inventory, require_installation_host
from .workspace import Workspace

CHANGED = "Inputs changed. Run zbs onboard again to review the new plan."


def welcome():
    terminal.title("Welcome")
    available = shutil.which("chezmoi")
    if not available:
        print("  Discovery needs chezmoi for the preview.")
        print("  Choose manual setup to install chezmoi first.")
    return (
        wizard.action(
            "Choose how to start",
            [
                ("scan", "Discover my environment"),
                ("manual", "Choose components manually"),
            ],
            default="scan" if available else "manual",
        )
        == "scan"
    )


def report(found):
    terminal.title("Discover your environment")
    system, _, _, _, machine = os.uname()
    if system == "Darwin":
        system = "macOS"
    terminal.row(
        "System", f"{system} · {'Apple Silicon' if machine == 'arm64' else machine}"
    )
    for label, values in (
        ("Configuration", found.configuration),
        ("On PATH", found.commands),
        ("System, shim or dependency", found.weak),
    ):
        if values:
            terminal.row(label, ", ".join(values))
    terminal.row(
        "Homebrew", f"{len(found.formulae)} formulae · {len(found.casks)} casks"
    )
    if found.extension_error:
        terminal.row(
            "VS Code",
            "Cannot verify the extension index. Review it before selecting VS Code.",
            "!",
            "peach",
        )
    else:
        terminal.row("VS Code", f"{len(found.extensions)} user extensions")
    if found.sdks:
        terminal.section("Toolchains on disk · check PATH separately")
        for group, reason in found.sdks:
            terminal.row(group, reason)
    if found.conflicts:
        terminal.row("Links or unsafe paths", ", ".join(found.conflicts), "!", "peach")
    if (
        "Other chezmoi source" in found.configuration
        or ".config/chezmoi" in found.configuration
    ):
        terminal.row(
            "Ownership", "Check the existing chezmoi source before setup.", "!", "peach"
        )


def scan(ws):
    found = discover(ws)
    report(found)
    terminal.section("Recommended components")
    for name, item in recommend(ws.components, found).items():
        terminal.row(name, item.reason, "✓" if item.selected else "·")


def warnings(plan, found):
    for name in plan.changes:
        if plan.before[name] is not None and name in GIT:
            terminal.row("Keep personal Git", name, "!", "peach")
            wizard.action(
                "Omit Git or migrate manually. See docs/onboarding.md.",
                [("change", "Change selection")],
                default="change",
            )
            raise wizard.Back
    if set(found.configuration).intersection(GIT):
        terminal.row(
            "Git",
            "Keep ~/.gitconfig, identity, includes and private exclusions in place.",
        )
    replaced = [
        name
        for name in plan.changes
        if plan.before[name] and (name in SHELL or name.startswith(".config/zsh/"))
    ]
    frameworks = set(found.configuration).intersection(FRAMEWORKS)
    if frameworks or replaced:
        terminal.row(
            "Shell",
            ", ".join(sorted(frameworks)) or "Existing startup files",
            "!",
            "peach",
        )
        if replaced:
            terminal.row("Replace", ", ".join(replaced), "!", "peach")
        print(
            "  Plugins, prompt, aliases and SDK paths can stop working.\n"
            "  Move required lines manually to ~/.config/zbs/local/shell.zsh."
        )
    if configuration.VSCODE in plan.changes and plan.before[configuration.VSCODE]:
        print(
            "  VS Code will replace settings.json. Only selected compatible differences\n"
            "  and existing local overrides carry over. Keep other settings manually."
        )


def review(plan, found, kept):
    warnings(plan, found)
    choices = preferences.options(plan, found)
    if choices.manual:
        terminal.row(
            "Manual review",
            "Cannot parse settings.json safely. Keep your settings manually before replacement.",
            "!",
            "peach",
        )
    if not choices.labels:
        return choices.select(plan.ws.home, plan.local, set())
    menu = wizard.Menu(choices.labels, kept.intersection(choices.labels), 0)
    step = "summary"
    while True:
        if step == "summary":
            terminal.title("Keep your preferences")
            terminal.row(
                "VS Code",
                f"{len(choices.settings)} compatible differences · {len(choices.extensions)} extra extensions",
            )
            terminal.row(
                "Homebrew", f"{len(choices.packages)} additional formulae and casks"
            )
            step = wizard.action(
                "Personal lists on this Mac",
                [("choose", "Review"), ("skip", "Skip migration")],
                default="choose",
                back=True,
            )
        if step == "choose":
            try:
                wizard.checklist(
                    "Keep your preferences",
                    menu,
                    {},
                    ["Space selects a preference. M clears all."],
                )
            except wizard.Back:
                step = "summary"
                continue
            finally:
                kept.difference_update(choices.labels)
                kept.update(menu.enabled)
        return choices.select(
            plan.ws.home, plan.local, menu.enabled if step == "choose" else set()
        )


def confirm(plan):
    before = dict(plan.before)
    changes = [(name, value) for name, value in plan.after if before[name] != value]
    replaced = [name for name, _ in changes if before[name]]
    brew = sum(line.startswith("brew ") for line in plan.software.brewfile)
    casks = len(plan.software.brewfile) - brew
    settings, extensions, packages = plan.preferences.counts
    while True:
        terminal.title("Your installation plan")
        terminal.row(
            "Components", f"{len(plan.groups)} selected · " + ", ".join(plan.groups)
        )
        terminal.row(
            "Software",
            f"{plan.software.reused} package entries reused · {brew} new formulae · {casks} new casks · {len(plan.software.missing_extensions)} new extensions",
        )
        terminal.row(
            "Save locally",
            f"{settings} settings · {extensions} installed extensions · {packages} installed packages",
        )
        terminal.row(
            "Configuration",
            f"{len(changes) - len(replaced)} new · {len(replaced)} to replace",
        )
        if replaced:
            terminal.row("Check replacement", ", ".join(replaced), "!", "peach")
        terminal.row(
            "Recovery",
            "Back up files and local changes before installation. Software stays installed.",
        )
        action = wizard.action(
            "Close VS Code before installation",
            [("review", "Review changes"), ("install", "Install")],
            back=True,
        )
        if action == "install":
            if plan.startup and not wizard.confirm(
                "Have you preserved the SDK settings outside the listed files?",
                "Replace",
            ):
                raise wizard.Cancelled
            return
        for label in plan.preferences.labels:
            terminal.row("Save locally", label)
        for name, _ in changes:
            terminal.row("Replace" if before[name] else "Create", name)
        for line in plan.software.brewfile:
            name = line.split('"')[1]
            if (line.split()[0], name) not in plan.local.packages:
                terminal.row("Install", name)
        for ext in plan.software.missing_extensions:
            if ext not in plan.local.extensions:
                terminal.row("Install extension", ext)
        if plan.local.packages or plan.local.extensions:
            terminal.row("Review personal lists", "~/.config/zbs/local/")


def verify_inventory(ws, found, plan):
    current = Workspace(ws.root, ws.home)
    if discover(current) != found or targets(current, plan.groups) != list(plan.names):
        raise ValueError(CHANGED)
    check_exports(current)
    with redirect_stdout(io.StringIO()):
        software = inventory(
            current, plan.groups, plan.names, plan.local, detected=found
        )
    if software != plan.software:
        raise ValueError(CHANGED)


def onboard(ws):
    found = discover(ws)
    suggestions = recommend(ws.components, found)
    if PROFILE in found.conflicts:
        raise ValueError("Unsafe component selection. Check ~/.config/zbs/components.")
    profile = state(ws.home, [PROFILE])
    current = selected(ws)  # Also enforces the legacy selection guard.
    saved = current if profile[PROFILE] else []
    initial = saved or [key for key, item in suggestions.items() if item.selected]
    labels = {
        key: ("Suggested · " if saved and key not in saved and item.selected else "")
        + item.reason
        for key, item in suggestions.items()
    }
    menu = wizard.Menu(list(ws.components), set(initial))
    kept = set()
    reviewed = {}
    start = True
    while True:
        if start:
            report(found)
            wizard.action(
                "Discovery complete", [("continue", "Continue")], default="continue"
            )
        start = False
        try:
            wizard.checklist(
                "Recommended components",
                menu,
                labels,
                [
                    "Current selection · suggestions are optional"
                    if saved
                    else "Change the suggested selection if necessary.",
                    "Enter allows zbs to read selected configs",
                    "and local overrides for the preview.",
                ],
            )
        except wizard.Back:
            start = True
            continue
        groups = [name for name in menu.names if name in menu.enabled]
        if "vscode" in groups and found.extension_error:
            wizard.action(
                "Check the VS Code extension index or omit VS Code.",
                [("change", "Change selection")],
                default="change",
            )
            continue
        skipped = omitted(ws, groups, "paths")
        blocked = [
            name
            for name in found.conflicts
            if not any(name == root or name.startswith(root + "/") for root in skipped)
        ]
        if blocked:
            terminal.row("Ownership conflict", ", ".join(blocked), "!", "peach")
            wizard.action(
                "Keep existing links. Omit affected components or cancel.",
                [("change", "Change selection")],
                default="change",
            )
            continue
        if any("yadm/repo.git" in name for name in found.configuration):
            raise ValueError(
                "Existing yadm repository. Check file ownership manually before setup."
            )
        require_installation_host()
        if not shutil.which("brew") or not shutil.which("chezmoi"):
            raise ValueError(
                "The exact preview needs Homebrew and chezmoi. "
                "For manual setup, run ./install.sh setup. See docs/onboarding.md."
            )
        installer.source_check(ws)
        if state(ws.home, [PROFILE]) != profile:
            raise ValueError(CHANGED)
        with configuration.plan(ws, groups) as baseline:
            # Back can change the component set. Never carry a check mark
            # over to a different value in a previously reviewed file.
            for name, value in baseline.before.items():
                if reviewed.setdefault(name, value) != value:
                    raise ValueError(CHANGED)
            while True:
                try:
                    edits = review(baseline, found, kept)
                except wizard.Back:
                    break
                baseline.verify()
                plan = installer.prepare_plan(
                    ws, groups, True, False, preferences=edits, detected=found
                )
                if plan is None or any(
                    dict(plan.before)[n] != v for n, v in baseline.before.items()
                ):
                    raise ValueError(CHANGED)
                try:
                    confirm(plan)
                except wizard.Back:
                    if (
                        not edits.writes
                        and not preferences.options(baseline, found).labels
                    ):
                        break
                    continue
                verify_inventory(ws, found, plan)
                installer.apply_plan(ws, plan)
                return
