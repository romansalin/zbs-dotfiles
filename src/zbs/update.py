"""Guarded fast-forward updates for the active source."""

import subprocess
import tempfile
from pathlib import Path

from . import recovery
from .components import selected, targets
from .installer import apply_files, render, source_check
from .local import Local
from .snapshots import PROFILE, backup, last, state
from .wizard import confirm
from .workspace import Workspace, git_environment, output


def git(ws: Workspace, *args):
    # Git errors can echo private configuration values or a remote URL.
    try:
        return output(
            "git",
            "--no-pager",
            "--no-optional-locks",
            "-c",
            "core.fsmonitor=false",
            "-C",
            ws.root,
            *args,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        raise ValueError(
            f"Git {args[0]} failed. Check your Git configuration and upstream."
        ) from None


def update(ws: Workspace, detail):
    """Fetch only the configured upstream. Do not run incoming code before consent."""
    local = Local.load(ws.home)
    ws.require_repository()
    source_check(ws)
    groups = selected(ws)
    if not groups:
        raise ValueError("zbs is inactive. Run ./install.sh to select components.")
    names = targets(ws, groups)
    head = git(ws, "rev-parse", "HEAD")
    branch = git(ws, "branch", "--show-current")
    upstream = git(ws, "for-each-ref", "--format=%(upstream)", f"refs/heads/{branch}")
    if not branch or not upstream.startswith("refs/remotes/"):
        raise ValueError(
            "No tracking branch. Configure a remote upstream before zbs update."
        )
    remote = git(ws, "config", "--get", f"branch.{branch}.remote")
    before = state(ws.home, names + [PROFILE])

    def clean():
        ws.require_repository()
        if (
            git(ws, "status", "--porcelain", "--untracked-files=all")
            or git(ws, "rev-parse", "HEAD") != head
        ):
            raise ValueError(
                "The source has local changes. Save them before the update."
            )
        if git(ws, "branch", "--show-current") != branch:
            raise ValueError("The branch changed. Start again.")
        if set(
            output("chezmoi", "managed", "-i", "files,symlinks").splitlines()
        ) != set(names):
            raise ValueError("Unexpected managed paths. Inspect chezmoi status.")
        if output("chezmoi", "status", "--include=files,symlinks"):
            raise ValueError(
                "Local targets differ. Inspect chezmoi diff before the update."
            )

    clean()
    git(ws, "fetch", "--no-tags", "--", remote)
    tip = git(ws, "rev-parse", "--verify", upstream)
    if head == tip:
        print("zbs is up to date.")
        return
    if subprocess.call(
        ["git", "merge-base", "--is-ancestor", head, tip],
        env=git_environment(),
        stderr=subprocess.DEVNULL,
    ):
        raise ValueError("Not a fast-forward. Resolve local commits manually.")
    print(f"{branch} {head[:10]} -> {tip[:10]}", flush=True)
    print(git(ws, "log", "--oneline", f"{head}..{tip}"))
    print(
        git(
            ws,
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--patch" if detail else "--stat",
            head,
            tip,
        )
    )
    if git(
        ws,
        "diff",
        "--name-only",
        head,
        tip,
        "--",
        "scripts/managed.txt",
        "scripts/components.json",
    ):
        raise ValueError(
            "The target or component list changed. Inspect it before a manual upgrade."
        )
    print(
        "This will advance the source and apply the selected files. No package upgrades."
    )
    if not confirm("Trust this revision and apply it?", "Update"):
        return
    local.verify(ws.home)
    clean()
    ident = backup(ws.home, before, "before update " + head)
    with recovery.guidance(ws.home, ident):
        git(ws, "merge", "--ff-only", "--no-overwrite-ignore", tip)
        with tempfile.TemporaryDirectory(prefix="zbs-update-") as tmp:
            local.verify(ws.home)
            desired = render(ws, Path(tmp), groups, names, local)
            recovery.stage(
                ws.home, ident, Path(tmp), desired, last(ws.home).get("origins", {})
            )
        apply_files(ws, groups, names, before, local)
        recovery.finish(ws.home, ws.paths + [PROFILE], "resume", initial=True)
    print(
        "Updated. Open a new terminal tab. Use ./install.sh --plan for new dependencies."
    )
