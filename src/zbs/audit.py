"""Collect independent audit results. Never include raw scanner output in JSON."""

import json
import os
import re
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import terminal
from .components import selected
from .workspace import Workspace, git_environment, restricted_host

LEAK_EXIT = 42
OFFLINE_GIT = {
    "GIT_NO_LAZY_FETCH": "1",
    "GIT_ALLOW_PROTOCOL": "",
    "GIT_NO_REPLACE_OBJECTS": "1",
}
COLORS = {
    "PASS": "green",
    "FINDINGS": "red",
    "INCOMPLETE": "peach",
    "ERROR": "red",
    "SKIPPED": "mauve",
    "INFO": "teal",
}
NOTICE = (
    "Online checks cover all installed Homebrew formulae, cask updates and "
    "Neovim checkouts if selected. Services can receive package metadata and commit IDs."
)
CONTROLS = (
    (
        "FileVault",
        ("/usr/bin/fdesetup", "status"),
        r"^FileVault is On\.",
        r"^FileVault is Off\.",
    ),
    (
        "Firewall",
        ("/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate"),
        r"State = [12]\)",
        r"State = 0\)",
    ),
    (
        "Gatekeeper",
        ("/usr/sbin/spctl", "--status"),
        "^assessments enabled$",
        "^assessments disabled$",
    ),
    (
        "SIP",
        ("/usr/bin/csrutil", "status"),
        r"^System Integrity Protection status: enabled\.",
        r"^System Integrity Protection status: disabled\.",
    ),
)


@dataclass(frozen=True)
class Result:
    name: str
    status: str
    summary: str
    details: tuple[str, ...] = ()


def report(results, offline, as_json):
    counts = {k: sum(r.status == k for r in results) for k in COLORS}
    ok = not any(counts[k] for k in ("FINDINGS", "INCOMPLETE", "ERROR"))
    if as_json:
        print(
            json.dumps(
                {
                    "version": 1,
                    "scope": "secrets" if offline else "full",
                    "ok": ok,
                    "counts": counts,
                    "checks": [asdict(r) for r in results],
                }
            )
        )
    else:
        terminal.section("Results")
        for item in results:
            status = terminal.paint(f"{item.status:<10}", COLORS[item.status])
            print(f"  {status}  {item.name:<19}  {item.summary}")
            for line in item.details:
                print("      " + terminal.printable(line))
        print(
            "\n  "
            + " · ".join(f"{count} {k.lower()}" for k, count in counts.items() if count)
        )
    return int(not ok)


def execute(*args, timeout=120, offline=False):
    return subprocess.run(
        args,
        text=True,
        capture_output=True,
        check=False,
        timeout=timeout,
        env=git_environment(
            LC_ALL="C",
            HOMEBREW_NO_AUTO_UPDATE="1",
            HOMEBREW_NO_ANALYTICS="1",
            **(OFFLINE_GIT if offline else {}),
        ),
    )


def attempt(name, fn, *args):
    try:
        return fn(name, *args)
    except subprocess.TimeoutExpired as exc:
        message = f"Timed out after {exc.timeout} seconds."
    except subprocess.CalledProcessError as exc:
        message = f"Command failed (exit {exc.returncode})."
    except OSError as exc:
        message = f"{exc.filename or name}: {exc.strerror}"
    except (ValueError, KeyError, TypeError, AttributeError):
        message = "Invalid configuration or scanner report."
    return Result(name, "ERROR", message)


