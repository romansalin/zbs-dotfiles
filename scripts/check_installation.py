"""Run the real installer only on a disposable GitHub-hosted Mac."""

import json
import os
import platform
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from zbs import local, recovery, snapshots
from zbs.components import GIT_IGNORE, VSCODE
from zbs.workspace import Workspace, output, run

SKILL_LINK = ".claude/skills/zbs-dotfiles"
PERSONAL = [".gitconfig", GIT_IGNORE, *(str(local.DIRECTORY / n) for n in local.FILES)]
AUTHOR = {"user.name": "zbs CI", "user.email": "ci@example.invalid"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def require_host():
    require(
        sys.platform == "darwin"
        and os.getenv("GITHUB_ACTIONS") == "true"
        and os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.getenv("ZBS_RUNNER") == "github-hosted"
        and os.getenv("RUNNER_ENVIRONMENT") == "github-hosted"
        and platform.machine() == os.getenv("EXPECTED_ARCH"),
        "Use the manual installation workflow on a GitHub-hosted Mac.",
    )


def prepare():
    require_host()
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


def seed_settings(home):
    """Add only missing fixtures, leaving the runner's own configuration intact."""
    files = {
        ".zshrc": "alias prior_setup='echo original'\n",
        VSCODE: '// Previous editor settings\n{"editor.fontSize": 12,}\n',
        GIT_IGNORE: "*.runner-local\n",
        str(local.DIRECTORY / "shell.zsh"): "export ZBS_TEST_SHELL=loaded\n",
        str(local.DIRECTORY / "vscode.json"): '{"editor.fontSize": 19}\n',
        # Git reads ~/.gitconfig last, so existing identity settings take priority.
        str(local.DIRECTORY / "git.config"): (
            f"[user]\n name = {AUTHOR['user.name']}\n email = {AUTHOR['user.email']}\n"
            "[zbs]\n runner = loaded\n"
        ),
    }
    added = set()
    for name in [*files, SKILL_LINK]:
        path = snapshots.safe(home, name)
        if path.is_symlink() or path.exists():
            continue
        recovery.ensure_parents(home, path)
        if name == SKILL_LINK:
            path.symlink_to("previous-skill")
        else:
            with path.open("x") as stream:
                path.chmod(0o600)
                stream.write(files[name])
        added.add(name)
    return added


def expected_author(home):
    return {
        key: output("git", "config", "--default", fallback, "--get", key, cwd=home)
        for key, fallback in AUTHOR.items()
    }


def check_preferences(home, added, author):
    for key, expected in author.items():
        require(
            output("git", "config", "--get", key, cwd=home) == expected,
            "Git author changed.",
        )
    if str(local.DIRECTORY / "git.config") in added:
        require(
            output("git", "config", "--get", "zbs.runner", cwd=home) == "loaded",
            "Missing personal Git setting.",
        )
    if str(local.DIRECTORY / "vscode.json") in added:
        settings = json.loads((home / VSCODE).read_text())
        require(
            settings.get("editor.fontSize") == 19, "Missing personal VS Code setting."
        )
    if str(local.DIRECTORY / "shell.zsh") in added:
        run("zsh", "-lic", '[[ "$ZBS_TEST_SHELL" == loaded ]]', cwd=home)


def verify_restore(home, before, ident):
    print("Verify backups and restore the original files")
    run("./install.sh", "--backups", "--verify")
    run("./install.sh", "--restore", ident, input=b"y\n")
    originals = {p: v for p, v in before.items() if p != snapshots.PROFILE}
    require(
        snapshots.state(home, originals) == originals,
        "Restored files differ from the original files.",
    )
    require(
        (home / snapshots.PROFILE).read_text().strip() == snapshots.INACTIVE,
        "zbs is still active.",
    )
    require(not output("chezmoi", "managed"), "Remaining managed targets.")
    print("Original files, permissions, links and absent targets verified.")


@contextmanager
def installation(home, before, args):
    require_host()
    print("Install all components")
    ident = None
    try:
        # Allow replacement if the SDK preservation prompt appears.
        run("./install.sh", "--apply", *args, input=b"y\ny\n")
        ident = snapshots.last(home)["backup"]
        yield ident
    except (Exception, KeyboardInterrupt):
        # Extension or editor setup can fail after the file operation completes.
        # Never infer completion from a backup alone or replace the original error.
        try:
            if not recovery.pending(home):
                ident = ident or snapshots.last(home).get("backup")
                if ident and any(p.name == ident for p in snapshots.backups(home)):
                    verify_restore(home, before, ident)
        except Exception as exc:
            print(f"::error::Restore also failed: {exc}", file=sys.stderr)
        raise
    else:
        verify_restore(home, before, ident)


def check(ws):
    require_host()
    print("Prepare a preconfigured home")
    added = seed_settings(ws.home)
    author = expected_author(ws.home)
    paths = {*ws.paths, snapshots.PROFILE, *PERSONAL}
    before = snapshots.state(ws.home, paths)
    args = ("--components", "all")
    print("Preview and cancel")
    run("./install.sh", "--plan", *args)
    require(snapshots.state(ws.home, paths) == before, "Preview changed targets.")
    run("./install.sh", "--apply", *args, input=b"\n")
    require(snapshots.state(ws.home, paths) == before, "Cancellation changed targets.")
    require(not snapshots.backups(ws.home), "Unexpected backup after cancellation.")

    with installation(ws.home, before, args) as ident:
        installed = snapshots.state(ws.home, paths)
        profile = (ws.home / snapshots.PROFILE).read_text().strip()
        require(profile == ",".join(ws.components), "Missing components.")
        require(all(installed[name] for name in ws.paths), "Missing installed targets.")
        require(
            all(installed[name] == before[name] for name in PERSONAL),
            "Installation changed personal files.",
        )
        for name in added.intersection({".zshrc", VSCODE, SKILL_LINK}):
            require(installed[name] != before[name], f"Did not replace {name}.")
        check_preferences(ws.home, added, author)
        print("Repeat installation and check the active shell")
        run("./install.sh", "--apply", *args, input=b"y\n")
        require(
            len(snapshots.backups(ws.home)) == 2, "Second installation did not run."
        )
        require(
            snapshots.state(ws.home, paths) == installed, "Reinstall changed files."
        )
        require(snapshots.last(ws.home)["backup"] == ident, "Lost the undo point.")
        check_preferences(ws.home, added, author)
        check_doctor(ws.home)
        audit()


if __name__ == "__main__":
    check(prepare())
