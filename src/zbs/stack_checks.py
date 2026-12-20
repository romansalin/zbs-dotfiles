"""Separate missing tools from user-managed platform setup in zbs doctor."""

import json
import re

from . import stacks
from .snapshots import read_json
from .stacks import Tools, android_sdk, command, executable, jdk, setting, user_tool
from .toolchains import COMMANDS, DOTNET_ROOTS, MASON_SERVERS, dotnet_sdks, mason_bin


def optional(label, value, hint):
    return (label, "PASS", str(value)) if value else (label, "INFO", hint)


def required(label, value, hint):
    return (label, "PASS", str(value)) if value else (label, "REVIEW", hint)


def simulators(read):
    # Restrict output to available iOS devices, without exposing names or UDIDs.
    try:
        devices = json.loads(
            read("xcrun", "simctl", "list", "devices", "available", "--json")
        )["devices"]
        counts = [
            f"{runtime.split('iOS-')[-1].replace('-', '.')}: {len(items)}"
            for runtime, items in devices.items()
            if ".iOS-" in runtime and items
        ]
    except (ValueError, KeyError, AttributeError, TypeError):
        return "iOS simulators", "INCOMPLETE", "Cannot list devices. Check Xcode setup."
    return optional(
        "iOS simulators",
        ", ".join(counts),
        "No available devices. Check Xcode settings.",
    )


def apple(tools, deep, read):
    clt = stacks.LIBRARY / "Developer/CommandLineTools"
    yield optional(
        "Standalone CLT",
        executable(clt / "usr/bin/clang") and clt,
        "Separate Command Line Tools package absent.",
    )
    yield required(
        "Developer directory",
        tools.developer and tools.developer.is_dir() and tools.developer,
        "Check DEVELOPER_DIR and xcode-select -p.",
    )
    if tools.full_xcode:
        yield "Xcode", "PASS", "Active"
    else:
        app = next(
            (
                app
                for folder in tools.apps
                for app in folder.glob("Xcode*.app")
                if executable(app / "Contents/Developer/usr/bin/xcodebuild")
            ),
            None,
        )
        yield (
            "Xcode",
            "REVIEW",
            (
                f"{app} is inactive. Check DEVELOPER_DIR."
                if app
                else "Full Xcode not found. Install and open it manually."
            ),
        )
    for name in ("swift", "swift-package"):
        path = read("xcrun", "--find", name) if tools.developer else ""
        yield required(name, path, "Check the active Swift toolchain.")
    if tools.full_xcode:
        yield required(
            "SwiftLint", command("swiftlint"), "Repeat zbs setup with Xcode active."
        )
        yield required(
            "xcodebuild",
            read("xcrun", "--find", "xcodebuild"),
            "Open Xcode and finish setup.",
        )
        simctl = read("xcrun", "--find", "simctl")
        yield required("simctl", simctl, "Check Xcode components.")
        if simctl and deep:
            yield simulators(read)


def android(tools):
    if tools.studio and tools.studio.is_file():
        yield (
            "Android Studio",
            "INFO",
            f"Launcher at {tools.studio}. Verify the app and bundled JDK manually.",
        )
    else:
        yield required(
            "Android Studio",
            tools.studio,
            "Install Android Studio or repeat zbs setup.",
        )
    home, legacy = setting("ANDROID_HOME"), setting("ANDROID_SDK_ROOT")
    if home and legacy and home.resolve() != legacy.resolve():
        yield (
            "ANDROID_SDK_ROOT",
            "REVIEW",
            "Conflicts with ANDROID_HOME. Check the deprecated variable.",
        )
    sdk = tools.sdk
    if (home or legacy) and not android_sdk(home or legacy):
        yield (
            "Android SDK",
            "REVIEW",
            "Check ANDROID_HOME or ANDROID_SDK_ROOT. No SDK tools or platforms found there.",
        )
        if sdk:
            yield "Other SDK", "INFO", str(sdk)
    else:
        yield optional("Android SDK", sdk, "Choose an SDK in Studio's SDK Manager.")
    adb = command("adb") or tools.android_tool("adb")
    if sdk and adb and adb.resolve() != (sdk / "platform-tools/adb").resolve():
        yield (
            "adb",
            "REVIEW",
            f"{adb} differs from {sdk / 'platform-tools/adb'}. Check PATH and SDK Manager.",
        )
    else:
        yield required("adb", adb, "Install Android SDK Platform Tools.")
    for name in ("sdkmanager", "emulator"):
        yield optional(
            name,
            tools.android_tool(name),
            "Optional. Use SDK Manager in Android Studio.",
        )
    if tools.studio and tools.studio.is_dir():
        yield optional("Studio JDK", tools.jbr, "No bundled JDK found.")
    if sdk and sdk.is_dir():
        platforms = sorted(
            p.name for p in (sdk / "platforms").glob("android-*") if p.is_dir()
        )
        yield optional(
            "SDK platforms",
            ", ".join(platforms),
            "Select the project platform in SDK Manager.",
        )


