"""Use synthetic SDKs. Do not run project managers or contact devices."""

import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from zbs import diagnostics, doctor, software, stack_checks, stacks
from zbs.components import selected
from zbs.snapshots import PROFILE
from zbs.workspace import Workspace


@pytest.fixture
def ws(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(stacks, "APPLICATIONS", tmp_path / "Applications")
    monkeypatch.setattr(stacks, "LIBRARY", tmp_path / "Library")
    monkeypatch.setenv("PATH", str(home / "bin"))
    monkeypatch.setenv("HOMEBREW_PREFIX", str(home / "brew"))
    for key in (
        "ANDROID_HOME",
        "ANDROID_SDK_ROOT",
        "JAVA_HOME",
        "SDKMAN_DIR",
        "SDKMAN_CANDIDATES_DIR",
        "FLUTTER_ROOT",
        "FLUTTER_HOME",
        "FVM_CACHE_PATH",
        "RBENV_ROOT",
        "RVM_PATH",
        "rvm_path",
        "RUBY_ROOT",
        "DEVELOPER_DIR",
    ):
        monkeypatch.delenv(key, raising=False)
    return Workspace(Workspace.locate().root, home)


def binary(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nexit 99\n")
    path.chmod(0o755)
    return path


def make_jdk(path):
    for tool in ("java", "javac"):
        binary(path / "bin" / tool)
    return path


def rows(ws, groups, deep=True):
    read = Mock(side_effect=AssertionError("Unexpected subprocess"))
    return {
        label: (status, detail)
        for label, status, detail in stack_checks.checks(ws, groups, deep, read)
    }


def test_new_stacks_need_opt_in(ws):
    assert stacks.STACKS.isdisjoint(selected(ws))
    assert stacks.STACKS <= set(selected(ws, "all"))
    assert not rows(ws, ["shell"])
    for name in stacks.STACKS:
        assert selected(ws, name) == ["shell", name]


@pytest.mark.parametrize("manager", ["mise", "asdf", "rvm", "chruby", "rbenv", "ruby"])
def test_existing_ruby_not_replaced(ws, manager):
    binary(ws.home / "bin" / manager)
    tools = stacks.Tools(ws.home)

    assert set(tools.exclusions(["ruby"])) == {"rbenv", "ruby-build"}
    assert rows(ws, ["ruby"])["Ruby provider"][0] == "PASS"


def test_system_ruby_and_java_launchers_are_not_sdks(ws, monkeypatch):
    monkeypatch.setattr(
        stacks,
        "command",
        lambda name: (
            Path("/usr/bin") / name
            if name in ("java", "javac", "ruby", "bundle")
            else None
        ),
    )

    tools = stacks.Tools(ws.home)

    assert tools.exclusions(["ruby", "jvm"]) == {}
    assert rows(ws, ["ruby"])["bundle"][0] == "INFO"


@pytest.mark.parametrize(
    "location",
    [
        ".sdkman/candidates/java/current",
        ".sdkman/candidates/java/21-tem",
        "brew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home",
        "Library/Java/JavaVirtualMachines/temurin-21.jdk/Contents/Home",
        "Applications/Android Studio.app/Contents/jbr/Contents/Home",
    ],
)
def test_reuse_java_without_changing_environment(ws, location):
    java = make_jdk(ws.home / location)

    tools = stacks.Tools(ws.home)

    assert tools.java == java
    assert "openjdk@21" in tools.exclusions(["jvm"])
    assert rows(ws, ["jvm"])["JAVA_HOME"][0] == "INFO"


def test_java_home_requires_a_compiler(ws, monkeypatch):
    monkeypatch.setenv("JAVA_HOME", str(ws.home / "jre"))
    binary(ws.home / "jre/bin/java")

    assert rows(ws, ["jvm"])["JAVA_HOME"][0] == "REVIEW"
    assert "openjdk@21" not in stacks.Tools(ws.home).exclusions(["jvm"])

    binary(ws.home / "jre/bin/javac")
    assert "openjdk@21" in stacks.Tools(ws.home).exclusions(["jvm"])


def test_approved_bundle_skips_second_jdk_and_external_tools(ws, monkeypatch):
    binary(ws.home / "bin/adb")
    binary(ws.home / "bin/flutter")
    binary(ws.home / "bin/mise")
    groups = ["ruby", "jvm", "android", "flutter"]
    monkeypatch.setattr(software, "command_line_tools_available", lambda: True)
    checked = []

    def capture(*args, **kwargs):
        checked.extend(Path(args[-1].split("=", 1)[1]).read_text().splitlines())

    monkeypatch.setattr(diagnostics, "probe", capture)

    plan = software.inventory(ws, groups, [])
    diagnostics.homebrew(ws, groups)

    assert len(plan.brewfile) == 1 and 'cask "android-studio"' in plan.brewfile[0]
    assert checked == list(plan.brewfile)
    assert software.inventory(ws, ["jvm"], []).brewfile == ('brew "openjdk@21"',)


@pytest.mark.parametrize("key", ["ANDROID_HOME", "ANDROID_SDK_ROOT", None])
def test_android_discovery_never_launches_adb(ws, monkeypatch, key):
    sdk = ws.home / ("SDK with spaces" if key else "Library/Android/sdk")
    if key:
        monkeypatch.setenv(key, str(sdk))
    for path in (
        "platform-tools/adb",
        "cmdline-tools/16/bin/sdkmanager",
        "emulator/emulator",
    ):
        binary(sdk / path)
    (sdk / "platforms/android-35").mkdir(parents=True)
    monkeypatch.setattr(stacks.subprocess, "Popen", Mock(side_effect=AssertionError))

    report = rows(ws, ["android"])

    assert report["Android SDK"] == ("PASS", str(sdk))
    assert report["SDK platforms"] == ("PASS", "android-35")
    assert all(report[name][0] == "PASS" for name in ("adb", "sdkmanager", "emulator"))
    assert "android-platform-tools" in stacks.Tools(ws.home).exclusions(["android"])


def test_android_conflicting_variables(ws, monkeypatch):
    monkeypatch.setenv("ANDROID_HOME", str(ws.home / "missing"))
    monkeypatch.setenv("ANDROID_SDK_ROOT", str(ws.home))

    report = rows(ws, ["android"])

    assert report["ANDROID_SDK_ROOT"][0] == report["Android SDK"][0] == "REVIEW"


def test_flutter_uses_sdk_dart_without_starting_it(ws, monkeypatch):
    sdk = ws.home / "custom"
    monkeypatch.setenv("FLUTTER_ROOT", str(sdk))
    binary(sdk / "bin/flutter")
    dart = binary(sdk / "bin/dart")

    report = rows(ws, ["flutter"])

    assert report["Flutter Dart"] == ("PASS", str(dart))
    assert set(stacks.Tools(ws.home).exclusions(["flutter"])) == {"flutter"}
    assert not {"Android SDK", "Xcode", "JDK"}.intersection(report)


@pytest.mark.parametrize("name", ["fvm", "dart"])
def test_flutter_avoids_conflicts(ws, name):
    binary(ws.home / "bin" / name)
    assert "flutter" in stacks.Tools(ws.home).exclusions(["flutter"])
    assert rows(ws, ["flutter"])["Flutter SDK"][0] == "REVIEW"


@pytest.mark.parametrize("installed", [True, False])
def test_standalone_clt_is_not_full_xcode(ws, monkeypatch, installed):
    clt = stacks.LIBRARY / "Developer/CommandLineTools"
    binary(clt / "usr/bin/clang")
    monkeypatch.setenv("DEVELOPER_DIR", str(clt))
    if installed:
        binary(
            stacks.APPLICATIONS / "Xcode-beta.app/Contents/Developer/usr/bin/xcodebuild"
        )
    read = Mock(return_value="tool")

    report = {
        label: (status, detail)
        for label, status, detail in stack_checks.checks(ws, ["ios"], True, read)
    }

    assert report["Standalone CLT"][0] == "PASS"
    assert report["Xcode"][0] == "REVIEW"
    assert ("inactive" in report["Xcode"][1]) == installed
    assert read.call_count == 2
    assert "swiftlint" in stacks.Tools(ws.home).exclusions(["ios"])


@pytest.mark.parametrize("deep", [False, True])
def test_active_xcode_checks_only_available_ios_devices(ws, monkeypatch, deep):
    app = ws.home / "Custom.app"
    binary(app / "Contents/Developer/usr/bin/xcodebuild")
    monkeypatch.setenv("DEVELOPER_DIR", str(app))
    data = {
        "devices": {
            "runtime.iOS-26-1": [{"name": "private"}],
            "runtime.tvOS-26-1": [{}],
        }
    }
    read = Mock(
        side_effect=["swift", "swift-package", "xcodebuild", "simctl", json.dumps(data)]
    )

    report = {
        label: (status, detail)
        for label, status, detail in stack_checks.checks(ws, ["ios"], deep, read)
    }

    assert report["Standalone CLT"][0] == "INFO"
    assert report["Xcode"][0] == "PASS"
    assert ("iOS simulators" in report) == deep
    assert "swiftlint" not in stacks.Tools(ws.home).exclusions(["ios"])
    if deep:
        assert report["iOS simulators"] == ("PASS", "26.1: 1")
        read.assert_called_with(
            "xcrun", "simctl", "list", "devices", "available", "--json"
        )


def test_invalid_simulator_output_is_incomplete():
    assert stack_checks.simulators(lambda *_: "error")[1] == "INCOMPLETE"


def test_doctor_counts_issues_once_for_shared_jdk(ws, monkeypatch, capsys):
    profile = ws.home / PROFILE
    profile.parent.mkdir(parents=True)
    profile.write_text("shell,android,jvm")
    monkeypatch.setattr(doctor, "problems", lambda *_: [])

    status = doctor.doctor(ws)

    report = capsys.readouterr().out
    assert status == 1
    assert report.count("Select a JDK") == 1
    assert "3 item(s) to review" in report
    assert "Flutter" not in report


def test_stale_ruby_config_is_preserved_and_reported(ws, monkeypatch):
    monkeypatch.setenv("RBENV_ROOT", str(ws.home / "missing"))

    assert "rbenv" in stacks.Tools(ws.home).exclusions(["ruby"])
    assert rows(ws, ["ruby"])["Ruby provider"][0] == "REVIEW"


@pytest.mark.parametrize("alias", [True, False])
def test_apple_launchers_do_not_validate_java_home(ws, monkeypatch, alias):
    root = Path("/usr")
    if alias:
        root = ws.home / "linked"
        (root / "bin").mkdir(parents=True)
        for name in ("java", "javac"):
            (root / "bin" / name).symlink_to(Path("/usr/bin") / name)
    monkeypatch.setenv("JAVA_HOME", str(root))

    assert "openjdk@21" not in stacks.Tools(ws.home).exclusions(["jvm"])
    assert rows(ws, ["jvm"])["JAVA_HOME"][0] == "REVIEW"


def test_stale_sdk_setting_does_not_hide_an_installed_adb(ws, monkeypatch):
    monkeypatch.setenv("ANDROID_HOME", str(ws.home))
    adb = binary(ws.home / "Library/Android/sdk/platform-tools/adb")

    report = rows(ws, ["android"])

    assert report["Android SDK"][0] == "REVIEW"
    assert report["adb"] == ("PASS", str(adb))
    assert "android-platform-tools" in stacks.Tools(ws.home).exclusions(["android"])
