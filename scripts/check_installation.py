"""Run the real installer only on a disposable GitHub-hosted Mac."""

import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

from zbs import snapshots
from zbs.workspace import Workspace, output, run


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def prepare():
    require(
        sys.platform == "darwin"
        and os.getenv("GITHUB_ACTIONS") == "true"
        and os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.getenv("ZBS_RUNNER") == "github-hosted"
        and platform.machine() == os.getenv("EXPECTED_ARCH"),
        "Use the manual installation workflow on a GitHub-hosted Mac.",
    )
    os.environ.pop("PYTHONPATH", None)
    home = Path.home().resolve()
    source = home / ".local/share/chezmoi"
    require(not source.exists() and not source.is_symlink(), "Existing source.")
    require(not (home / snapshots.PROFILE).exists(), "Existing selection.")
    require(not (home / snapshots.BASE).exists(), "Existing backups.")
    run("git", "clone", "--no-hardlinks", os.environ["GITHUB_WORKSPACE"], source)
    os.chdir(source)
    require(
        output("git", "rev-parse", "HEAD") == os.environ["GITHUB_SHA"], "Wrong SHA."
    )
    # Supply the preview prerequisite separately so each prompt has one answer.
    run("brew", "install", "chezmoi")
    require(Path(output("chezmoi", "source-path")).resolve() == source, "Wrong source.")
    return Workspace(source, home)


def audit():
    run("./install.sh", "--audit", "--secrets")
    scan = subprocess.run(
        ["./install.sh", "--audit", "--json"],
        stdout=subprocess.PIPE,
        text=True,
        check=False,
    )
    report = json.loads(scan.stdout)
    require(report["scope"] == "full" and report["checks"], "Missing audit results.")
    for check in report["checks"]:
        print(check["name"], check["status"], check["summary"])
    # Host policy and preinstalled packages vary across runner images.
    require(
        scan.returncode == int(not report["ok"]) and not report["counts"]["ERROR"],
        "The online audit failed.",
    )
    if not report["ok"]:
        print("::warning::Review findings or incomplete coverage on this runner.")


def check_doctor(home):
    # The containers component installs clients only. Test an absent engine
    # explicitly, even when the runner happens to have a working runtime.
    run("zsh", "-lic", "zbs doctor", cwd=home)
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="zbs-check-") as folder:
        result = subprocess.run(
            ["zsh", "-lic", "zbs doctor --deep"],
            cwd=home,
            env=dict(
                os.environ,
                DOCKER_CONTEXT="",
                DOCKER_HOST=f"unix://{folder}/absent.sock",
            ),
            text=True,
            stdout=subprocess.PIPE,
        )
    print(result.stdout, end="")
    rows = [" ".join(line.split()) for line in result.stdout.splitlines()]
    require(
        result.returncode == 1
        and any(row.startswith("PASS Compose ") for row in rows)
        and "REVIEW Docker engine Local Docker engine unavailable. Check your runtime and context."
        in rows
        and rows[-1] == "1 item(s) to review.",
        "Expected only the deliberately unavailable Docker engine.",
    )


def check(ws):
    paths = [*ws.paths, snapshots.PROFILE]
    before = snapshots.state(ws.home, paths)
    args = ("--components", "all")
    print("Preview and cancel")
    run("./install.sh", "--plan", *args)
    require(snapshots.state(ws.home, paths) == before, "Preview changed targets.")
    run("./install.sh", "--apply", *args, input=b"\n")
    require(snapshots.state(ws.home, paths) == before, "Cancellation changed targets.")
    require(not snapshots.backups(ws.home), "Unexpected backup after cancellation.")

    print("Install all components")
    # Only on this disposable runner, allow replacement of preconfigured
    # shell files if the SDK preservation prompt appears.
    run("./install.sh", "--apply", *args, input=b"y\ny\n")
    ident = snapshots.last(ws.home)["backup"]
    try:
        installed = snapshots.state(ws.home, paths)
        profile = (ws.home / snapshots.PROFILE).read_text().strip()
        require(profile == ",".join(ws.components), "Missing components.")
        require(all(installed.values()), "Missing installed targets.")
        # Follow the documented author setup outside the managed Git config.
        for key, value in (("name", "zbs CI"), ("email", "ci@example.invalid")):
            run("git", "config", "--file", ws.home / ".gitconfig", "user." + key, value)
        print("Repeat installation and check the active shell")
        run("./install.sh", "--apply", *args, input=b"y\n")
        require(
            len(snapshots.backups(ws.home)) == 2, "Second installation did not run."
        )
        require(
            snapshots.state(ws.home, paths) == installed, "Reinstall changed files."
        )
        require(snapshots.last(ws.home)["backup"] == ident, "Lost the undo point.")
        check_doctor(ws.home)
        audit()
    finally:
        print("Verify backups and restore the original files")
        run("./install.sh", "--backups", "--verify")
        run("./install.sh", "--restore", ident, input=b"y\n")
        require(
            snapshots.state(ws.home, ws.paths) == {p: before[p] for p in ws.paths},
            "Restored files differ from the original files.",
        )
        require(
            (ws.home / snapshots.PROFILE).read_text().strip() == snapshots.INACTIVE,
            "zbs is still active.",
        )
        require(not output("chezmoi", "managed"), "Remaining managed targets.")
        print("Original files, permissions, links and absent targets verified.")


if __name__ == "__main__":
    check(prepare())