def java(tools, deep):
    home = setting("JAVA_HOME")
    if home and not jdk(home):
        yield (
            "JAVA_HOME",
            "REVIEW",
            "Expected bin/java and bin/javac. Check the project JDK.",
        )
    else:
        yield optional(
            "JAVA_HOME",
            home,
            "Unset. Use the project toolchain or set it for this session.",
        )
    yield required("JDK", tools.java, "Select a JDK with SDKMAN or repeat zbs setup.")
    if deep:
        for name in ("kotlinc", "ktlint", "gradle", "mvn", "jdtls"):
            yield optional(
                name, command(name), "Optional on PATH. Check project or editor tools."
            )


def checks(ws, groups, deep, read):
    tools = Tools(ws.home)
    yield from toolchain_checks(tools, groups, deep)
    if "ruby" in groups:
        yield required(
            "Ruby provider",
            tools.ruby_provider,
            f"Check {tools.ruby_config}. No managed Ruby or manager on PATH."
            if tools.ruby_config
            else "Choose a manager or repeat zbs setup.",
        )
        ruby = command("ruby")
        if not user_tool(ruby):
            yield (
                "Ruby",
                "INFO",
                "No managed Ruby on PATH. Select the project .ruby-version before using Bundler.",
            )
        else:
            yield (
                "Ruby on PATH",
                "INFO",
                f"{ruby} (verify the active version in the project)",
            )
        if command("rbenv"):
            yield required(
                "rbenv install",
                tools.rbenv_install,
                "Check the ruby-build plugin or repeat zbs setup.",
            )
        if deep:
            for name in ("bundle", "ruby-lsp", "rubocop"):
                binary = command(name)
                yield optional(
                    name,
                    user_tool(binary) and binary,
                    "Check the project Gemfile and selected Ruby.",
                )
    if "ios" in groups:
        yield from apple(tools, deep, read)
    if "android" in groups:
        yield from android(tools)
    if "android" in groups or "jvm" in groups:
        yield from java(tools, deep)
    if "flutter" in groups:
        yield from flutter(tools)


def flutter(tools):
    sdk = tools.flutter
    if not sdk:
        yield (
            "Flutter SDK",
            "REVIEW",
            "Select an SDK with FVM or check Flutter and Dart on PATH.",
        )
        return
    if stacks.is_shim(sdk):
        yield "Flutter SDK", "INCOMPLETE", "Only a shim found. Check your SDK manager."
        return
    launcher = command("flutter")
    if not launcher:
        yield (
            "Flutter SDK",
            "REVIEW",
            f"{sdk} is outside PATH. Add its bin directory to ~/.config/zbs/local/shell.zsh.",
        )
    elif launcher.resolve() != sdk.resolve():
        yield (
            "Flutter SDK",
            "REVIEW",
            f"PATH selects {launcher} instead of {sdk}. Check the project SDK.",
        )
    else:
        yield "Flutter SDK", "PASS", str(sdk)

    dart = sdk.resolve().with_name("dart")
    if not executable(dart):
        yield "Flutter Dart", "REVIEW", "Check the Dart launcher in the Flutter SDK."
        return
    if stacks.is_shim(dart):
        yield "Flutter Dart", "INCOMPLETE", "Check the Dart shim and the selected SDK."
        return
    yield "Flutter Dart", "PASS", str(dart)
    dart_launcher = command("dart")
    if not dart_launcher:
        yield (
            "Dart on PATH",
            "REVIEW",
            "Add the Flutter SDK bin directory to PATH for dart and DevTools.",
        )
    elif dart_launcher.resolve() != dart.resolve():
        yield "Dart on PATH", "INFO", "Different Dart launcher. Check the project SDK."


