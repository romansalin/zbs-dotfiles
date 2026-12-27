"""Command-line interface for the installed package and the checkout."""

from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
from contextlib import redirect_stderr
from importlib import metadata
from pathlib import Path

from . import configuration, insights, recovery, sync, transaction, wizard
from .audit import Result, audit, report
from .check import check
from .components import selected
from .doctor import doctor
from .installer import install
from .local import ensure_directory
from .snapshots import PENDING, PROFILE, list_backups, select
from .software import confirm_extensions, require_installation_host
from .update import update
from .wizard import Cancelled
from .workspace import Workspace, run

COMMANDS = {
    "menu": "Open the main menu",
    "insights": "Find shortcuts and workflows in local Atuin history",
    "status": "Show selected files, personal settings and missing software",
    "diff": "Compare rendered settings with files on this Mac",
    "sync": "Review and synchronize selected changes",
    "theme": "Preview and choose application colors on this Mac",
    "edit": "Edit personal or shared settings",
    "onboard": "Discover tools and review personal preferences",
    "setup": "Choose components and preview installation",
    "plan": "Preview software and file changes, then exit",
    "apply": "Preview changes and ask for confirmation before installation",
    "local": "Create the personal settings directory if needed and print its path",
    "extensions": "Preview missing VS Code extensions and confirm installation",
    "cleanup": "Review developer caches and old backups",
    "backups": "List local backups",
    "restore": "Preview and restore a backup",
    "undo": "Undo the last completed file operation",
    "recover": "Resume or roll back an interrupted operation",
    "update": "Preview, apply or roll back a configuration update",
    "bench": "Measure login shell readiness and CLI startup",
    "doctor": "Test the local installation",
    "audit": "Check zbs and macOS security",
    "keys": "Open the offline cheatsheet",
    "check": "Test the source in a temporary home",
}


def version() -> str:
    try:
        return metadata.version("zbs-dotfiles")
    except metadata.PackageNotFoundError:
        project = Path(__file__).resolve().parents[2] / "pyproject.toml"
        if project.is_file():
            return configuration.version(project.read_text()) or "source checkout"
        return "source checkout"


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        prog="zbs",
        description="Run zbs for the main menu or zbs setup to choose components.",
        allow_abbrev=False,
    )
    cli.add_argument("--version", action="version", version=f"zbs {version()}")
    cli.add_argument("--source", type=Path, help="Path to a trusted zbs checkout")
    commands = cli.add_subparsers(dest="command")
    for name, text in COMMANDS.items():
        cmd = commands.add_parser(name, help=text, description=text, allow_abbrev=False)
        if name in ("plan", "apply", "extensions"):
            choice = cmd.add_mutually_exclusive_group()
            choice.add_argument(
                "--components", help="all or comma-separated names, e.g. shell,git"
            )
            choice.add_argument(
                "--select", action="store_true", help="Choose components interactively"
            )
        if name in ("plan", "apply", "setup", "restore", "update", "undo"):
            cmd.add_argument(
                "--diff",
                action="store_true",
                help="Include file contents in the preview",
            )
        if name == "onboard":
            cmd.add_argument(
                "--scan",
                action="store_true",
                help="Show local inventory and suggestions only",
            )
        if name == "update":
            cmd.add_argument(
                "--check", action="store_true", help="Fetch and inspect the source only"
            )
            cmd.add_argument(
                "--channel",
                choices=("stable", "main"),
                help="Select the latest stable tag or the main branch",
            )
            cmd.add_argument(
                "--rollback",
                action="store_true",
                help="Restore the previous revision and settings",
            )
        if name == "theme":
            from .palette import NAMES, TARGETS

            cmd.add_argument("palette", nargs="?", choices=tuple(NAMES))
            cmd.add_argument(
                "--preview",
                action="store_true",
                help="Show colors and proposed changes only",
            )
            cmd.add_argument(
                "--exclude",
                action="append",
                default=[],
                choices=tuple(TARGETS),
                help="Keep the current colors for this application",
            )
        if name == "status":
            cmd.add_argument("--json", action="store_true", help="Write a JSON report")
        if name in ("diff", "sync", "edit"):
            cmd.add_argument("component", nargs="?")
        if name == "diff":
            cmd.add_argument(
                "--private", action="store_true", help="Show private file contents"
            )
        if name == "cleanup":
            cmd.add_argument(
                "--scan",
                action="store_true",
                help="Only list candidates and estimated sizes",
            )
            cmd.add_argument(
                "--projects",
                action="store_true",
                help="Include locked node_modules trees under ~/Developer",
            )
            cmd.add_argument(
                "--docker",
                action="store_true",
                help="Include dangling images on the active local Docker engine",
            )
        if name == "restore":
            cmd.add_argument("id", metavar="ID", nargs="?")
        if name == "backups":
            cmd.add_argument(
                "--verify",
                action="store_true",
                help="Check each backup against its manifest",
            )
        if name == "recover":
            mode = cmd.add_mutually_exclusive_group()
            for option, description in (
                ("resume", "Finish the approved operation"),
                ("rollback", "Reverse the interrupted operation"),
                (
                    "dismiss",
                    "Keep current files and discard the pending file operation",
                ),
            ):
                mode.add_argument(
                    "--" + option,
                    dest="mode",
                    action="store_const",
                    const=option,
                    help=description,
                )
        if name == "setup":
            cmd.set_defaults(command="apply", select=True, components=None)
        if name in ("plan", "apply", "setup"):
            cmd.add_argument(
                "--restore-removed",
                metavar="NAMES",
                help="Restore files for removed components, e.g. git,nvim",
            )
        if name == "check":
            cmd.add_argument(
                "--render",
                action="store_true",
                help="Check rendered files without starting interactive Zsh",
            )
        if name == "bench":
            cmd.add_argument(
                "--runs",
                type=int,
                choices=range(1, 21),
                default=5,
                metavar="N",
                help="Repeat 1–20 times after the first run (default 5)",
            )
            cmd.add_argument(
                "--no-save",
                action="store_true",
                help="Leave the previous timing baseline unchanged",
            )
        if name == "doctor":
            cmd.add_argument(
                "--deep",
                action="store_true",
                help="Check selected dependencies, fonts and tool versions",
            )
        if name == "insights":
            cmd.add_argument(
                "--compare",
                action="store_true",
                help="Also read the preceding period of the same length",
            )
            cmd.add_argument(
                "--days",
                type=insights.days,
                default=30,
                help="Look back 1–365 days (default 30)",
            )
            cmd.add_argument(
                "--json", action="store_true", help="Print aggregate statistics as JSON"
            )
        if name == "audit":
            cmd.add_argument(
                "--json", action="store_true", help="Write a single JSON report"
            )
            cmd.add_argument(
                "--secrets",
                action="store_true",
                help="Scan only zbs files and history offline",
            )
    return cli


