"""Two decisions. Trust immutable code first, then approve its exact effects."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from . import recovery, terminal, transaction, wizard
from . import snapshots as s
from .components import extensions, packages
from .configuration import difference, override_counts, plan, printable, version
from .installer import apply_files, check_git_config, source_check
from .migrations import Migration, classify
from .revisions import (
    Checkout,
    ancestor,
    git,
    local_version,
    materialize,
    paths,
    release_version,
    resolve,
)
from .workspace import Workspace, output


def metadata(ws, rev):
    if git(ws, "ls-tree", "--name-only", rev, "--", "pyproject.toml"):
        return version(git(ws, "show", rev + ":pyproject.toml"))
    return None


def source_preview(current, checkout, tip, label, detail):
    ws = current.ws
    head = checkout.head
    terminal.title("Update available")
    print(
        printable(
            f"  {metadata(ws, head) or head[:12]} → {metadata(ws, tip) or tip[:12]} ({label})"
        )
    )
    print(f"  {head} → {tip}")
    catalog = json.loads(git(ws, "show", tip + ":scripts/components.json"))
    if not isinstance(catalog, dict) or not all(
        isinstance(item, dict) and isinstance(item.get("label"), str)
        for item in catalog.values()
    ):
        raise ValueError("Invalid incoming component catalog.")
    added = catalog.keys() - ws.components.keys()
    removed = ws.components.keys() - catalog.keys()
    terminal.row("Components", f"{len(added)} new · {len(removed)} removed")
    for key in sorted(added):
        print(printable(f"  + {key} · {catalog[key]['label']}"))
    for key in sorted(removed):
        print(printable(f"  - {key}"))
    incoming = set(paths(ws, tip))
    terminal.row(
        "Managed paths",
        f"{len(incoming - set(ws.paths))} new · {len(set(ws.paths) - incoming)} retired",
    )
    terminal.row("Local differences", str(len(current.changes)))
    terminal.row(
        "Personal settings", f"{sum(override_counts(current).values())} preserved"
    )
    print(
        "  Static preview. Check the new templates and migrations before you trust this commit."
    )
    for text in (
        git(ws, "log", "--no-show-signature", "--oneline", f"{head}..{tip}"),
        git(
            ws,
            "diff",
            "--no-color",
            "--no-ext-diff",
            "--no-textconv",
            "--patch" if detail else "--stat",
            head,
            tip,
            "--",
        ),
    ):
        for line in text.splitlines():
            print(printable(line))


def dependencies(p):
    result = {f"{k} {n}" for k, n, *_ in packages(p.ws, p.groups)}
    result.update("extension " + ext for ext in extensions(p.ws, p.groups))
    if "nvim" in p.groups:
        result.update("Mason " + n for n in p.ws.components["nvim"].get("mason", []))
        lock = s.read_json(p.folder / ".config/nvim/lazy-lock.json")
        result.update(
            "plugin " + name + " " + spec["commit"][:12] for name, spec in lock.items()
        )
    return result


def review(current, incoming, migration, previous, *, detail=False):
    baseline = recovery.applied_files(current.ws, previous)
    changes = list(classify(current, incoming, migration, baseline))
    terminal.title("Configuration changes")
    terminal.row("Selected", ", ".join(incoming.groups))
    terminal.row(
        "Configuration",
        f"{len(changes)} differences · {sum(c.kind == 'conflict' for c in changes)} conflicts",
    )
    for name in sorted(current.owners.keys() - incoming.owners.keys()):
        terminal.row("Keep unmanaged", name)
    for change in changes:
        terminal.row(
            change.kind,
            change.name
            if change.source == change.name
            else f"{change.source} → {change.name}",
        )
    for item in sorted(dependencies(incoming) - dependencies(current)):
        terminal.row("New dependency", item)
    print("  No software installation. Use zbs plan and zbs apply separately.")
    for change in changes:
        change.resolve(current, incoming)
        if change.kind != "local only":
            difference(
                current.ws.home,
                incoming.folder,
                change.name,
                old="Mac",
                new=change.kind,
                private=detail
                and change.merged is not None
                and wizard.confirm(
                    "Show the merged diff including private values?", "Show"
                ),
            )
    profile = incoming.folder / s.PROFILE
    old = current.ws.home / s.PROFILE
    if incoming.before[s.PROFILE] is not None:
        profile.chmod(old.stat().st_mode & 0o777)
    if (
        incoming.groups == current.groups
        and incoming.ws.components == current.ws.components
        and not old.exists()
    ):
        profile.unlink()
    if s.fingerprint(profile) != incoming.before[s.PROFILE]:
        terminal.row("Save selection", s.PROFILE)
    return s.state(incoming.folder, incoming.after)


def execute(checkout, tip, channel, current, incoming, migration, desired):
    ws = current.ws
    home = ws.home
    op = transaction.begin(checkout, tip, channel, incoming, desired, migration.origins)
    current.verify_inputs()
    incoming.verify_inputs()
    checkout.switch(tip)
    transaction.publish(home, op, "applying")
    # Reload the new catalog even if it has the same file names.
    active = Workspace(ws.root, home)
    source_check(active)
    current.verify_inputs()
    incoming.verify_inputs()
    if active.components != incoming.ws.components or active.paths != incoming.ws.paths:
        raise ValueError("Source changed. Preview again.")
    # Verify the checked out sources against the trusted preview as well.
    Checkout(active, checkout.branch, tip).check()
    with recovery.guidance(home, op["backup"]):
        # Keep chezmoi state current for plain, unchanged-profile updates.
        # Templates, merges and migrations use the approved staged bytes.
        if (
            desired == incoming.after
            and not current.changes
            and desired != op["before"]
            and desired[s.PROFILE] == op["before"][s.PROFILE]
            and all(
                not Path(output("chezmoi", "source-path", home / name)).name.endswith(
                    ".tmpl"
                )
                for name in incoming.owners
                if desired[name] != op["before"][name]
            )
        ):
            apply_files(
                active,
                incoming.groups,
                list(incoming.owners),
                op["before"],
                incoming.local,
                changed={
                    name
                    for name in incoming.owners
                    if desired[name] != op["before"][name]
                },
            )
        recovery.finish(home, active.paths + [s.PROFILE], "resume", initial=True)
    transaction.complete(home, op)


def update(ws, detail=False, *, check=False, channel=None):
    source_check(ws)
    checkout = Checkout.read(ws)
    checkout.check()
    head = checkout.head
    saved = transaction.channel(ws.home)
    channel = channel or saved
    previous = s.last(ws.home)
    with plan(ws) as current:
        tip, label = resolve(ws, checkout.branch, channel)
        if tip == head or ancestor(ws, tip, head):
            print(
                "zbs is up to date."
                if tip == head
                else "Local revision is newer. No downgrade."
            )
            if (
                channel != saved
                and not check
                and wizard.confirm(f"Use {channel} for future updates?", "Save")
            ):
                checkout.check()
                transaction.save_channel(ws.home, channel)
            return
        if not ancestor(ws, head, tip):
            raise ValueError("Not a fast-forward. Resolve local commits manually.")
        release = local_version(ws, metadata(ws, head)) if channel == "stable" else None
        if release and release > release_version(label):
            print("Local version is newer. No downgrade.")
            return
        checkout.collisions(head, tip)
        source_preview(current, checkout, tip, label, detail)
        if check or not wizard.confirm(f"Trust {tip} to render a preview?", "Update"):
            return
        current.verify_inputs()
        checkout.check()
        with tempfile.TemporaryDirectory(prefix="zbs-source-") as tmp:
            source = materialize(ws, tip, Path(tmp))
            migration = Migration.build(current, source)
            with plan(source, migration.groups, current.local) as incoming:
                desired = review(current, incoming, migration, previous, detail=detail)
                if desired.get(".config/git/config") != incoming.before.get(
                    ".config/git/config"
                ):
                    check_git_config(ws)
                if not wizard.confirm(f"Apply the reviewed update {tip}?", "Update"):
                    return
                checkout.check()
                current.verify()
                incoming.verify()
                if (
                    s.state(incoming.folder, desired) != desired
                    or s.last(ws.home) != previous
                    or transaction.channel(ws.home) != saved
                ):
                    raise ValueError("Plan changed. Preview again.")
                checkout.check()
                checkout.collisions(head, tip)
                execute(checkout, tip, channel, current, incoming, migration, desired)
