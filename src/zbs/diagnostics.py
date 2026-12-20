"""Optional local diagnostics. Run no installers or editor sessions."""

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .components import packages
from .stacks import Tools
from .toolchains import COMMANDS, mason_tools
from .workspace import git_environment, restricted_host


def probe(*args, cwd=None, timeout=15):
    result = subprocess.run(
        args,
        cwd=cwd,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
        stdin=subprocess.DEVNULL,
        env=git_environment(
            HOMEBREW_NO_AUTO_UPDATE="1",
            HOMEBREW_NO_ANALYTICS="1",
            RUSTUP_AUTO_INSTALL="0",
            GIT_OPTIONAL_LOCKS="0",
        ),
    )
    if result.returncode:
        if args[0] == "git":
            raise ValueError("Git check failed. Review your Git configuration.")
        reason = result.stdout.strip() or result.stderr.strip()
        raise ValueError(
            reason.splitlines()[0][:180] if reason else f"Exit {result.returncode}"
        )
    return result.stdout.strip()


def homebrew(ws, groups):
    # Generate only validated declarations. Never evaluate a user's Brewfile.
    skip = set(Tools(ws.home).exclusions(groups))
    # The local path checks cover DevOps. Do not resolve taps or clients here.
    if "devops" in groups:
        skip.update(COMMANDS["devops"])
    lines = [
        line
        for _, _, app, line in packages(ws, groups, skip=skip)
        if not app or not (ws.home / "Applications" / Path(app).name).is_dir()
    ]
    with tempfile.TemporaryDirectory(prefix="zbs-brew-check-") as tmp:
        path = Path(tmp) / "Brewfile"
        path.write_text("\n".join(lines) + "\n")
        probe(
            "brew",
            "bundle",
            "check",
            "--no-upgrade",
            "--verbose",
            f"--file={path}",
            cwd=tmp,
            timeout=90,
        )
    return f"{len(lines)} selected dependencies satisfied."


def fonts(ws):
    with tempfile.TemporaryDirectory(prefix="zbs-fonts-") as tmp:
        result = probe(
            "swift",
            "-module-cache-path",
            tmp,
            ws.root / "scripts/check_fonts.swift",
            timeout=90,
        )
    if not result:
        raise ValueError("CoreText returned no result.")
    return result


def plugins(ws, data):
    lock = json.loads((ws.root / "dot_config/nvim/lazy-lock.json").read_text())
    return verify_plugins(lock, data)


def verify_plugins(lock, data):
    if not isinstance(lock, dict) or "lazy.nvim" not in lock:
        raise ValueError("Invalid Neovim lock file.")
    missing, changed = [], []
    for name, spec in lock.items():
        if (
            not isinstance(spec, dict)
            or not re.fullmatch(r"[\w-][\w.-]*", name)
            or not re.fullmatch("[0-9a-f]{40}", str(spec.get("commit", "")))
        ):
            raise ValueError("Invalid Neovim lock entry.")
        repo = data / "lazy" / name
        if repo.is_symlink() or not (repo / ".git").is_dir():
            missing.append(name)
        elif (
            probe("git", "--no-replace-objects", "-C", repo, "rev-parse", "HEAD")
            != spec["commit"]
        ):
            changed.append(name)
    issues = []
    if missing:
        issues.append("Missing checkout: " + ", ".join(missing))
    if changed:
        issues.append("Different commit: " + ", ".join(changed))
    if issues:
        raise ValueError(". ".join(issues))
    return f"{len(lock)} commits match lazy-lock.json."


def mason(data, name):
    with tempfile.TemporaryDirectory(prefix="zbs-mason-") as tmp:
        version = probe(data / "mason/bin" / name, "--version", cwd=tmp)
    if not re.search(r"\d+\.\d+", version):
        raise ValueError("No version returned.")
    return version.splitlines()[0]


def rust():
    rustup = shutil.which("rustup")
    if rustup is None:
        raise ValueError("Missing rustup.")
    active = probe("rustup", "show", "active-toolchain")
    if not active:
        raise ValueError("No active toolchain.")
    root = Path(probe("rustup", "which", "rustc")).parent.parent.resolve()
    if Path(probe("rustc", "--print", "sysroot")).resolve() != root:
        raise ValueError("rustc on PATH uses a different sysroot from rustup.")
    for tool in ("cargo", "rustc"):
        expected = Path(probe("rustup", "which", tool))
        resolved = shutil.which(tool)
        if not resolved or not expected.is_file():
            raise ValueError(f"Missing {tool}.")
        if probe(resolved, "--version", "--verbose") != probe(
            expected, "--version", "--verbose"
        ):
            raise ValueError(f"{resolved} differs from the active rustup toolchain.")
        # Homebrew uses shell wrappers. Standalone rustup uses proxies.
        if not (Path(resolved).samefile(expected) or Path(resolved).samefile(rustup)):
            proxy = Path(probe("brew", "--prefix", "rustup")) / "bin" / tool
            if not proxy.is_file() or not Path(resolved).samefile(proxy):
                raise ValueError(f"Check PATH. {resolved} precedes the rustup proxy.")
    return active


def compose():
    for command in (("docker", "compose"), ("docker-compose",)):
        try:
            if probe(*command, "version", "--short", timeout=5):
                return f"{' '.join(command)} is available."
        except (OSError, subprocess.SubprocessError, ValueError):
            continue
    raise ValueError("Check Docker Compose. Run brew info docker-compose.")


def docker_engine():
    # Resolve the active context locally. Never probe a remote daemon.
    try:
        endpoint = probe(
            "docker",
            "context",
            "inspect",
            "--format",
            "{{.Endpoints.docker.Host}}",
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        raise ValueError("Cannot inspect the active Docker context.") from None
    if not endpoint.startswith("unix:///"):
        return None
    try:
        version = probe(
            "docker",
            "--host",
            endpoint,
            "version",
            "--format",
            "{{.Server.Version}}",
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        version = ""
    if not version:
        raise ValueError(
            "Local Docker engine unavailable. Check your runtime and context."
        )
    return "Local Docker engine responded."


def checks(ws, groups):
    data = Path(os.getenv("XDG_DATA_HOME", ws.home / ".local/share")) / "nvim"
    tests = [("Homebrew", homebrew, ws, groups), ("CoreText", fonts, ws)]
    if "nvim" in groups:
        tests.append(("Neovim", plugins, ws, data))
        tests.extend((tool, mason, data, tool) for tool in mason_tools(ws, groups))
    if "rust" in groups:
        tests.append(("Rust", rust))
    if "containers" in groups:
        tests.extend([("Compose", compose), ("Docker engine", docker_engine)])
    for label, fn, *args in tests:
        if fn is fonts and restricted_host():
            yield (
                label,
                "INCOMPLETE",
                "Run in a regular macOS terminal to verify system fonts.",
            )
            continue
        try:
            result = fn(*args)
        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
            subprocess.SubprocessError,
        ) as exc:
            yield label, "REVIEW", str(exc)
        else:
            if result is None:
                yield label, "INCOMPLETE", "Only local Docker sockets are checked."
            else:
                yield label, "PASS", result
