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
from .local import Local
from .snapshots import PROFILE, state
from .stacks import Tools
from .toolchains import TERRAFORM, mason_tools, missing_mason
from .workspace import Workspace, git_environment, output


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
    if cli := shutil.which("code"):
        return cli
    for folder in Tools(Path.home()).apps:
        launcher = folder / "Visual Studio Code.app/Contents/Resources/app/bin/code"
        if launcher.is_file() and os.access(launcher, os.X_OK):
            return str(launcher)
    return None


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


def extension_lists(ws, groups, local):
    shared = tuple(extensions(ws, groups))
    personal = (
        tuple(ext for ext in local.extensions if ext not in shared)
        if "vscode" in groups
        else ()
    )
    return shared, personal


def preview_extensions(shared, personal, have=None):
    if not shared and not personal:
        return ()
    if have is None:
        have = existing_extensions()
    missing = tuple(ext for ext in shared if ext not in have)
    terminal.count("VS Code extensions", len(missing), len(shared) - len(missing))
    if missing:
        terminal.row("Extension IDs", ", ".join(missing))
    extra = tuple(ext for ext in personal if ext not in have)
    if personal:
        terminal.count("Personal extensions", len(extra), len(personal) - len(extra))
        terminal.row("Review IDs", "~/.config/zbs/local/extensions.txt")
    return missing + extra


def confirm_extensions(ws: Workspace, groups):
    terminal.title("VS Code extension preview")
    before = state(ws.home, [PROFILE])
    local = Local.load(ws.home)
    ids = extension_lists(ws, groups, local)
    if "vscode" not in groups:
        print("VS Code is not selected.")
        return
    missing = preview_extensions(*ids)
    if not missing:
        return
    question = "Install the missing VS Code extensions?"
    if not wizard.confirm(question):
        print("Cancelled. No extensions installed.")
        return
    local.verify(ws.home)
    if (
        state(ws.home, [PROFILE]) != before
        or extension_lists(Workspace(ws.root, ws.home), groups, local) != ids
    ):
        raise ValueError("Extension selection changed. Preview again.")
    install_extensions(missing, local.extensions)


def install_extensions(missing, personal):
    if not missing:
        return
    cli = code_cli()
    if not cli:
        raise ValueError("VS Code CLI missing.")
    have = existing_extensions()
    failed = []
    for ext in missing:
        if ext not in have and subprocess.call(
            [cli, "--install-extension", ext],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL if ext in personal else None,
            stderr=subprocess.DEVNULL if ext in personal else None,
        ):
            failed.append("personal extension" if ext in personal else ext)
    if failed:
        raise ValueError("Extensions not installed: " + ", ".join(failed))


@dataclass(frozen=True)
class Software:
    brewfile: tuple[str, ...]
    missing_extensions: tuple[str, ...]
    shell_tools: tuple[str, ...]
    mason: tuple[str, ...]
    reused: int = 0


def personal_packages(ws, groups, local):
    # A duplicate must never bypass a selected component's SDK checks.
    selected = {
        (kind, name.rsplit("/", 1)[-1]) for kind, name, _, _ in packages(ws, groups)
    }
    return [
        (kind, name) for kind, name in local.packages if (kind, name) not in selected
    ]


def installed_packages(kind, names, prefix, env):
    if not prefix:
        return set()
    option = "--formula" if kind == "brew" else "--cask"
    have = set(
        output(
            "brew", "list", option, "-1", env=env, stderr=subprocess.DEVNULL
        ).splitlines()
    )
    if kind == "brew":
        have.update(name for name in names if (prefix / "opt" / name).is_dir())
    return have


def brew_environment():
    return git_environment(HOMEBREW_NO_AUTO_UPDATE="1", HOMEBREW_NO_ANALYTICS="1")


def inventory(ws: Workspace, groups, names, local=None, *, detected=None) -> Software:
    terminal.title("Installation preview")
    local = local or Local.load(ws.home)
    env = brew_environment()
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
    prefix = (
        Path(output("brew", "--prefix", env=env))
        if detected is None and shutil.which("brew")
        else None
    )
    extras = personal_packages(ws, groups, local)
    formulae = [
        name.rsplit("/", 1)[-1]
        for kind, name, *_ in packages(ws, groups)
        if kind == "brew"
    ]
    formulae.extend(name for kind, name in extras if kind == "brew")
    installed = (
        {"brew": set(detected.formulae), "cask": set(detected.casks)}
        if detected
        else {
            "brew": installed_packages("brew", formulae, prefix, env),
            "cask": installed_packages("cask", (), prefix, env),
        }
    )
    if detected and tools.prefix:
        # A versioned keg can also provide an unversioned package.
        installed["brew"].update(
            name for name in formulae if (tools.prefix / "opt" / name).is_dir()
        )
    if "terraform" in installed["brew"]:
        installed["brew"].add(TERRAFORM)
    skip = tools.exclusions(groups, installed["brew"])
    for package, reason in skip.items():
        terminal.row(f"Skip {package}", reason)
    catalog = tuple(packages(ws, groups, skip=skip))
    brewfile = []
    reused = 0
    if extras:
        terminal.row("Personal packages", "~/.config/zbs/local/packages.txt")
    for kind, have in installed.items():
        items = [(name, app, line) for k, name, app, line in catalog if k == kind]
        personal = [name for k, name in extras if k == kind]
        new = []
        for name, app, line in items:
            if name in have:
                continue
            if not app or not tools.has_app(app):
                new.append(name)
                brewfile.append(line)
        reused += len(items) - len(new)
        label = "Homebrew formulae" if kind == "brew" else "Homebrew casks"
        terminal.count(label, len(new), len(items) - len(new))
        if new:
            terminal.row("To install", ", ".join(new))
        if TERRAFORM in new:
            terminal.row(
                "Homebrew trust", f"Trust only the {TERRAFORM} formula.", "!", "peach"
            )
        if personal:
            additional = [name for name in personal if name not in have]
            reused += len(personal) - len(additional)
            label = "Personal formulae" if kind == "brew" else "Personal casks"
            terminal.count(label, len(additional), len(personal) - len(additional))
            brewfile.extend(f'{kind} "{name}"' for name in additional)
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
        ("dotnet", "Use NuGet from the SDK. Keep project global.json settings."),
        ("php", "Keep PHP versions and project Composer dependencies."),
        ("devops", "Local CLI tools only. Keep credentials, contexts and state."),
        ("elixir", "Use the project's Elixir and OTP versions. Mix comes with Elixir."),
        ("lua", "Use LuaRocks with the selected Lua interpreter."),
        ("zig", "Use a ZLS release that matches the project's Zig version."),
    ):
        if group in groups:
            terminal.row(group, note)
    missing = preview_extensions(
        *extension_lists(ws, groups, local),
        have=detected.extensions if detected else None,
    )
    if "rust" in groups:
        terminal.row("Rust", "Stable toolchain and components")
    mason = missing_mason(ws.home, mason_tools(ws, groups))
    if "nvim" in groups:
        terminal.row(
            "Neovim",
            "Restore plugins. Mason tools: " + (", ".join(mason) or "none missing"),
        )
    return Software(
        tuple(brewfile), missing, tuple(tools.shell_tools(groups)), mason, reused
    )
