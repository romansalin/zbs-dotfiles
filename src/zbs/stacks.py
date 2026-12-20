"""Discover local development tools without starting SDKs or project code."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

STACKS = {"ruby", "ios", "android", "jvm", "flutter"}
APPLICATIONS = Path("/Applications")
LIBRARY = Path("/Library")


def executable(path):
    return path.is_file() and os.access(path, os.X_OK)


def command(name):
    found = shutil.which(name)
    return Path(found) if found else None


def setting(name):
    value = os.getenv(name)
    return Path(value) if value else None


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


def jdk(path):
    return path and all(executable(path / "bin" / tool) for tool in ("java", "javac"))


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
        if ruby and ruby != Path("/usr/bin/ruby"):
            return str(ruby)
        for variable in ("RBENV_ROOT", "RVM_PATH", "rvm_path", "RUBY_ROOT"):
            if os.getenv(variable):
                return variable
        for name in ("rbenv", "rvm", "chruby", "mise", "asdf"):
            if command(name) or (self.home / f".{name}").is_dir():
                return name
        return None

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

    @cached_property
    def studio(self):
        for folder in self.apps:
            for app in sorted(folder.glob("Android Studio*.app")):
                if app.is_dir():
                    return app
        studio = command("studio")
        if studio:
            return next(
                (p for p in studio.resolve().parents if p.suffix == ".app"), None
            )
        return None

    @cached_property
    def jbr(self):
        if self.studio:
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
        homes.append(self.jbr)
        return next((path for path in homes if jdk(path)), None)

    @cached_property
    def sdk(self):
        configured = setting("ANDROID_HOME") or setting("ANDROID_SDK_ROOT")
        if configured:
            return configured
        default = self.home / "Library/Android/sdk"
        if default.is_dir():
            return default
        for name in ("sdkmanager", "adb", "emulator"):
            binary = command(name)
            if binary:
                for parent in binary.resolve().parents:
                    if parent.name in ("cmdline-tools", "platform-tools", "emulator"):
                        if "Caskroom" not in parent.parts:
                            return parent.parent
        return None

    def android_tool(self, name):
        if self.sdk:
            if name == "sdkmanager":
                paths = [
                    self.sdk / "cmdline-tools/latest/bin/sdkmanager",
                    *sorted(self.sdk.glob("cmdline-tools/*/bin/sdkmanager")),
                    self.sdk / "tools/bin/sdkmanager",
                ]
            else:
                directory = "platform-tools" if name == "adb" else "emulator"
                paths = [self.sdk / directory / name]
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
        return command("flutter")

    def exclusions(self, groups):
        """Return skipped catalog entries and reasons for both plan and doctor."""
        skip = {}
        if "ruby" in groups and self.ruby_provider:
            skip["rbenv"] = skip["ruby-build"] = f"Keep {self.ruby_provider}"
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
