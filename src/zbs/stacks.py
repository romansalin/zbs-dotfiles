"""Discover local development tools without starting SDKs or project code."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .toolchains import COMMANDS, LUA_EDITOR, Toolchains, command, executable, setting

STACKS = set(COMMANDS) | {"ruby", "ios", "android", "jvm", "flutter"}
APPLICATIONS = Path("/Applications")
LIBRARY = Path("/Library")


def developer_dir():
    override = setting("DEVELOPER_DIR")
    if override:
        return (
            override / "Contents/Developer" if override.suffix == ".app" else override
        )
    try:
        value = subprocess.check_output(
            ["xcode-select", "-p"], text=True, stderr=subprocess.DEVNULL, timeout=5
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return Path(value) if value else None


def user_tool(path):
    return path and path.resolve().parent != Path("/usr/bin")


def jdk(path):
    if not path:
        return False
    for name in ("java", "javac"):
        tool = path / "bin" / name
        if not executable(tool) or not user_tool(tool):
            return False
    return True


def android_sdk(path):
    return path and any(
        (path / directory).is_dir()
        for directory in (
            "platforms",
            "platform-tools",
            "build-tools",
            "cmdline-tools",
            "emulator",
        )
    )


@dataclass
class Tools:
    home: Path

    @cached_property
    def prefix(self):
        brew = command("brew")
        return setting("HOMEBREW_PREFIX") or (brew and brew.parent.parent)

    @cached_property
    def ruby_provider(self):
        ruby = command("ruby")
        if user_tool(ruby):
            return str(ruby)
        for name in ("rbenv", "rvm", "chruby", "mise", "asdf"):
            if command(name):
                return name
        return None

    @cached_property
    def ruby_config(self):
        # A stale configuration should prevent a competing installation,
        # but it is not proof of a working provider.
        for variable in ("RBENV_ROOT", "RVM_PATH", "rvm_path", "RUBY_ROOT"):
            if os.getenv(variable):
                return variable
        for name in (".rbenv", ".rvm", ".chruby", ".mise", ".asdf"):
            if (self.home / name).is_dir():
                return name
        return self.toolchains.manager("ruby")

    @cached_property
    def rbenv_install(self):
        # rbenv exposes plugin commands through plugins/*/bin and PATH.
        root = setting("RBENV_ROOT") or self.home / ".rbenv"
        for plugin in root.glob("plugins/*/bin/rbenv-install"):
            if executable(plugin):
                return plugin
        return command("rbenv-install")

    @cached_property
    def developer(self):
        return developer_dir()

    @cached_property
    def full_xcode(self):
        return bool(
            self.developer and executable(self.developer / "usr/bin/xcodebuild")
        )

    @cached_property
    def apps(self):
        return self.home / "Applications", APPLICATIONS

    def has_app(self, app):
        return any((folder / Path(app).name).is_dir() for folder in self.apps)

    @cached_property
    def studio(self):
        for folder in self.apps:
            for app in sorted(folder.glob("Android Studio*.app")):
                if app.is_dir():
                    return app
        studio = command("studio")
        if studio:
            # A Toolbox launcher can be a standalone script. Never run or
            # parse it and never infer a bundled JDK from the script path.
            return next(
                (p for p in studio.resolve().parents if p.suffix == ".app"), studio
            )
        return None

    @cached_property
    def jbr(self):
        if self.studio and self.studio.is_dir():
            for name in ("jbr", "jre"):
                path = self.studio / "Contents" / name / "Contents/Home"
                if jdk(path):
                    return path
        return None

    @cached_property
    def java(self):
        """Find a JDK, even when it is not the shell default. Ignore Apple stubs."""
        candidates = setting("SDKMAN_CANDIDATES_DIR") or (
            (setting("SDKMAN_DIR") or self.home / ".sdkman") / "candidates"
        )
        homes = [setting("JAVA_HOME"), candidates / "java/current"]
        compiler = command("javac")
        if compiler and compiler.parent != Path("/usr/bin"):
            homes.append(compiler.resolve().parent.parent)
        for lib in (self.home / "Library", LIBRARY):
            homes.extend(
                sorted((lib / "Java/JavaVirtualMachines").glob("*/Contents/Home"))
            )
        if self.prefix:
            for opt in sorted((self.prefix / "opt").glob("openjdk*")):
                homes.extend([opt / "libexec/openjdk.jdk/Contents/Home", opt])
        homes.extend(sorted((candidates / "java").glob("*")))
        homes.extend(self.toolchains.managed_versions("java"))
        homes.append(self.jbr)
        return next((path for path in homes if jdk(path)), None)

    @cached_property
    def sdk_roots(self):
        roots = [
            setting("ANDROID_HOME"),
            setting("ANDROID_SDK_ROOT"),
            self.home / "Library/Android/sdk",
        ]
        for name in ("sdkmanager", "adb", "emulator"):
            binary = command(name)
            if binary:
                for parent in binary.resolve().parents:
                    if parent.name in ("cmdline-tools", "platform-tools", "emulator"):
                        if "Caskroom" not in parent.parts:
                            roots.append(parent.parent)
                        break
        return list(dict.fromkeys(path for path in roots if path))

    @cached_property
    def sdk(self):
        return next((root for root in self.sdk_roots if android_sdk(root)), None)

    def android_tool(self, name):
        # Search non-active SDKs too before proposing another copy of adb.
        for root in self.sdk_roots:
            if name == "sdkmanager":
                paths = [
                    root / "cmdline-tools/latest/bin/sdkmanager",
                    *sorted(root.glob("cmdline-tools/*/bin/sdkmanager")),
                    root / "tools/bin/sdkmanager",
                ]
            else:
                directory = "platform-tools" if name == "adb" else "emulator"
                paths = [root / directory / name]
            for path in paths:
                if executable(path):
                    return path
        return command(name)

    @cached_property
    def flutter(self):
        roots = [
            setting("FLUTTER_ROOT"),
            setting("FLUTTER_HOME"),
            (setting("FVM_CACHE_PATH") or self.home / "fvm/versions").parent
            / "default",
            self.home / "development/flutter",
            self.home / "Developer/flutter",
            self.home / "flutter",
        ]
        for root in roots:
            if root and executable(root / "bin/flutter"):
                return root / "bin/flutter"
        # A launcher alone does not identify the installed SDK.
        active = command("flutter")
        if (
            active
            and "shims" not in active.parts
            and "shims" not in active.resolve().parts
        ):
            return active
        cache = setting("FVM_CACHE_PATH") or self.home / "fvm/versions"
        for root in (
            *sorted(cache.glob("*")),
            *self.toolchains.managed_versions("flutter"),
        ):
            if executable(root / "bin/flutter"):
                return root / "bin/flutter"
        return active

    @cached_property
    def toolchains(self):
        return Toolchains(self.home, self.prefix)

    def managed_sdks(self):
        home = self.home
        chain = self.toolchains
        data = setting("XDG_DATA_HOME") or home / ".local/share"
        roots = (
            (
                "python",
                setting("UV_PYTHON_INSTALL_DIR") or data / "uv/python",
                "*/bin/python3",
            ),
            (
                "python",
                setting("PYENV_ROOT") or home / ".pyenv",
                "versions/*/bin/python",
            ),
            ("ruby", setting("RBENV_ROOT") or home / ".rbenv", "versions/*/bin/ruby"),
            ("ruby", setting("RVM_PATH") or home / ".rvm", "rubies/*/bin/ruby"),
            ("web", setting("NVM_DIR") or home / ".nvm", "versions/node/*/bin/node"),
            (
                "rust",
                setting("RUSTUP_HOME") or home / ".rustup",
                "toolchains/*/bin/rustc",
            ),
        )
        for group, root, pattern in roots:
            if any(executable(p) for p in root.glob(pattern)):
                yield group, "Managed toolchain"
        for group, aliases, binary in (
            ("python", ("python",), "python3"),
            ("ruby", ("ruby",), "ruby"),
            ("web", ("node", "nodejs"), "node"),
            ("go", ("go", "golang"), "go"),
            ("rust", ("rust",), "rustc"),
            *(
                (group, (pkg.split("/")[-1],), names[0])
                for group, items in COMMANDS.items()
                for pkg, names in items.items()
                if names[0] in ("php", "elixir", "lua", "zig", "terraform", "kubectl")
            ),
        ):
            for alias in aliases:
                if any(
                    executable(root / "bin" / binary) or executable(root / binary)
                    for root in chain.managed_versions(alias)
                ):
                    yield group, f"Managed {binary}"

    def shell_tools(self, groups):
        """Tools whose visibility can depend on the current startup files."""
        launchers = {
            "web": ("node", "npm"),
            "python": ("python3", "uv", "pyenv"),
            "rust": ("rustc", "rustup"),
            "go": ("go",),
        }
        if launchers.keys() & set(groups):
            managed = {group for group, _ in self.managed_sdks()}
            for group, names in launchers.items():
                if group in groups and (
                    group in managed or any(user_tool(command(name)) for name in names)
                ):
                    yield group
        if "ruby" in groups and (self.ruby_provider or self.ruby_config):
            yield "Ruby"
        if "ios" in groups and setting("DEVELOPER_DIR"):
            yield "DEVELOPER_DIR"
        if "android" in groups and (self.sdk or command("adb") or command("studio")):
            yield "Android"
        if ("android" in groups or "jvm" in groups) and (
            self.java or setting("JAVA_HOME") or user_tool(command("javac"))
        ):
            yield "Java"
        if "flutter" in groups and (
            self.flutter
            or command("dart")
            or command("fvm")
            or setting("FLUTTER_ROOT")
            or setting("FLUTTER_HOME")
        ):
            yield "Flutter"
        if (
            "nvim" in groups
            and "lua" not in groups
            and any(command(name) for name in LUA_EDITOR)
        ):
            yield "Neovim Lua tools"
        for group in groups:
            if any(
                self.toolchains.provider(pkg, names)
                for pkg, names in COMMANDS.get(group, {}).items()
            ):
                yield group

    def exclusions(self, groups, installed=()):
        """Return skipped catalog entries and reasons for both plan and doctor."""
        skip = self.toolchains.exclusions(groups, installed)
        if "ruby" in groups:
            provider = self.ruby_provider or self.ruby_config
            if provider:
                skip["rbenv"] = f"Keep {provider}"
                if not command("rbenv"):
                    skip["ruby-build"] = f"Keep {provider}"
                elif self.rbenv_install:
                    skip["ruby-build"] = f"Keep {self.rbenv_install}"
                elif command("ruby-build"):
                    skip["ruby-build"] = (
                        "Keep existing ruby-build. Check the missing rbenv-install command"
                    )
        if "ios" in groups and not self.full_xcode:
            skip["swiftlint"] = "Select full Xcode first, then repeat setup"
        if "android" in groups:
            if self.studio:
                skip["android-studio"] = f"Keep {self.studio}"
            adb = self.android_tool("adb")
            if adb:
                skip["android-platform-tools"] = f"Keep {adb}"
        if "jvm" in groups:
            if self.java:
                skip["openjdk@21"] = f"Use existing JDK at {self.java}"
            elif "android" in groups and not self.studio:
                skip["openjdk@21"] = "Android Studio includes a JDK"
        if "flutter" in groups:
            if self.flutter:
                skip["flutter"] = f"Keep {self.flutter}"
            elif command("fvm") or setting("FLUTTER_ROOT") or setting("FLUTTER_HOME"):
                skip["flutter"] = "Keep Flutter configuration. Select an SDK manually"
            elif command("dart"):
                skip["flutter"] = "Existing dart command. Use a separate Flutter SDK"
        return skip
