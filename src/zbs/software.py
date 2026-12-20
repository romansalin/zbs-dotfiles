"""Preview software changes and install only the approved extension IDs."""

import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import terminal, wizard
from .components import GIT_IGNORE, extensions, packages
from .snapshots import PROFILE
from .stacks import Tools
from .workspace import Workspace, output


def command_line_tools_available() -> bool:
    if not shutil.which("xcode-select"):
        return False
    return (
        subprocess.call(
            ["xcode-select", "-p"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        == 0
    )


def require_installation_host() -> None:
    if sys.platform != "darwin":
        raise ValueError("macOS required.")
    if not command_line_tools_available():
        raise ValueError(
            "Install Apple Command Line Tools first: xcode-select --install"
        )


def code_cli():
    cli = (
        shutil.which("code")
        or "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code"
    )
    return cli if os.access(cli, os.X_OK) else None


def existing_extensions():
    cli = code_cli()
    return (
        set(
            output(cli, "--list-extensions", stderr=subprocess.PIPE)
            .lower()
            .splitlines()
        )
        if cli
        else set()
    )


def preview_extensions(ids):
    if not ids:
        return ()
    have = existing_extensions()
    missing = tuple(ext for ext in ids if ext not in have)
    terminal.count("VS Code extensions", len(missing), len(ids) - len(missing))
    if missing:
        terminal.row("Extension IDs", ", ".join(missing))
    return missing


def confirm_extensions(ws: Workspace, groups):
    terminal.title("VS Code extension preview")
    ids = tuple(extensions(ws, groups))
    if not ids:
        print("VS Code is not selected.")
        return
    missing = preview_extensions(ids)
    if not missing:
        return
    question = "Install the listed VS Code extensions?"
    if not wizard.confirm(question):
        print("Cancelled. No extensions installed.")
        return
    if tuple(extensions(Workspace(ws.root, ws.home), groups)) != ids:
        raise ValueError("Extension selection changed. Preview again.")
    install_extensions(missing)


def install_extensions(missing):
    if not missing:
        return
    cli = code_cli()
    if not cli:
        raise ValueError("VS Code CLI missing.")
    have = existing_extensions()
    failed = []
    for ext in missing:
        if ext not in have and subprocess.call(
            [cli, "--install-extension", ext], stdin=subprocess.DEVNULL
        ):
            failed.append(ext)
    if failed:
        raise ValueError("Extensions not installed: " + ", ".join(failed))


@dataclass(frozen=True)
class Software:
    brewfile: tuple[str, ...]
    missing_extensions: tuple[str, ...]
    shell_tools: tuple[str, ...]


def inventory(ws: Workspace, groups, names) -> Software:
    terminal.title("Installation preview")
    env = dict(os.environ, HOMEBREW_NO_AUTO_UPDATE="1", HOMEBREW_NO_ANALYTICS="1")
    terminal.section("Environment")
    system = (
        "macOS " + platform.mac_ver()[0]
        if platform.system() == "Darwin"
        else platform.system()
    )
    terminal.row("System", f"{system} · {platform.machine()}")
    clt = command_line_tools_available()
    for label, value in (
        ("Command Line Tools", "available" if clt else None),
        ("Homebrew", shutil.which("brew")),
    ):
        terminal.row(
            label,
            value or "missing",
            "✓" if value else "!",
            "green" if value else "red",
        )
    terminal.section("Components")
    terminal.row("Selected", ", ".join(groups))
    if "git" in groups and GIT_IGNORE not in names:
        terminal.row("Keep", "~/.config/git/ignore (personal exclusions)")
    if (ws.home / PROFILE).is_file():
        previous = (ws.home / PROFILE).read_text().strip().split(",")
        removed = [
            name for name in previous if name in ws.components and name not in groups
        ]
        if removed:
            terminal.row("No longer managed", ", ".join(removed))
            print("  Software stays installed. Unmanaged files can remain active.")
            if "vscode" in groups and any(
                ws.components[n].get("extensions") for n in removed
            ):
                print(
                    "  VS Code settings will be regenerated for the selected languages."
                )
    terminal.section("Software")
    tools = Tools(ws.home)
    skip = tools.exclusions(groups)
    for package, reason in skip.items():
        terminal.row(f"Skip {package}", reason)
    catalog = tuple(packages(ws, groups, skip=skip))
    brewfile = []
    prefix = Path(output("brew", "--prefix", env=env)) if shutil.which("brew") else None
    for kind, option in (("brew", "--formula"), ("cask", "--cask")):
        items = [(name, app, line) for k, name, app, line in catalog if k == kind]
        have = (
            set(output("brew", "list", option, "-1", env=env).splitlines())
            if shutil.which("brew")
            else set()
        )
        if prefix and kind == "brew":
            have.update(n for n, _, _ in items if (prefix / "opt" / n).is_dir())
        new = []
        for name, app, line in items:
            if name not in have and not (app and Path(app).is_dir()):
                new.append(name)
                brewfile.append(line)
        label = "Homebrew formulae" if kind == "brew" else "Homebrew casks"
        terminal.count(label, len(new), len(items) - len(new))
        if new:
            terminal.row("To install", ", ".join(new))
    for group, note in (
        (
            "ruby",
            "Choose the project Ruby and Bundler manually. No gems or Ruby defaults.",
        ),
        ("ios", "Install Xcode and simulator runtimes manually."),
        ("android", "Use Studio's SDK Manager for platforms, licenses and emulators."),
        ("jvm", "Keep JAVA_HOME and project Kotlin, Gradle and Maven versions."),
        (
            "flutter",
            "Use the SDK's Dart and DevTools. Set up target platforms separately.",
        ),
    ):
        if group in groups:
            terminal.row(group, note)
    missing = preview_extensions(extensions(ws, groups))
    if "rust" in groups:
        terminal.row("Rust", "Stable toolchain and components")
    if "nvim" in groups:
        terminal.row("Neovim", "Restore plugins and install Mason tools")
    return Software(tuple(brewfile), missing, tuple(tools.shell_tools(groups)))
