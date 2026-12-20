"""Command-line interface for the installed package and the checkout."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from importlib import metadata
from pathlib import Path

from . import recovery
from .audit import Result, audit, report
from .check import check
from .components import selected
from .doctor import doctor
from .installer import install
from .snapshots import PENDING, PROFILE, list_backups, select
from .software import confirm_extensions, require_installation_host
from .update import update
from .wizard import Cancelled
from .workspace import Workspace, run

COMMANDS = {
    "plan": "Preview software and file changes, then exit",
    "apply": "Preview changes and ask for confirmation before installation",
    "extensions": "Preview missing VS Code extensions and confirm installation",
    "backups": "List local backups",
    "restore": "Preview and restore a backup",
    "undo": "Undo the last completed file operation",
    "recover": "Resume or roll back an interrupted recovery",
    "update": "Preview an upstream configuration update",
    "doctor": "Test the local installation",
    "audit": "Check ZBS and macOS security",
    "keys": "Open the offline cheatsheet",
    "check": "Test the source in a temporary home",
}


def version() -> str:
    try:
        return metadata.version("zbs-dotfiles")
    except metadata.PackageNotFoundError:
        return "source checkout"


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        prog="zbs",
        description="Run ./install.sh in the ZBS source directory to open the macOS setup wizard.",
        allow_abbrev=False,
    )
    cli.add_argument("--version", action="version", version=f"ZBS {version()}")
    cli.add_argument("--source", type=Path, help="Path to a trusted ZBS checkout")
    commands = cli.add_subparsers(dest="command", required=True)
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
        if name in ("plan", "apply", "restore", "update", "undo"):
            cmd.add_argument(
                "--diff",
                action="store_true",
                help="Include file contents in the preview",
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
            for option in ("resume", "rollback", "dismiss"):
                mode.add_argument(
                    "--" + option, dest="mode", action="store_const", const=option
                )
        if name in ("plan", "apply"):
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
        if name == "doctor":
            cmd.add_argument(
                "--deep",
                action="store_true",
                help="Check selected dependencies, fonts and tool versions",
            )
        if name == "audit":
            cmd.add_argument(
                "--json", action="store_true", help="Write a single JSON report"
            )
            cmd.add_argument(
                "--secrets",
                action="store_true",
                help="Scan only ZBS files and history offline",
            )
    return cli


def dispatch(ws: Workspace, args: argparse.Namespace) -> int:
    action = args.command
    allowed = ws.paths + [PROFILE]
    if action == "recover":
        recovery.finish(ws.home, allowed, args.mode)
        return 0
    if action in (
        "apply",
        "update",
        "restore",
        "extensions",
        "undo",
    ) and recovery.pending(ws.home):
        if action == "apply" and args.select:
            recovery.finish(ws.home, allowed)
            return 0
        raise ValueError("Interrupted recovery. Run ./install.sh --recover first.")
    if action in ("apply", "extensions"):
        require_installation_host()
    if action == "doctor":
        return doctor(ws, args.deep)
    if action == "audit":
        return audit(ws, args.secrets, args.json)
    if action == "backups":
        return list_backups(ws.home, allowed, args.verify)
    elif action == "restore":
        recovery.restore(ws.home, select(ws.home, args.id), allowed, args.diff)
    elif action == "undo":
        recovery.undo(ws.home, allowed, args.diff)
    elif action == "update":
        update(ws, args.diff)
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
                "ZBS is inactive. Choose components with --select or --components."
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
    args = cli.parse_args(argv if argv is not None else sys.argv[1:] or ["--help"])
    try:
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
        if args.command == "audit" and args.json:
            return report(
                [Result("ZBS", "ERROR", str(exc) or "Cancelled.")], args.secrets, True
            )
        print(f"ZBS: {str(exc) or 'Cancelled.'}", file=sys.stderr)
        if (
            args.command in ("restore", "recover", "undo")
            and (Path.home() / PENDING).is_dir()
        ):
            print("Recovery pending. Run ./install.sh --recover.", file=sys.stderr)
        return 1
