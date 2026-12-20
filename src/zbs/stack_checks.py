"""Separate missing tools from user-managed platform setup in zbs doctor."""

import json

from . import stacks
from .stacks import Tools, android_sdk, command, executable, jdk, setting, user_tool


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
    launcher = command("flutter")
    if not launcher:
        yield (
            "Flutter SDK",
            "REVIEW",
            f"{sdk} is outside PATH. Add its bin directory to ~/.config/zsh/local.zsh.",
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
