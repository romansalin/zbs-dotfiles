"""Rank local workflow recommendations and render a private, versioned report."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import time
from itertools import groupby

from . import atuin, terminal
from .components import selected
from .workflow import MIN_COUNT, OPERATIONS, TOOLS, Usage, count_records, top_workflows
from .workspace import Workspace

SCHEMA_VERSION = 1
# Examples are fixed. Never interpolate arguments from the history database.
TOOL_TIPS = {
    "z": (
        "z (zoxide)",
        "Jump to a directory you visited by typing part of its name.",
        "z myproject",
    ),
    "rg": (
        "rg (ripgrep)",
        "Search file contents recursively, respecting Git ignore rules.",
        "rg TODO",
    ),
    "fd": (
        "fd",
        "Find files and directories by name in the current tree.",
        "fd README",
    ),
}
ERRORS = {
    "arguments": "Use zbs insights [--days 1-365] [--compare] [--json].",
    "source": "Cannot locate a trusted zbs checkout. Check --source.",
    "profile": "Cannot read your zbs selection. Check the component profile.",
    "location": "Check the active Atuin profile or set ZBS_ATUIN_DB to an absolute file path.",
    "missing": "No regular Atuin database found. Check the profile or set ZBS_ATUIN_DB.",
    "busy": "The history database is busy or changed during analysis. Try again.",
    "schema": "Unsupported history schema. Check your Atuin version.",
    "access": "Cannot open the Atuin database. Check read access to the database and WAL files.",
    "database": "Cannot read the history database. Check its format and integrity.",
    "cancelled": "Analysis cancelled.",
}
EMPTY = {
    "empty": "No successful commands in this period.",
    "unknown": "No supported command patterns found.",
    "rare": f"No supported pattern reached {MIN_COUNT} uses.",
    "adopted": "You already use the matching shortcuts or tools regularly.",
    "conflict": "Suggested alias names are already in use.",
    "unavailable": "No matching shortcuts or tools are available in this setup.",
    "no_match": "No actionable patterns found.",
}


def days(value: str) -> int:
    if (
        not value.isascii()
        or not value.isdigit()
        or len(value) > 3
        or not 1 <= int(value) <= 365
    ):
        raise argparse.ArgumentTypeError("Choose a number of days from 1 to 365.")
    return int(value)


def error(code: str, as_json: bool, status=1) -> int:
    if as_json:
        print(
            json.dumps(
                {"schema_version": SCHEMA_VERSION, "code": code, "error": ERRORS[code]}
            )
        )
    else:
        print("zbs: " + ERRORS[code], file=sys.stderr)
    return status


def _compose(home):
    # Avoid launching Docker or any plugin just to check an installation.
    cli = shutil.which("docker")
    if not cli:
        return False
    config = os.getenv("DOCKER_CONFIG") or str(home / ".docker")
    directories = [
        os.path.join(config, "cli-plugins"),
        "/usr/local/lib/docker/cli-plugins",
        "/usr/local/libexec/docker/cli-plugins",
        "/usr/lib/docker/cli-plugins",
        "/usr/libexec/docker/cli-plugins",
    ]
    return any(
        shutil.which("docker-compose", path=d) for d in directories if os.path.isabs(d)
    )


def _opportunities(usage: Usage, ws, groups, flags, checked):
    shortcuts, suggestions, tools = [], [], []
    reasons = set()
    git = "git" in groups and shutil.which("git")
    installed = (ws.home / ".config/zsh/git-aliases.zsh").is_file()
    for op in OPERATIONS:
        count = usage.full[op.command]
        if count < MIN_COUNT:
            continue
        used = usage.shortcuts[op.command]
        if used >= count:
            reasons.add("adopted")
            continue
        alias = op.aliases[0]
        status = "unverified"
        if op.suggest:
            if "aliases-off" in flags:
                reasons.add("unavailable")
                continue
            if (checked and "free-" + alias not in flags) or shutil.which(alias):
                reasons.add("conflict")
                continue
            tool = op.command.partition(" ")[0]
            if (checked and tool not in flags) or not (
                shutil.which("uv") if tool == "uv" else _compose(ws.home)
            ):
                reasons.add("unavailable")
                continue
            if checked:
                status = "new"
        else:
            if op.command.startswith("git ") and (
                not git or (not checked and not installed)
            ):
                reasons.add("unavailable")
                continue
            if checked:
                available = next((a for a in op.aliases if a in flags), None)
                if not available:
                    reasons.add("unavailable")
                    continue
                alias = available
                status = "verified"
        forms = [s for s in op.forms if usage.forms[s]]
        saved = sum((len(s) - len(alias)) * usage.forms[s] for s in forms)
        row = {
            "command": forms[0] if len(forms) == 1 else op.command,
            "mixed_forms": len(forms) > 1,
            "alias": alias,
            "argument": op.argument,
            "count": count,
            "shortcut_uses": used,
            "status": status,
            "characters_saved": saved if status != "unverified" else 0,
        }
        (suggestions if op.suggest else shortcuts).append(row)
    for name, (tool, binary) in TOOLS.items():
        count = usage.steps[name]
        if count < MIN_COUNT:
            continue
        used = usage.steps[tool] + (usage.steps["zi"] if tool == "z" else 0)
        if used >= count:
            reasons.add("adopted")
        elif tool not in flags or not shutil.which(binary):
            reasons.add("unavailable")
        else:
            tools.append(
                {"command": name, "count": count, "tool": tool, "tool_uses": used}
            )
    for rows in (shortcuts, suggestions):
        rows.sort(key=lambda r: (-r["characters_saved"], -r["count"], r["alias"]))
    tools.sort(key=lambda r: -r["count"])
    return shortcuts, suggestions, tools, reasons


def _empty_reason(usage, reasons):
    if not usage.commands:
        return "empty"
    if not usage.recognized:
        return "unknown"
    if not reasons and max(usage.shortcuts.values(), default=0) >= MIN_COUNT:
        return "adopted"
    if reasons == {"adopted"}:
        return "adopted"
    if reasons == {"conflict"}:
        return "conflict"
    if reasons:
        return "unavailable"
    if max(usage.full.values() or usage.steps.values()) < MIN_COUNT:
        return "rare"
    return "no_match"


def _adoption(usage, previous, flags, groups):
    rows = []
    for op in OPERATIONS:
        aliases = [name for name in op.aliases if name in flags]
        if (
            op.suggest
            or not aliases
            or (op.command.startswith("git ") and "git" not in groups)
        ):
            continue
        used = usage.shortcuts[op.command]
        total = used + usage.full[op.command]
        past = previous.shortcuts[op.command]
        prior = past + previous.full[op.command]
        if max(total, prior) < MIN_COUNT:
            continue
        rows.append(
            dict(
                command=op.command,
                aliases=aliases,
                uses=used,
                total=total,
                previous_uses=past,
                previous_total=prior,
                rare=total >= MIN_COUNT and used * 5 < total,
                estimated_characters_saved=sum(
                    usage.aliases[name]
                    * max(0, len(min((op.command, *op.variants), key=len)) - len(name))
                    for name in aliases
                ),
            )
        )
    return sorted(rows, key=lambda r: (not r["rare"], -r["total"], r["command"]))


def analyze(ws: Workspace, period: int, compare=False) -> dict:
    groups = selected(ws)
    shell = os.getenv("ZBS_INSIGHTS_SHELL", "").split()
    checked = shell[:1] == ["v3"]
    flags = set(shell[1:]) if checked else set()
    path = atuin.database(ws.home)
    now = time.time_ns()

    def aggregate(rows):
        if not compare:
            return count_records(rows, flags), Usage()
        # One SQLite snapshot, two disjoint windows with independent session state.
        cutoff = now - period * atuin.DAY
        windows = {
            current: count_records(part, flags)
            for current, part in groupby(rows, lambda row: row[0] >= cutoff)
        }
        return windows.get(True, Usage()), windows.get(False, Usage())

    (usage, previous), filtering = atuin.read(
        path, period * (2 if compare else 1), now, aggregate
    )
    shortcuts, suggestions, tools, reasons = _opportunities(
        usage, ws, groups, flags, checked
    )
    workflows, details = top_workflows(usage)
    report = {
        "schema_version": SCHEMA_VERSION,
        "days": period,
        "commands": usage.commands,
        "recognized": usage.recognized,
        "minimum_count": MIN_COUNT,
        "author_filter": filtering,
        "shortcuts": shortcuts,
        "suggested_aliases": suggestions,
        "workflows": workflows,
        "workflow_details": details,
        "tools": tools,
        "shell_checked": checked,
        "potential_characters_saved": sum(r["characters_saved"] for r in shortcuts[:3]),
        "empty_reason": None
        if shortcuts or suggestions or workflows or tools
        else _empty_reason(usage, reasons),
    }

    if compare:
        report["comparison"] = {
            "previous_commands": previous.commands,
            "previous_recognized": previous.recognized,
            "adoption": _adoption(usage, previous, flags, groups),
        }
    return report


def show(data: dict) -> None:
    terminal.title("Workflow insights")
    period = "Last 24 hours" if data["days"] == 1 else f"Last {data['days']} days"
    print(
        f"  {period} · {data['commands']:,} successful · {data['recognized']:,} recognized"
    )
    if data["author_filter"] != "kind_and_name":
        print("  Limited author information. Agent commands may be included.")
    if data["empty_reason"]:
        print("\n  " + EMPTY[data["empty_reason"]])
    if not data["shell_checked"]:
        print("  Shell checks unavailable. Open a new Zsh tab and run zbs insights.")
    verified = [r for r in data["shortcuts"] if r["status"] == "verified"][:3]
    if verified:
        terminal.section("Verified shortcuts")
        for index, row in enumerate(verified, 1):
            arg = " " + row["argument"] if row["argument"] else ""
            target = terminal.paint(row["alias"] + arg, "green")
            label = row["command"] + arg
            forms = " across variants" if row["mixed_forms"] else ""
            print(f"    {index}  {label} → {target}")
            print(
                f"       {row['count']:,}×{forms} · Shortcut {row['shortcut_uses']:,}×"
                f" · Up to {row['characters_saved']:,} characters"
            )
        print("  Keep any trailing arguments. Estimates assume manual typing.")
    elif data["shell_checked"] and not data["empty_reason"]:
        print("  No verified shortcut recommendations for this period.")
    ideas = [r for r in data["suggested_aliases"] if r["status"] == "new"]
    if ideas:
        terminal.section("New alias ideas")
        for row in ideas:
            print(f"    {row['command']} → {row['alias']}   {row['count']:,}×")
            print(
                f"       Up to {row['characters_saved']:,} characters if you add this alias."
            )
    if data["workflows"]:
        terminal.section("Repeated workflows")
        checks = {
            "pytest",
            "uv run pytest",
            "npm test",
            "cargo test",
            "go test ./...",
            "npm run build",
        }
        suggested = False
        for row, info in zip(data["workflows"][:3], data["workflow_details"]):
            print(f"    {' → '.join(row['steps'])}   {row['count']:,}×")
            days = info["active_days"]
            timing = "estimated" if info["estimated_gap"] else "median"
            print(
                f"       {days} active day{'s' if days != 1 else ''} · {timing} gap {info['median_gap_seconds']}s · final step {info['confidence']:.0%} of the time"
            )
            if (
                not suggested
                and days >= 3
                and info["confidence"] >= 0.6
                and info["lift"] > 1
                and set(row["steps"]) <= checks
            ):
                suggested = True
                print(
                    "       Consider grouping these checks in a project task that stops on failure."
                )
    if "comparison" in data:
        comparison = data["comparison"]
        terminal.section("Previous period → current period")
        print(
            f"    Successful commands   {comparison['previous_commands']:,} → {data['commands']:,}"
        )
        for row in comparison["adoption"]:
            label = "/".join(row["aliases"])
            rare = " · rarely used" if row["rare"] else ""
            past = (
                f"{row['previous_uses']}/{row['previous_total']}"
                if row["previous_total"]
                else "—"
            )
            current = f"{row['uses']}/{row['total']}" if row["total"] else "—"
            print(f"    {label}   {past} → {current}{rare}")
        if comparison["adoption"]:
            saved = sum(
                row["estimated_characters_saved"] for row in comparison["adoption"]
            )
            print(
                f"  Shortcut uses / matches · about {saved:,} characters saved vs full commands this period."
            )
    if data["tools"]:
        terminal.section("Tools worth exploring")
        for row in data["tools"]:
            name, benefit, example = TOOL_TIPS[row["tool"]]
            print(
                f"    {row['command']} → {terminal.paint(name, 'green')}   {row['count']:,}×"
            )
            print(f"      {benefit}")
            print(f"      Example  {terminal.paint(example, 'teal')}")
    print()


def run(ws: Workspace, period: int, as_json: bool, compare=False) -> int:
    try:
        data = analyze(ws, period, compare)
    except atuin.ProfileError:
        return error("location", as_json)
    except atuin.SchemaError:
        return error("schema", as_json)
    except atuin.HistoryChanged:
        return error("busy", as_json)
    except FileNotFoundError:
        return error("missing", as_json)
    except sqlite3.Error as exc:
        reason = str(exc).lower()
        if "locked" in reason or "busy" in reason:
            return error("busy", as_json)
        return error(
            "access" if "open" in reason or "readonly" in reason else "database",
            as_json,
        )
    except ValueError:
        return error("profile", as_json)
    except OSError:
        return error("access", as_json)
    if as_json:
        print(json.dumps(data))
    else:
        show(data)
    return 0
