"""Explain component choices from immutable evidence, without consulting the host."""

from dataclasses import dataclass

from .components import VSCODE
from .discovery import GIT, Inventory
from .toolchains import COMMANDS


@dataclass(frozen=True)
class Recommendation:
    selected: bool
    reason: str


def recommend(components, inventory: Inventory):
    config = set(inventory.configuration)
    active = set(inventory.commands) - set(inventory.weak)
    reasons = {"shell": "Required"}
    if config.intersection(GIT):
        reasons["git"] = "Existing Git configuration"
    if (
        "code" in active
        or config.intersection(("Visual Studio Code", VSCODE))
        or "visual-studio-code" in inventory.casks
    ):
        reasons["vscode"] = "VS Code detected"
    if "nvim" in active or ".config/nvim" in config:
        reasons["nvim"] = "Neovim detected"
    if "flutter" in active:
        reasons["flutter"] = "Flutter on PATH"
    if "android-studio" in inventory.casks:
        reasons["android"] = "Android Studio"
    if "docker" in active:
        reasons["containers"] = "Docker CLI"
    if {"cmake", "ninja"} <= active:
        reasons["cpp"] = "CMake and Ninja"
    if {"node", "npm"} <= active:
        reasons["web"] = "Node.js and npm"
    elif "node" in inventory.requested:
        reasons["web"] = "Requested Node.js"
    if "uv" in active and ("python" in active or "python3" in active):
        reasons["python"] = "Python and uv"
    if "ruby" in active:
        reasons["ruby"] = "Non-system Ruby"
    if "rustc" in active and "cargo" in active and "rustup" not in active:
        reasons["rust"] = "Rust compiler and Cargo"
    for group in ("go", "security", "ios"):
        found = active.intersection(components.get(group, {}).get("tools", ()))
        if found:
            reasons[group] = "PATH · " + ", ".join(sorted(found))
    for group, packages in COMMANDS.items():
        found = active.intersection(
            name for names in packages.values() for name in names
        )
        if group == "dotnet":
            continue
        if group != "devops":
            found.intersection_update(
                (
                    group,
                    {"lua": "luarocks", "elixir": "mix", "php": "composer"}.get(group),
                )
            )
        if found:
            reasons[group] = "PATH · " + ", ".join(sorted(found))
    for group, evidence in inventory.sdks:
        reasons[group] = evidence + (
            " · check PATH" if group not in reasons else " · " + reasons[group]
        )
    result = {}
    for key, spec in components.items():
        hint = "No toolchain detected"
        tools = set(spec.get("tools", ()))
        tools.update(name for names in COMMANDS.get(key, {}).values() for name in names)
        tools.update(
            {
                "ruby": ("ruby", "rbenv", "rvm"),
                "python": ("python3", "python", "pyenv"),
                "android": ("adb", "sdkmanager"),
                "flutter": ("dart", "fvm"),
                "jvm": ("java", "javac"),
            }.get(key, ())
        )
        if tools.intersection(inventory.commands):
            hint = "Review PATH · " + ", ".join(
                sorted(tools.intersection(inventory.commands))
            )
        elif inventory.extensions.intersection(spec.get("extensions", ())):
            hint = "Extension only · review manually"
        elif key in ("ai", "git", "security", "nvim", "vscode"):
            hint = "Optional · " + spec["label"]
        result[key] = Recommendation(key in reasons, reasons.get(key, hint))
    return result
