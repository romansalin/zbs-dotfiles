"""Inspect local launchers and Homebrew dependencies without running SDKs."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

# A formula can supply multiple commands. Keep their checks independent.
TERRAFORM = "hashicorp/tap/terraform"
LUA_EDITOR = ("stylua", "lua-language-server")
MASON_SERVERS = (*LUA_EDITOR, "elixir-ls", "zls")
COMMANDS = {
    "dotnet": {"dotnet": ("dotnet",)},
    "php": {"php": ("php",), "composer": ("composer",)},
    "devops": {
        "kubernetes-cli": ("kubectl",),
        "helm": ("helm",),
        "k9s": ("k9s",),
        "kubectx": ("kubectx", "kubens"),
        TERRAFORM: ("terraform",),
    },
    "elixir": {
        "erlang": ("erl",),
        "elixir": ("elixir", "mix"),
        "elixir-ls": ("elixir-ls",),
    },
    "lua": {name: (name,) for name in ("lua", "luarocks", *LUA_EDITOR)},
    "zig": {"zig": ("zig",), "zls": ("zls",)},
}
# A new formula can upgrade its dependencies even under bundle --no-upgrade.
REQUIRES = {
    "composer": "php",
    "elixir": "erlang",
    "elixir-ls": "elixir",
    "luarocks": "lua",
    "zls": "zig",
}
MANAGERS = {
    "php": ("phpbrew", "herd"),
    "terraform": ("tfenv", "tenv", "tfswitch"),
    "erlang": ("kerl",),
    "elixir": ("kiex",),
    "zig": ("zigup", "zvm"),
}
DOTNET_ROOTS = ("DOTNET_ROOT", "DOTNET_ROOT_ARM64", "DOTNET_ROOT_X64")
DOTNET_SYSTEM = Path("/usr/local/share/dotnet")


def dotnet_sdks(root):
    return (
        sorted(path for path in root.glob("sdk/*/dotnet.dll") if path.is_file())
        if root
        else []
    )


def executable(path):
    return path.is_file() and os.access(path, os.X_OK)


def command(name):
    found = shutil.which(name)
    return Path(found) if found else None


def setting(name):
    value = os.getenv(name)
    return Path(value) if value else None


def mason_bin(home):
    return (setting("XDG_DATA_HOME") or home / ".local/share") / "nvim/mason/bin"


def mason_tools(ws, groups):
    if "nvim" not in groups:
        return ()
    return tuple(
        name
        for name in ws.components["nvim"]["mason"]
        if name not in LUA_EDITOR
        or not command(name)
        or executable(mason_bin(ws.home) / name)
    )


def missing_mason(home, names):
    root = mason_bin(home)
    return tuple(name for name in names if not executable(root / name))


@dataclass
class Toolchains:
    home: Path
    prefix: Path | None

    @cached_property
    def dotnet_roots(self):
        roots = [
            *(setting(name) for name in DOTNET_ROOTS),
            self.home / ".dotnet",
            DOTNET_SYSTEM,
            DOTNET_SYSTEM / "x64",
        ]
        if self.prefix:
            roots.extend(
                opt / "libexec" for opt in (self.prefix / "opt").glob("dotnet*")
            )
        return [root for root in roots if root and executable(root / "dotnet")]

    @staticmethod
    def dotnet_root(launcher):
        if not launcher:
            return None
        root = launcher.resolve().parent
        # Homebrew links a bin/dotnet wrapper that sets DOTNET_ROOT to libexec.
        if root.name == "bin" and executable(root.parent / "libexec/dotnet"):
            return root.parent / "libexec"
        return root

    def managed_versions(self, name):
        data = setting("XDG_DATA_HOME") or self.home / ".local/share"
        for root in (
            setting("ASDF_DATA_DIR") or self.home / ".asdf",
            setting("MISE_DATA_DIR") or data / "mise",
        ):
            installs = root / "installs" / name
            yield from sorted(path for path in installs.glob("*") if path.is_dir())

    def manager(self, name):
        for manager in MANAGERS.get(name, ()):
            if command(manager):
                return manager
        for version in self.managed_versions(name):
            return version.parent
        return None

    def provider(self, package, names):
        """Inactive installs block a replacement but do not imply a working PATH."""
        for name in names:
            if path := command(name):
                return path
        if package == "dotnet":
            if self.dotnet_roots:
                return self.dotnet_roots[0]
            for key in DOTNET_ROOTS:
                if setting(key):
                    return key
        if package in MASON_SERVERS:
            path = mason_bin(self.home) / package
            if executable(path):
                return path
        if (
            package == "php"
            and (self.home / "Library/Application Support/Herd/bin").is_dir()
        ):
            return "Herd"
        if package == TERRAFORM and (self.home / ".tfenv/versions").is_dir():
            return "tfenv"
        if package == "composer" and executable(self.home / ".local/bin/composer"):
            return self.home / ".local/bin/composer"
        short = package.split("/")[-1]
        if self.prefix:
            for opt in (self.prefix / "opt").glob(f"{short}@*"):
                if any(executable(opt / "bin" / name) for name in names):
                    return opt
            opt = self.prefix / "opt" / short
            if opt.is_dir():
                return opt
        if package == "dotnet" and (manager := self.manager("dotnet-core")):
            return manager
        manager = self.manager(short)
        if not manager and names[0] != short:
            manager = self.manager(names[0])
        return manager

    def exclusions(self, groups, installed=()):
        skip = {}
        for group in groups:
            formulas = COMMANDS.get(group, {})
            for package, names in formulas.items():
                provider = self.provider(package, names)
                if provider:
                    skip[package] = f"Keep {provider}"
                elif package in installed:
                    skip[package] = "Keep the installed Homebrew formula"
                elif package in LUA_EDITOR and "nvim" in groups:
                    skip[package] = "Use Neovim's Mason installation"
            if group == "elixir" and "elixir" in skip:
                skip.setdefault(
                    "erlang", "Select OTP for the existing Elixir installation"
                )
            # Propagate skips in dependency order (OTP -> Elixir -> ElixirLS).
            for package in formulas:
                runtime = REQUIRES.get(package)
                if runtime in skip:
                    skip.setdefault(
                        package,
                        f"Add manually to preserve the existing {runtime} toolchain",
                    )
        return skip