def dotnet_checks(tools, launcher, deep):
    root = tools.toolchains.dotnet_root(launcher)
    # Apphosts can use a different runtime from the dotnet CLI.
    for key in DOTNET_ROOTS:
        configured = setting(key)
        if not configured:
            continue
        if not executable(configured / "dotnet") and not any(
            p.is_file() for p in configured.glob("host/fxr/*/libhostfxr.dylib")
        ):
            yield key, "REVIEW", "Check the runtime directory. No .NET host found."
        elif root and configured.resolve() != root:
            yield key, "INFO", "Apphost runtime differs from the dotnet launcher."
    if launcher and "shims" in launcher.parts:
        yield (
            ".NET SDK",
            "INCOMPLETE",
            "Check dotnet --list-sdks in the project. The manager shim was not run.",
        )
        if deep:
            yield (
                "NuGet",
                "INCOMPLETE",
                "Check dotnet nuget --help with the selected SDK.",
            )
        return
    sdks = dotnet_sdks(root)
    yield required(
        ".NET SDK",
        ", ".join(path.parent.name for path in sdks),
        "Select an SDK. A host or runtime alone is insufficient.",
    )
    if deep:
        nuget = [
            path.parent.name
            for path in sdks
            if (path.parent / "NuGet.CommandLine.XPlat.dll").is_file()
        ]
        yield required(
            "NuGet", ", ".join(nuget), "Check the NuGet files in the selected SDK."
        )


def toolchain_checks(tools, groups, deep):
    for group in groups:
        launchers = {}
        for package, names in COMMANDS.get(group, {}).items():
            for name in names:
                path = command(name)
                label = name
                if not path and name in MASON_SERVERS:
                    mason = mason_bin(tools.home) / name
                    if executable(mason):
                        path = mason
                        label = f"Neovim · {name}"
                launchers[name] = path
                if not path:
                    provider = tools.toolchains.provider(package, names)
                    hint = (
                        f"Check {provider}."
                        if provider
                        else "Select a version or repeat setup."
                    )
                    yield label, "REVIEW", f"Missing on PATH. {hint}"
                elif "shims" in path.parts:
                    yield (
                        label,
                        "INFO",
                        f"Manager shim at {path}. Verify the project version.",
                    )
                else:
                    yield label, "PASS", str(path.resolve() if deep else path)
                if name == "dotnet":
                    yield from dotnet_checks(tools, path, deep)
        if deep:
            if group == "zig":
                yield from zig_versions(tools.home, launchers)
            for name in {
                "dotnet": ("omnisharp",),
                "php": ("intelephense",),
                "devops": ("terraform-ls", "helm_ls"),
            }.get(group, ()):
                path = command(name)
                if name == "omnisharp" and not path:
                    path = command("OmniSharp")
                yield optional(name, path, "Optional Neovim language server.")


def zig_series(home, name, launcher):
    """Use local install metadata only. Never run a project version manager."""
    if not launcher or "shims" in launcher.parts:
        return None
    for directory in launcher.resolve().parents:
        if directory.parent.name == name and directory.parent.parent.name in (
            "Cellar",
            "installs",
        ):
            version = directory.name.split("_")[0]
            match = re.fullmatch(r"(\d+\.\d+)\.\d+", version)
            if match:
                return match[1]
    if name == "zls" and launcher == mason_bin(home) / name:
        receipt = launcher.parent.parent / "packages/zls/mason-receipt.json"
        if receipt.is_file():
            try:
                source = read_json(receipt)["source"]["id"]
                match = re.fullmatch(
                    r"pkg:github/zigtools/zls@v?(\d+\.\d+)\.\d+", source
                )
                if match:
                    return match[1]
            except (OSError, ValueError, TypeError, KeyError):
                pass
    return None


def zig_versions(home, launchers):
    zig = zig_series(home, "zig", launchers["zig"])
    zls = zig_series(home, "zls", launchers["zls"])
    if zig and zls and zig != zls:
        yield (
            "Zig and ZLS",
            "REVIEW",
            f"Different release series ({zig} and {zls}). Check ZLS compatibility.",
        )
