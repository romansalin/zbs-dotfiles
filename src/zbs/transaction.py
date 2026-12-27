"""Coordinate the source transition with the existing verified file journal."""

from __future__ import annotations

import hashlib
import json
import re

from . import local, recovery, wizard
from . import snapshots as s
from .configuration import UPDATE
from .local import Local
from .revisions import Checkout, ancestor, git, paths

CHANNEL = s.BASE + "/channel.json"


def channel(home):
    path = s.safe(home, CHANNEL)
    if not path.is_symlink() and not path.exists():
        return None
    value = s.read_json(path).get("channel")
    if value not in ("main", "stable"):
        raise ValueError("Unknown update channel.")
    return value


def save_channel(home, value):
    path = s.safe(home, CHANNEL)
    if value:
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        s.atomic_json(path, {"channel": value})
    else:
        path.unlink(missing_ok=True)


def checksum(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def publish(home, op, phase):
    op["phase"] = phase
    s.atomic_json(s.safe(home, UPDATE), dict(op, checksum=checksum(op)))


def read(ws, *, allow_completed_elsewhere=False):
    path = s.safe(ws.home, UPDATE)
    if not path.is_symlink() and not path.exists():
        return {}
    op = s.read_json(path)
    digest = op.pop("checksum", None)
    if (
        digest != checksum(op)
        or op.get("version") != 1
        or op.get("phase")
        not in ("preparing", "switching", "applying", "rolling back", "complete")
    ):
        raise ValueError("Invalid update journal.")
    if op.get("root") != str(ws.root) and not (
        allow_completed_elsewhere and op["phase"] == "complete"
    ):
        raise ValueError("Update journal belongs to a different checkout.")
    return op


def pending(ws):
    return read(ws, allow_completed_elsewhere=True).get("phase") not in (
        None,
        "complete",
    )


def begin(checkout, tip, selection, incoming, desired, origins):
    home = checkout.ws.home
    before = {n: incoming.before[n] for n in desired}
    previous = s.last(home)
    ident = s.backup(home, before, "before update " + checkout.head)
    op: dict = dict(
        version=1,
        branch=checkout.branch,
        root=str(checkout.ws.root),
        old=checkout.head,
        new=tip,
        channel=selection,
        prior_channel=channel(home),
        backup=ident,
        before=before,
        after=desired,
        previous=previous,
        local=list(incoming.local.fingerprints),
        applied=incoming.after,
        origins=origins,
    )
    publish(home, op, "preparing")
    recovery.stage(
        home, ident, incoming.folder, desired, origins, applied=incoming.after
    )
    publish(home, op, "switching")
    return op


def completed_record(op):
    """Advance the comparison base even if the last file undo point stays put."""
    if op["before"] == op["after"]:
        record = {"files": {}, **op["previous"]}
    else:
        record = {"backup": op["backup"], "files": op["after"]}
    return dict(record, origins=op["origins"], applied=op["applied"])


def complete(home, op):
    if s.state(home, op["after"]) != op["after"]:
        raise ValueError("Update verification failed.")
    s.atomic_json(s.safe(home, s.LAST), completed_record(op))
    save_channel(home, op["channel"])
    publish(home, op, "complete")
    print("Updated. Open a new terminal tab. Use zbs plan to check software.")


def verify_restored_state(ws, op, record, live):
    """An undo creates its own backup even when it restores the entire update."""
    if op["phase"] not in ("complete", "rolling back") or live != op["after"]:
        raise ValueError("A later operation changed the applied configuration.")
    current = list(local.fingerprints(local.inputs(ws.home)))
    if current != op["local"]:
        changed = [
            name
            for i, name in enumerate(local.FILES)
            if current[i : i + 1] != op["local"][i : i + 1]
        ]
        raise ValueError(
            f"Personal settings changed in {', '.join(changed)}. "
            "Review the changes before rollback."
        )
    if not isinstance(record.get("backup"), str) or "applied" not in record:
        raise ValueError("Missing file operation metadata.")
    # Deselecting a component may drop its baseline without touching its
    # files. The entire live selection was already compared with the update.
    applied = record["applied"]
    missing = op["applied"].keys() - applied.keys()
    if (
        record["origins"] != op["origins"]
        or not applied.items() <= op["applied"].items()
        or missing.intersection(record["files"])
    ):
        raise ValueError("A later operation changed the applied configuration.")
    backup = s.select(ws.home, record["backup"])
    saved, _ = s.load(backup, recovery.allowed_paths(ws))
    if saved.keys() != record["files"].keys():
        raise ValueError("The latest file operation does not match its backup.")
    for name, value in s.state(ws.home, saved).items():
        if value != record["files"][name]:
            raise ValueError(
                f"Personal change detected in {name}. Save it separately before rollback."
            )


def verify(ws, op):
    home = ws.home
    checkout = Checkout.read(ws)
    old, new = op["old"], op["new"]
    if not all(
        re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", rev) for rev in (old, new)
    ) or not ancestor(ws, old, new):
        raise ValueError("Invalid update revisions.")
    if (
        checkout.branch != op["branch"]
        or checkout.head not in (old, new)
        or (op["phase"] == "complete" and checkout.head != new)
    ):
        raise ValueError("Branch or revision changed since update.")
    allowed = paths(ws, new) + [s.PROFILE]
    folder = s.select(home, op["backup"])
    before, _ = s.load(folder, allowed)
    after = op["after"]
    if before != op["before"] or before.keys() != after.keys():
        raise ValueError("Backup does not match update.")
    live = s.state(home, before)
    for name, value in live.items():
        if value not in (before[name], after[name]) or (
            op["phase"] == "complete" and value != after[name]
        ):
            raise ValueError(
                f"Personal change detected in {name}. Save it separately before rollback."
            )
    if channel(home) not in (op["channel"], op["prior_channel"]):
        raise ValueError("The channel changed after this update.")
    metadata = s.last(home)
    if metadata != completed_record(op) and not (
        op["phase"] != "complete" and metadata == op["previous"]
    ):
        verify_restored_state(ws, op, metadata, live)
    if recovery.pending(home):
        journal = s.read_json(s.safe(home, s.PENDING + "/operation.json"))
        if journal.get("backup") != op["backup"] or journal.get("files") != after:
            raise ValueError("A different recovery is pending.")
    # A process may stop after read-tree updates the index but before update-ref.
    index = checkout.head
    if op["phase"] in ("switching", "rolling back") and git(
        ws,
        "diff",
        "--cached",
        "--name-only",
        "--no-ext-diff",
        "--no-textconv",
        checkout.head,
        "--",
    ):
        index = old if checkout.head == new else new
    checkout.check(index)
    return checkout, index, folder, live, metadata


def recover(ws, mode):
    home = ws.home
    op = read(ws)
    if not op:
        print("No update to roll back.")
        return
    verified = verify(ws, op)
    checkout, index, folder, live, metadata = verified
    if mode is None:
        mode = wizard.action(
            "Interrupted update",
            [
                ("rollback", "Restore the source and settings"),
                ("resume", "Finish approved settings"),
            ],
        )
    if mode not in ("rollback", "resume"):
        raise ValueError("An update needs recovery. Use zbs update --rollback.")
    resume = mode == "resume"
    if resume and (
        checkout.head != op["new"]
        or index != checkout.head
        or op["phase"] == "rolling back"
    ):
        raise ValueError("Source transition incomplete. Use zbs update --rollback.")
    target = op["new" if resume else "old"]
    print(f"  {checkout.branch} → {target}")
    print("  Packages, plugins and extensions stay installed.")
    source = s.safe(home, s.PENDING + "/operation.json").parent if resume else folder
    desired = op["after" if resume else "before"]
    s.preview(home, source, live, desired)
    if not wizard.confirm("Apply this recovery plan?", "Recover"):
        return
    if read(ws) != op or verify(ws, op) != verified:
        raise ValueError("Recovery inputs changed. Preview again.")
    if resume:
        if list(Local.load(home).fingerprints) != op["local"]:
            raise ValueError("Personal settings changed. Roll back and preview again.")
        if recovery.pending(home):
            recovery.finish(home, ws.paths + [s.PROFILE], "resume", initial=True)
        complete(home, op)
        return
    if index != target:
        checkout.collisions(index, target)
    publish(home, op, "rolling back")
    # The older checkout must be able to resume an interrupted rollback.
    if metadata not in (op["previous"], completed_record(op)):
        s.atomic_json(s.safe(home, s.LAST), completed_record(op))
    if index != checkout.head:
        if index == target:
            checkout.advance(target)
        else:
            checkout.collisions(index, target)
            git(ws, "read-tree", "-m", "-u", index, target)
            checkout.check()
    elif checkout.head != target:
        checkout.switch(target)
    for name in sorted(live, key=lambda n: n == s.PROFILE):
        if live[name] != desired[name]:
            recovery._write(home, folder, name, live[name], desired[name])
    if s.state(home, desired) != desired:
        raise ValueError("Rollback verification failed.")
    if op["previous"]:
        s.atomic_json(s.safe(home, s.LAST), op["previous"])
    else:
        s.safe(home, s.LAST).unlink(missing_ok=True)
    save_channel(home, op["prior_channel"])
    if recovery.pending(home):
        recovery.clear(s.safe(home, s.PENDING + "/operation.json").parent)
    s.safe(home, UPDATE).unlink()
    print("Rolled back the update. Open a new terminal tab.")