def menu_command() -> list[str]:
    """Return the same arguments a user would type at the shell prompt."""
    sections = {
        "Settings": [
            ("Status", "Check configuration and software", "status"),
            ("Diff", "Compare settings", "diff"),
            ("Sync", "Review and apply changes", "sync"),
            ("Appearance", "Choose application colors", "theme"),
            ("Edit", "Open settings", "edit"),
            ("Cleanup", "Review caches and old backups", "cleanup"),
        ],
        "Security": [
            ("Offline", "Scan zbs files and history", "audit --secrets"),
            ("Online", "Send package data and plugin IDs", "audit"),
        ],
        "Recovery": [
            ("Backups", "List and verify backups", "backups --verify"),
            ("Rollback", "Reverse the last update", "update --rollback"),
            ("Undo", "Review the last file change", "undo"),
            ("Restore", "Choose a backup to restore", "restore"),
            ("Recover", "Resume or roll back an operation", "recover"),
        ],
    }
    entries = [
        ("Cheatsheet", "Find and copy shortcuts", "keys"),
        ("Insights", "Analyze 30 days of local history", "insights"),
        ("Doctor", "Check this Mac", "doctor"),
        ("Update", "Fetch and preview changes", "update"),
        ("Components", "Choose tools and preview setup", "setup"),
        ("Bench", "Time interactive startup", "bench"),
        ("Settings", "Status, diff, sync and edit", ""),
        ("Security", "Offline scan or online audit", ""),
        ("Recovery", "Backups, undo and restore", ""),
    ]
    cursor = 0
    while True:
        cursor = wizard.pick("Main menu", entries, cursor)
        label, _, command = entries[cursor]
        if command:
            return command.split()
        options = sections[label]
        try:
            index = wizard.pick(label, options, 0, back=True)
        except Cancelled:
            continue
        return options[index][2].split()