def publication_paths(name):
    """Check the index and reachable history even for files added with git add -f."""

    def git(*args):
        return subprocess.check_output(
            ["git", *args],
            env=git_environment(**OFFLINE_GIT),
            stderr=subprocess.PIPE,
            timeout=60,
        )

    paths = git("ls-files", "--cached", "-z")
    paths += git(
        "log",
        "--all",
        "--full-history",
        "-m",
        "--format=",
        "--name-only",
        "--no-renames",
        "-z",
    )
    result = subprocess.run(
        [
            "git",
            "-c",
            "core.excludesfile=/dev/null",
            "check-ignore",
            "--no-index",
            "-z",
            "--stdin",
        ],
        env=git_environment(**OFFLINE_GIT),
        input=paths,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if result.returncode == 1:
        return Result(name, "PASS", "No excluded paths in the index or history.")
    result.check_returncode()
    files = sorted(set(result.stdout.split(b"\0")) - {b""})
    return Result(
        name,
        "FINDINGS",
        "Review excluded paths in Git.",
        tuple(map(os.fsdecode, files)),
    )


def secrets(name, source):
    flags = [
        "--redact",
        "--no-banner",
        "--exit-code",
        str(LEAK_EXIT),
        "--report-format",
        "json",
        "--report-path",
        "-",
        "--log-level",
        "error",
    ]
    if source == "git":
        objects = execute(
            "git",
            "rev-list",
            "--all",
            "--objects",
            "--no-object-names",
            "--missing=print",
            offline=True,
        )
        objects.check_returncode()
        if any(line.startswith("?") for line in objects.stdout.splitlines()):
            return [
                Result(
                    name,
                    "INCOMPLETE",
                    "Missing Git objects. Use a complete clone for the offline scan.",
                )
            ]
        flags.append("--log-opts=--all --full-history -m")
    scan = execute("gitleaks", source, *flags, ".", offline=True)
    if scan.returncode not in (0, LEAK_EXIT):
        scan.check_returncode()
    leaks = json.loads(scan.stdout)
    if not isinstance(leaks, list) or bool(leaks) != (scan.returncode == LEAK_EXIT):
        raise ValueError("Inconsistent Gitleaks report.")
    results = []
    if leaks:
        details = []
        for leak in leaks:
            location = f"{leak['File']}:{leak['StartLine']} ({leak['RuleID']})"
            if leak.get("Commit"):
                location += " " + leak["Commit"][:12]
            details.append(location)
        results.append(
            Result(
                name,
                "FINDINGS",
                "Possible secrets. Review these locations.",
                tuple(details),
            )
        )
    if scan.stderr.strip():
        results.append(Result(name, "ERROR", "Gitleaks reported a scan error."))
    if source == "git":
        shallow = execute(
            "git", "rev-parse", "--is-shallow-repository", timeout=15, offline=True
        )
        shallow.check_returncode()
        if shallow.stdout.strip() != "false":
            results.append(Result(name, "INCOMPLETE", "Full Git history unavailable."))
    return results or [Result(name, "PASS", "No secrets reported.")]


def control(name, command, enabled, disabled):
    if restricted_host():
        return Result(
            name,
            "INCOMPLETE",
            "Sandbox detected. Check this setting in a regular macOS terminal.",
        )
    result = execute(*command, timeout=15)
    result.check_returncode()
    message = result.stdout.strip()
    if re.search(enabled, message):
        return Result(name, "PASS", "Enabled.")
    if re.search(disabled, message):
        return Result(name, "FINDINGS", "Disabled.")
    return Result(name, "INCOMPLETE", "Could not determine the current setting.")


def findings(name, checked, issues, gaps, code, *, coverage=None):
    if code not in (0, 1) or (code and not issues and not gaps):
        return Result(
            name, "ERROR", f"Scanner failed (exit {code}).", tuple(issues + gaps)
        )
    status = "FINDINGS" if issues else "INCOMPLETE" if gaps else "PASS"
    summary = f"{checked} checked · {len(issues)} open advisories"
    if issues and gaps:
        return [
            Result(name, status, summary, tuple(issues)),
            Result(
                name + " coverage",
                "INCOMPLETE",
                coverage or "Review gaps.",
                tuple(gaps),
            ),
        ]
    if gaps and coverage:
        summary += " · " + coverage
    return Result(name, status, summary, tuple(issues + gaps))


def osv_transfer_error(scan):
    # Exit 1 with a report can mean real findings. Never discard that report.
    if scan.stdout.strip():
        return None
    match = re.search(
        r"OSV API request to \S+ failed \(curl exit ([0-9]{1,3})\)", scan.stderr
    )
    return int(match[1]) if match else None


def formulae(name, *packages):
    command = ("brew", "vulns", "--json", *packages)
    deadline = time.monotonic() + 180
    try:
        scan = execute(*command, timeout=180)
        transfer = osv_transfer_error(scan)
        remaining = int(deadline - time.monotonic())
        if (
            scan.returncode == 1
            and transfer in {6, 7, 16, 18, 28, 52, 55, 56, 92}
            and remaining > 0
        ):
            scan = execute(*command, timeout=remaining)
            transfer = osv_transfer_error(scan)
    except UnicodeDecodeError:
        return Result(
            name, "ERROR", "Could not decode the output of brew vulns --json."
        )

    def error(reason):
        return Result(
            name,
            "ERROR",
            f"brew vulns (exit {scan.returncode}) returned {reason}.",
            ("Run brew vulns --json in a private terminal to inspect the details.",),
        )

    if not scan.stdout.strip():
        if transfer:
            return error(
                f"no report after an OSV request failed (curl exit {transfer})"
            )
        if "OSV API" in scan.stderr:
            return error("no report after an OSV API error")
        if "Unknown command: brew vulns" in scan.stderr:
            return error("no report because the command is unavailable")
        return error("no report")
    try:
        data = json.loads(scan.stdout)
    except (ValueError, RecursionError):
        return error("invalid JSON")
    if not isinstance(data, dict):
        return error("an unexpected report (expected a JSON object)")
    for key, kind in (
        ("checked", int),
        ("complete", bool),
        ("skipped_formulae", list),
        ("outdated_without_sbom", list),
        ("unscanned_formulae", dict),
        ("findings", list),
    ):
        if type(data.get(key)) is not kind or (key == "checked" and data[key] < 0):
            return error(f"a missing or invalid '{key}' field")
    try:
        return formula_results(name, data, scan.returncode)
    except (KeyError, ValueError, TypeError, AttributeError):
        return error("invalid package or advisory data")


def formula_results(name, data, code):
    def field(value):
        if not isinstance(value, str) or not value.strip() or not value.isprintable():
            raise ValueError
        return value

    checked = data["checked"]
    gaps = ["Skipped: " + field(pkg) for pkg in data["skipped_formulae"]]
    gaps += ["Outdated SBOM: " + field(pkg) for pkg in data["outdated_without_sbom"]]
    gaps += [
        f"Unscanned: {field(pkg)} ({field(why)})"
        for pkg, why in data["unscanned_formulae"].items()
    ]
    if not checked or (not data["complete"] and not gaps):
        gaps.append("Homebrew could not verify full coverage.")
    issues = []
    for item in data["findings"]:
        if not isinstance(item["vulnerabilities"], list):
            raise ValueError
        for vuln in item["vulnerabilities"]:
            package = f"{field(item['formula'])} {field(item['version'])}"
            advisory = f"{package} · {field(vuln['id'])}"
            fixed = vuln.get("fixed_versions", [])
            if not isinstance(fixed, list):
                raise ValueError
            if fixed:
                advisory += " · fixed in " + ", ".join(map(field, fixed))
            issues.append(advisory)
    skipped = len(data["skipped_formulae"])
    coverage = (
        f"{skipped} skipped · Homebrew could not match package sources to OSV."
        if skipped
        else "Homebrew could not verify all installed versions."
    )
    return findings(name, checked, issues, gaps, code, coverage=coverage)


def casks(name):
    result = execute("brew", "outdated", "--cask", "--greedy", timeout=180)
    result.check_returncode()
    updates = tuple(result.stdout.splitlines())
    label = "update" if len(updates) == 1 else "updates"
    return Result(name, "INFO", f"{len(updates)} available {label}.", updates)


def plugins(name, ws):
    if "nvim" not in selected(ws):
        return Result(name, "SKIPPED", "Neovim is not selected.")
    base = Path(os.getenv("XDG_DATA_HOME", ws.home / ".local/share")) / "nvim/lazy"
    repos = sorted(
        p.resolve()
        for p in base.glob("*")
        if not p.is_symlink()
        and not (p / ".git").is_symlink()
        and (p / ".git").is_dir()
    )
    if not repos:
        return Result(name, "INCOMPLETE", "No plugin checkouts found.")
    scan = execute(
        "osv-scanner",
        "scan",
        "source",
        "--include-git-root",
        "--x-no-default-plugins",
        "--x-plugins=directory",
        "--no-resolve",
        "--verbosity",
        "error",
        "--format=json",
        "--all-packages",
        *repos,
        timeout=180,
    )
    if scan.returncode not in (0, 1):
        scan.check_returncode()
    checked, issues = set(), []
    for group in json.loads(scan.stdout)["results"]:
        path = Path(group["source"]["path"])
        repo = path.parent if path.name == ".git" else path
        if repo not in repos:
            continue
        for entry in group["packages"]:
            commit = entry["package"].get("commit", "")
            if re.fullmatch("[0-9a-f]{40}", commit):
                checked.add(repo)
                for vuln in entry.get("vulnerabilities", []):
                    issues.append(f"{repo.name} {commit[:12]} · {vuln['id']}")
    gaps = ["Unscanned: " + p.name for p in repos if p not in checked]
    if scan.stderr.strip():
        gaps.append("OSV-Scanner reported errors. Check the advisory service.")
    return findings(name, len(checked), issues, gaps, scan.returncode)


def audit(ws: Workspace, secrets_only: bool, as_json=False) -> int:
    ws.require_repository()
    checks = [
        ("Publication paths", publication_paths),
        ("zbs files", secrets, "dir"),
        ("zbs Git history", secrets, "git"),
    ]
    if not as_json:
        terminal.title("Offline secrets scan" if secrets_only else "Security audit")
        if not secrets_only:
            print("\n  " + NOTICE, flush=True)
    if not secrets_only:
        checks.extend((name, control, *args) for name, *args in CONTROLS)
        checks.extend(
            [("Homebrew", formulae), ("Casks", casks), ("Neovim", plugins, ws)]
        )
    results = []
    for check in checks:
        if not as_json and not secrets_only:
            print(f"  Checking {check[0]}…", flush=True)
        outcome = attempt(*check)
        results.extend(outcome if isinstance(outcome, list) else [outcome])
    return report(results, secrets_only, as_json)
