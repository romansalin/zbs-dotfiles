"""Resolve a remote ref once. Never switch to a moving ref or run checkout hooks."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from .snapshots import safe
from .workspace import Workspace, git_environment


def command(ws, *args):
    return [
        "git",
        "--no-pager",
        "--no-optional-locks",
        "--no-replace-objects",
        "-c",
        "core.fsmonitor=false",
        "-c",
        "core.hooksPath=/dev/null",
        "-c",
        "submodule.recurse=false",
        "-C",
        ws.root,
        *args,
    ]


def raw(ws, *args, data=None):
    result = subprocess.run(
        command(ws, *args),
        input=data,
        env=git_environment(GIT_NO_LAZY_FETCH="1"),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    if result.returncode:
        raise ValueError(
            f"Git {args[0]} failed. Check your Git configuration and upstream."
        )
    return result.stdout


def git(ws, *args):
    return raw(ws, *args).decode().rstrip("\n")


def ancestor(ws, a, b):
    result = subprocess.run(
        command(ws, "merge-base", "--is-ancestor", a, b),
        env=git_environment(),
        stderr=subprocess.DEVNULL,
    )
    if result.returncode not in (0, 1):
        raise ValueError("Cannot verify Git ancestry.")
    return result.returncode == 0


def semver(tag):
    """Stable SemVer only. Build metadata does not affect precedence."""
    match = re.fullmatch(
        r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?",
        tag,
    )
    return tuple(map(int, match.groups())) if match else None


def release_version(tag):
    version = semver(tag)
    if version is None:
        raise ValueError("Expected a stable release tag.")
    return version


def local_version(ws, version):
    tags = git(ws, "tag", "--points-at", "HEAD").splitlines()
    values = [semver(tag) for tag in [*tags, version or ""]]
    return max((v for v in values if v), default=None)


def stable(ws, remote):
    refs = {}
    for line in git(ws, "ls-remote", "--tags", "--", remote).splitlines():
        oid, ref = line.split("\t")
        name = ref.removeprefix("refs/tags/").removesuffix("^{}")
        if semver(name):
            if ref.endswith("^{}"):
                refs[name] = oid
            else:
                refs.setdefault(name, oid)
    if not refs:
        raise ValueError("No stable SemVer tags on this remote.")
    latest = max(refs, key=release_version)
    if any(
        semver(n) == semver(latest) and oid != refs[latest] for n, oid in refs.items()
    ):
        raise ValueError("Ambiguous stable tags with equal precedence.")
    return refs[latest], latest


def resolve(ws, branch, channel):
    remote = git(ws, "for-each-ref", "--format=%(upstream:remotename)", branch)
    upstream = git(ws, "for-each-ref", "--format=%(upstream:remoteref)", branch)
    if not remote and channel:
        remote = "origin"
    if (
        not remote
        or remote == "."
        or (not channel and not upstream.startswith("refs/heads/"))
    ):
        raise ValueError(
            "No tracking branch. Configure a remote upstream before zbs update."
        )
    if channel == "stable":
        oid, label = stable(ws, remote)
    else:
        ref = "refs/heads/main" if channel == "main" else upstream
        oid = git(ws, "ls-remote", "--exit-code", "--refs", "--", remote, ref).split(
            "\t"
        )[0]
        label = ref
    if not re.fullmatch("[a-f0-9]{40}|[a-f0-9]{64}", oid):
        raise ValueError("Invalid remote revision.")
    git(
        ws,
        "fetch",
        "--no-tags",
        "--no-write-fetch-head",
        "--no-recurse-submodules",
        "--no-auto-maintenance",
        "--refmap=",
        "--",
        remote,
        oid,
    )
    if git(ws, "rev-parse", "--verify", oid + "^{commit}") != oid:
        raise ValueError("Expected a commit.")
    return oid, label


def paths(ws, rev):
    return git(ws, "show", rev + ":scripts/managed.txt").splitlines()


def tree(ws, rev):
    entries = {}
    for row in raw(ws, "ls-tree", "-rz", rev).split(b"\0"):
        if not row:
            continue
        info, name = row.split(b"\t", 1)
        mode, kind, oid = info.decode().split()
        if mode not in ("100644", "100755") or kind != "blob":
            raise ValueError("Updates require ordinary source files.")
        entries[name.decode()] = (mode, oid)
    return entries


def materialize(ws, rev, folder):
    """Read exact blobs, ignoring archive attributes and external filters."""
    entries = tree(ws, rev)

    blobs = BytesIO(
        raw(
            ws,
            "cat-file",
            "--batch",
            data="".join(oid + "\n" for _, oid in entries.values()).encode(),
        )
    )
    for name, (mode, oid) in entries.items():
        header = blobs.readline().split()
        if header[:2] != [oid.encode(), b"blob"] or ".git" in Path(name.lower()).parts:
            raise ValueError("Invalid Git tree.")
        path = safe(folder, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as file:
            file.write(blobs.read(int(header[2])))
        if blobs.read(1) != b"\n":
            raise ValueError("Invalid Git blob.")
        path.chmod(int(mode, 8) & 0o777)
    return Workspace(folder, ws.home)


@dataclass(frozen=True)
class Checkout:
    ws: Workspace
    branch: str
    head: str

    @classmethod
    def read(cls, ws):
        ws.require_repository()
        branch = git(ws, "symbolic-ref", "HEAD")
        if not branch.startswith("refs/heads/"):
            raise ValueError("Check out a local branch first.")
        return cls(ws, branch, git(ws, "rev-parse", "HEAD"))

    def check(self, revision=None):
        ws = self.ws
        revision = revision or self.head
        if self != Checkout.read(ws):
            raise ValueError("Branch or revision changed. Preview again.")
        directory = Path(git(ws, "rev-parse", "--absolute-git-dir"))
        for marker in (
            "MERGE_HEAD",
            "REBASE_HEAD",
            "CHERRY_PICK_HEAD",
            "rebase-merge",
            "rebase-apply",
            "BISECT_LOG",
            "REVERT_HEAD",
            "sequencer",
            "index.lock",
        ):
            if (directory / marker).exists():
                raise ValueError("Finish the current Git operation first.")
        if (
            git(ws, "ls-files", "--others", "--exclude-standard")
            or git(
                ws,
                "diff",
                "--cached",
                "--no-ext-diff",
                "--no-textconv",
                "--name-only",
                revision,
                "--",
            )
            or git(ws, "diff", "--no-ext-diff", "--no-textconv", "--name-only", "--")
            or any(
                not entry.startswith("H ")
                for entry in git(ws, "ls-files", "-v").splitlines()
            )
        ):
            raise ValueError(
                "The source has local changes. Save them before the update."
            )

    def collisions(self, old, new):
        # A two-tree checkout may otherwise overwrite an ignored path.
        before, after = tree(self.ws, old), tree(self.ws, new)
        for name in after.keys() - before.keys():
            path = safe(self.ws.root, name)
            if os.path.lexists(path):
                raise ValueError("Incoming path collides with a local file.")
        rules = {
            n for n in before.keys() | after.keys() if Path(n).name == ".gitignore"
        }
        if any(before.get(n) != after.get(n) for n in rules):
            self.check_ignored({n: after[n][1] for n in rules if n in after})

    def check_ignored(self, rules):
        """Before read-tree, ask Git what would become untracked under the new rules."""
        ignored = raw(
            self.ws, "ls-files", "-z", "--others", "--ignored", "--exclude-standard"
        )
        if not ignored:
            return
        with tempfile.TemporaryDirectory(prefix="zbs-ignore-") as tmp:
            for name, oid in rules.items():
                path = safe(Path(tmp), name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw(self.ws, "cat-file", "blob", oid))
            result = subprocess.run(
                command(
                    self.ws,
                    f"--work-tree={tmp}",
                    "check-ignore",
                    "--no-index",
                    "-z",
                    "--stdin",
                ),
                input=ignored,
                env=git_environment(),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            if result.returncode or result.stdout != ignored:
                raise ValueError(
                    "Incoming ignore rules can expose local files. Move them outside the source first."
                )

    def switch(self, target):
        self.check()
        self.collisions(self.head, target)
        git(self.ws, "read-tree", "-m", "-u", self.head, target)
        self.advance(target)

    def advance(self, target):
        self.check(target)
        git(self.ws, "update-ref", "-m", "zbs update", self.branch, target, self.head)
        Checkout(self.ws, self.branch, target).check()