def dispatch(ws: Workspace, args: argparse.Namespace) -> int:
    action = args.command
    if action == "onboard" and args.scan:
        from .onboarding import scan

        scan(ws)
        return 0
    if action == "onboard" and not wizard.interactive():
        raise ValueError("Use an interactive terminal or run zbs onboard --scan.")
    if action == "bench":
        from .bench import run as benchmark

        return benchmark(ws, args.runs, not args.no_save)
    if action == "local":
        print(ensure_directory(ws.home))
        return 0
    if action == "insights":
        return insights.run(ws, args.days, args.json, args.compare)
    if action == "status":
        configuration.status(ws, args.json)
        return 0
    if action == "cleanup":
        from .cleanup import run as cleanup

        return cleanup(ws, args)
    if action == "diff":
        with configuration.plan(ws) as current:
            configuration.diff(current, args.component, args.private)
        return 0
    allowed = recovery.allowed_paths(ws)
    if action == "update" and args.rollback:
        if args.diff or args.check or args.channel:
            raise ValueError("Use --rollback alone.")
        transaction.recover(ws, "rollback")
        return 0
    if action in (
        "theme",
        "apply",
        "onboard",
        "recover",
        "edit",
        "sync",
        "update",
        "restore",
        "extensions",
        "undo",
    ) and transaction.pending(ws):
        if action == "recover":
            transaction.recover(ws, args.mode)
            return 0
        raise ValueError(
            "Interrupted update. Run ./install.sh --recover or zbs update --rollback."
        )
    if action == "recover":
        recovery.finish(ws.home, allowed, args.mode)
        return 0
    if action in (
        "theme",
        "apply",
        "onboard",
        "edit",
        "sync",
        "update",
        "restore",
        "extensions",
        "undo",
    ) and recovery.pending(ws.home):
        if action == "apply" and args.select:
            recovery.finish(ws.home, allowed)
            return 0
        raise ValueError("Interrupted recovery. Run ./install.sh --recover first.")
    if action == "onboard" or (
        action == "apply"
        and args.select
        and wizard.interactive()
        and not args.restore_removed
        and not args.diff
        and not (ws.home / PROFILE).exists()
    ):
        from .onboarding import onboard, welcome

        if action == "onboard" or welcome():
            onboard(ws)
            return 0
    if action in ("apply", "extensions"):
        require_installation_host()
    if action == "theme":
        from .theme import run as theme

        return theme(ws, args)
    if action == "doctor":
        return doctor(ws, args.deep)
    if action == "audit":
        return audit(ws, args.secrets, args.json)
    if action == "sync":
        sync.sync(ws, args.component)
    elif action == "edit":
        sync.edit(ws, args.component)
    elif action == "backups":
        return list_backups(ws.home, allowed, args.verify)
    elif action == "restore":
        recovery.restore(
            ws.home, select(ws.home, args.id), allowed, args.diff, root=ws.root
        )
    elif action == "undo":
        recovery.undo(ws, allowed, args.diff)
    elif action == "update":
        update(ws, args.diff, check=args.check, channel=args.channel)
    elif action == "check":
        check(ws, COMMANDS, render_only=args.render)
    elif action == "keys":
        run("open", ws.root / "docs/keys.html")
    else:
        if (
            action == "extensions"
            and not args.select
            and args.components is None
            and not (ws.home / PROFILE).exists()
        ):
            raise ValueError(
                "No saved selection. Use --select or --components vscode to choose extensions."
            )
        groups = selected(ws, args.components, args.select)
        if not groups:
            raise ValueError(
                "zbs is inactive. Choose components with --select or --components."
            )
        if action == "extensions":
            confirm_extensions(ws, groups)
        else:
            install(
                ws,
                groups,
                action == "apply",
                args.diff,
                args.restore_removed,
                args.select,
            )
    return 0


def main(argv: list[str] | None = None) -> int:
    cli = parser()
    argv = sys.argv[1:] if argv is None else argv
    if "insights" in argv and "--json" in argv:
        # argparse includes the original argument in errors. Keep it local.
        with redirect_stderr(io.StringIO()):
            try:
                args = cli.parse_args(argv)
            except SystemExit as exc:
                if not exc.code:
                    return 0
                return insights.error("arguments", True, 2)
    else:
        args = cli.parse_args(argv)
    try:
        if sys.stdout.isatty() and args.command not in ("check", "audit", "onboard"):
            from .terminal import configure

            configure(Path.home())
        if args.command in (None, "menu"):
            if not wizard.interactive():
                cli.print_help()
                return 0
            try:
                choice = menu_command()
            except Cancelled:
                return 0
            args = cli.parse_args(choice, namespace=args)
        if args.command == "onboard" and args.source is None:
            checkout = Path(__file__).resolve().parents[2]
            if not (checkout / "scripts/components.json").is_file():
                args.source = (
                    Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
                    / "chezmoi"
                )
        ws = Workspace.locate(args.source)
        previous = Path.cwd()
        try:
            os.chdir(ws.root)
            return dispatch(ws, args)
        finally:
            os.chdir(previous)
    except Cancelled:
        print("Cancelled. No target files changed.")
        return 0
    except (
        OSError,
        ValueError,
        subprocess.SubprocessError,
        EOFError,
        KeyboardInterrupt,
    ) as exc:
        if args.command == "update" and (Path.home() / configuration.UPDATE).is_file():
            print(
                "If an update is pending, use zbs recover or zbs update --rollback.",
                file=sys.stderr,
            )
        if args.command == "insights":
            return insights.error(
                "cancelled" if isinstance(exc, KeyboardInterrupt) else "source",
                args.json,
            )
        if args.command == "status" and args.json:
            print(json.dumps({"error": "Cannot inspect configuration."}))
            return 1
        if args.command == "audit" and args.json:
            return report(
                [Result("zbs", "ERROR", str(exc) or "Cancelled.")], args.secrets, True
            )
        print(f"zbs: {str(exc) or 'Cancelled.'}", file=sys.stderr)
        if (
            args.command in ("restore", "recover", "undo")
            and (Path.home() / PENDING).is_dir()
        ):
            print("Recovery pending. Run ./install.sh --recover.", file=sys.stderr)
        return 1
