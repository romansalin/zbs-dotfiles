"""Run the editor's Format Document command in a temporary macOS profile."""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = Path("/Applications/Visual Studio Code.app/Contents")
LANGUAGES = ("typescript", "python", "go", "rust")


def profile(base, env):
    data = base / "profile"
    settings = data / "User/settings.json"
    settings.parent.mkdir(parents=True)
    template = (
        ROOT
        / "private_Library/Application Support/private_Code/User/settings.json.tmpl"
    )
    config = json.loads(
        subprocess.check_output(
            ["chezmoi", "--source", str(ROOT), "execute-template"],
            input=template.read_bytes(),
            cwd=base,
            env=env,
            timeout=30,
        )
    )
    # Keep the real language overrides. Isolate background services in this test profile.
    config.update(
        {
            "telemetry.telemetryLevel": "off",
            "extensions.autoUpdate": False,
            "extensions.autoCheckUpdates": False,
            "update.mode": "none",
            "git.enabled": False,
            "go.toolsManagement.autoUpdate": False,
            "go.showWelcome": False,
            "python.defaultInterpreterPath": sys.executable,
            "black-formatter.interpreter": [sys.executable],
            "rust-analyzer.checkOnSave": False,
            "rust-analyzer.cargo.offline": True,
            "files.autoSave": "off",
        }
    )
    settings.write_text(json.dumps(config))
    return data


def run_host(command, directory, env, suite):
    with subprocess.Popen(
        command,
        env=env,
        cwd=directory,
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    ) as process:
        try:
            status = process.wait(timeout=240)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            os.killpg(process.pid, signal.SIGKILL)
            raise
        finally:
            result = suite / "results.json"
            results = json.loads(result.read_text()) if result.exists() else {}
            for lang in LANGUAGES:
                row = results.get(lang, {})
                print(
                    lang,
                    row.get("provider") or row.get("error", "No result"),
                    flush=True,
                )
    if status or not all(results.get(lang, {}).get("provider") for lang in LANGUAGES):
        raise ValueError(f"VS Code integration tests failed (exit {status}).")


def check(base):
    if (
        os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted"
        or sys.platform != "darwin"
    ):
        raise ValueError("Run the VS Code job on a GitHub-hosted macOS runner.")
    folder, suite = base / "sample", base / "suite"
    exts = base / "extensions"
    for path in (folder / "src", suite, exts, base / "tmp"):
        path.mkdir(parents=True)
    (folder / "go.mod").write_text("module example.invalid/zbs\n\ngo 1.21\n")
    (folder / "Cargo.toml").write_text(
        '[package]\nname = "sample"\nversion = "0.1.0"\nedition = "2021"\n'
    )
    (suite / "package.json").write_text(
        json.dumps(
            {
                "name": "zbs-formatter-checks",
                "publisher": "zbs",
                "version": "0.0.0",
                "engines": {"vscode": "^1.90.0"},
            }
        )
    )
    script = suite / "formatters.js"
    shutil.copy2(ROOT / "tests/vscode/formatters.js", script)
    rust_bin = Path(
        subprocess.check_output(
            ["rustup", "which", "rustc"], text=True, timeout=15
        ).strip()
    ).parent
    env = dict(
        HOME=os.environ["HOME"],
        USER=os.environ["USER"],
        TMPDIR=str(base / "tmp"),
        LANG="en_US.UTF-8",
        PATH=f"{rust_bin}:{os.environ['PATH']}",
        GOPROXY="off",
        GOTOOLCHAIN="local",
        CARGO_NET_OFFLINE="true",
        GIT_CONFIG_NOSYSTEM="1",
        SHELL="/bin/zsh",
    )
    args = [f"--user-data-dir={profile(base, env)}", f"--extensions-dir={exts}"]
    config = json.loads((base / "profile/User/settings.json").read_text())
    ids = [config[f"[{language}]"]["editor.defaultFormatter"] for language in LANGUAGES]
    catalog = (
        (ROOT / "dot_config/private_mac-setup/extensions.txt").read_text().splitlines()
    )
    if not set(ids).issubset(catalog):
        raise ValueError("Unlisted formatter in generated settings.")
    cli = APP / "Resources/app/bin/code"
    install = [option for name in ids for option in ("--install-extension", name)]
    subprocess.run([cli, *args, *install], env=env, cwd=base, timeout=300, check=True)
    command = [
        APP / "MacOS/Code",
        *args,
        "--new-window",
        # Only the generated project is opened in this throwaway profile.
        "--disable-workspace-trust",
        "--use-mock-keychain",
        "--skip-welcome",
        "--skip-release-notes",
        "--disable-updates",
        "--disable-telemetry",
        f"--extensionDevelopmentPath={suite}",
        f"--extensionTestsPath={script}",
        folder,
    ]
    run_host(command, base, env, suite)


if __name__ == "__main__":
    try:
        with tempfile.TemporaryDirectory(prefix="zbs-code-", dir="/private/tmp") as tmp:
            check(Path(tmp))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(f"VS Code checks: {exc}")
