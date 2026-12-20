"""Read-only checks for the components selected on this Mac."""

import os
import shutil
import subprocess
from itertools import chain
from pathlib import Path

from . import diagnostics, stack_checks
from .components import selected
from .local import Local
from .snapshots import PROFILE, safe
from .software import (
    brew_environment,
    code_cli,
    existing_extensions,
    extension_lists,
    installed_packages,
    personal_packages,
)
from .toolchains import mason_bin, mason_tools
from .workspace import Workspace, git_environment, output


def read(*args) -> str:
    try:
        return output(*args, stderr=subprocess.DEVNULL, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return ""


def problems(ws: Workspace, groups: list[str]):
    local = Local.load(ws.home)
    extras = personal_packages(ws, groups, local)
    if extras and shutil.which("brew"):
        try:
            env = brew_environment()
            prefix = Path(
                output("brew", "--prefix", env=env, stderr=subprocess.DEVNULL)
            )
            for kind in ("brew", "cask"):
                wanted = {name for k, name in extras if k == kind}
                if wanted:
                    missing = wanted - installed_packages(kind, wanted, prefix, env)
                    if missing:
                        label = "formulae" if kind == "brew" else "casks"
                        yield f"Missing personal {label} · {len(missing)}. Review packages.txt."
        except (OSError, subprocess.SubprocessError):
            yield "Cannot check personal Homebrew packages"
    for group in groups:
        for tool in ws.components[group].get("tools", []):
            if not shutil.which(tool):
                yield f"Missing {tool}"
    if "rust" in groups and not any(
        line.startswith("stable")
        for line in read("rustup", "toolchain", "list").splitlines()
    ):
        yield "Missing stable Rust toolchain"
    if not any(
        (base / "Library/Fonts/JetBrainsMonoNerdFont-Regular.ttf").is_file()
        for base in (ws.home, Path("/"))
    ):
        yield "Check JetBrains Mono Nerd Font in Font Book"
    if not (
        ws.home / "Library/Application Support/iTerm2/DynamicProfiles/Mocha.json"
    ).is_file():
        yield "Missing iTerm2 profile"
    if "git" in groups:
        if "delta" not in read("git", "config", "--get-all", "core.pager").splitlines():
            yield "Check git config --show-origin --get core.pager"
        if not all(
            read("git", "config", "--get", key) for key in ("user.name", "user.email")
        ):
            yield "Set Git user.name and user.email locally"
    if "vscode" in groups:
        if not code_cli():
            yield "Install VS Code"
        else:
            if not shutil.which("code"):
                yield "Install the code command from the VS Code command palette"
            try:
                shared, personal = extension_lists(ws, groups, local)
                have = existing_extensions()
                extra = set(personal) - have
                if extra:
                    yield f"Missing personal extensions · {len(extra)}. Review extensions.txt."
                for ext in sorted(set(shared) - have):
                    yield f"VS Code · {ext}"
            except (OSError, subprocess.SubprocessError):
                yield "Cannot read the VS Code extension list"
    if "nvim" in groups:
        mason = mason_bin(ws.home)
        for tool in mason_tools(ws, groups):
            if not os.access(mason / tool, os.X_OK):
                yield f"Mason · {tool}"
    if shutil.which("chezmoi") and subprocess.call(
        ["chezmoi", "--source", ws.root, "verify", "--include=files,symlinks"],
        env=git_environment(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ):
        yield "Run chezmoi status to review changes"


def doctor(ws: Workspace, deep=False) -> int:
    groups = selected(ws)
    # Legacy installations predate the explicit opt-in to local engine checks.
    if not safe(ws.home, PROFILE).exists():
        groups = [group for group in groups if group != "containers"]
    if not groups:
        print("zbs is inactive. Run ./install.sh to choose components.")
        return 0
    print("zbs · macOS · " + ", ".join(groups))
    issues = list(problems(ws, groups))
    for message in issues:
        print(f"  !  {message}")
    rows = stack_checks.checks(ws, groups, deep, read)
    if deep:
        rows = chain(rows, diagnostics.checks(ws, groups))
    for name, status, message in rows:
        print(f"  {status:<10} {name:<19} {message}", flush=True)
        if status not in ("PASS", "INFO"):
            issues.append(name)
    print(f"{len(issues)} item(s) to review." if issues else "All checks passed.")
    return int(bool(issues))
