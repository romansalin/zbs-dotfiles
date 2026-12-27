"""Exercise the checkout in a disposable home and Git repository."""

import difflib
import json
import os
import re
import subprocess
import tempfile
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import unquote

from .components import GIT_IGNORE, check_exports
from .snapshots import safe
from .workspace import Workspace, output, run


def check_environment(home: Path) -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(
            ("GIT_", "XDG_", "CHEZMOI_", "ATUIN_", "STARSHIP_", "FZF_")
        )
        and key
        not in {
            "ZDOTDIR",
            "LC_TERMINAL",
            "EDITOR",
            "VISUAL",
            "HISTFILE",
            "ZBS_ATUIN_DB",
        }
    }
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1")
    return env


def check_render(ws: Workspace, env: dict[str, str]) -> None:
    home = ws.home
    cm = (
        "chezmoi",
        "--source",
        ws.root,
        "--destination",
        home,
        "--persistent-state",
        home.parent / "state.boltdb",
    )
    managed = output(*cm, "managed", "-i", "files,symlinks", env=env).splitlines()
    if managed != ws.paths:
        diff = difflib.unified_diff(
            ws.paths, managed, "scripts/managed.txt", "chezmoi managed", lineterm=""
        )
        raise ValueError("Unexpected managed paths:\n" + "\n".join(diff))
    run(*cm, "apply", "--include=files,dirs,symlinks", env=env)
    run(*cm, "verify", env=env)

    skill = home / ".agents/skills/zbs-dotfiles"
    link = home / ".claude/skills/zbs-dotfiles"
    if (
        not skill.is_dir()
        or skill.is_symlink()
        or not link.is_symlink()
        or not link.samefile(skill)
        or not (link / "SKILL.md").is_file()
        or not (skill / "agents/openai.yaml").is_file()
    ):
        raise ValueError("Invalid shared assistant skill or Claude Code link.")
    exclusions = ws.root / "dot_config/git/ignore"
    if (home / GIT_IGNORE).read_bytes() != exclusions.read_bytes():
        raise ValueError("The initial Git exclusions differ from the source.")
    for name in ws.paths:
        path = safe(home, name)
        if path == link:
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular file: {name}")
        if re.search(r"/Users/[\w.-]+/", path.read_text()):
            raise ValueError(f"Personal path in {name}")
        if name.endswith((".zsh", ".zshrc", ".zprofile")):
            run("zsh", "-n", path, env=env)

    identity = subprocess.run(
        [
            "git",
            "config",
            "--file",
            home / ".config/git/config",
            "--includes",
            "--name-only",
            "--get-regexp",
            r"^user\.(name|email)$",
        ],
        env=env,
        stdout=subprocess.DEVNULL,
    )
    if identity.returncode == 0:
        raise ValueError("Personal identity leaked into render.")
    if identity.returncode != 1:
        identity.check_returncode()
    print("OK · clean home, managed paths, Zsh syntax, Git includes", flush=True)


def check_settings(home: Path) -> None:
    ids = (home / ".config/zbs/extensions.txt").read_text().splitlines()
    if not ids or ids != sorted(set(ids)):
        raise ValueError("Expected a sorted, unique VS Code extension list.")
    for ext in ids:
        if not re.fullmatch(r"[a-z0-9_-]+\.[a-z0-9_-]+", ext):
            raise ValueError(f"Invalid VS Code extension ID: {ext}")
    settings = home / "Library/Application Support/Code/User/settings.json"
    for path in home.rglob("*.json"):
        if path != settings:
            json.loads(path.read_text())
    for key, section in json.loads(settings.read_text()).items():
        if key.startswith("[") and "editor.defaultFormatter" in section:
            if section["editor.defaultFormatter"].lower() not in ids:
                raise ValueError(f"Missing VS Code formatter for {key}")
    print(f"OK · JSON, {len(ids)} VS Code extensions and formatters", flush=True)


def cheatsheet_rows(root: Path) -> list[list[str]]:
    page = (root / "docs/keys.html").read_text()
    entries, end, _ = page.partition("const entries = `")[2].partition("`;")
    if not end:
        raise ValueError("Missing or incomplete cheatsheet data.")
    rows = []
    for line in entries.splitlines():
        if not line or line.startswith("#"):
            continue
        # Keep shell pipelines intact, as in docs/keys.html.
        *keys, label = re.split(r"\|(?! )", line)
        if not keys or not label.strip() or any(not k or k != k.strip() for k in keys):
            raise ValueError(f"Invalid cheatsheet row: {line}")
        rows.append(keys)
    if not rows:
        raise ValueError("Empty cheatsheet.")
    return rows


def check_docs(root: Path, commands: Iterable[str]) -> None:
    for path in [*root.glob("README*.md"), *(root / "docs").rglob("*.md")]:
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text()):
            if link.startswith(("https://", "http://", "#")):
                continue
            if not (path.parent / unquote(link.split("#")[0])).is_file():
                raise ValueError(f"Broken link in {path.name}: {link}")
    examples = {key for row in cheatsheet_rows(root) for key in row}
    documented = {key.split()[1] for key in examples if key.startswith("zbs ")}
    missing = sorted(set(commands) - documented)
    if missing:
        raise ValueError(f"Missing zbs commands in cheatsheet: {', '.join(missing)}")
    for example in ("zbs audit --secrets", "zbs audit --json", "zbs backups --verify"):
        if example not in examples:
            raise ValueError(f"Missing cheatsheet entry: {example}")
    print("OK · Markdown links and cheatsheet", flush=True)


def check_shell(ws: Workspace, env: dict[str, str]) -> None:
    demo = ws.home.parent / "demo"
    demo.mkdir()
    run("git", "init", "-q", cwd=demo, env=env)
    run("git", "config", "user.name", "zbs CI", cwd=demo, env=env)
    run("git", "config", "user.email", "ci@example.invalid", cwd=demo, env=env)
    # Give interactive widgets a terminal without reading the caller's input.
    shell_env = dict(
        env, TERM="xterm-256color", TERM_PROGRAM="zbs-test", GIT_PAGER="cat"
    )
    master, slave = os.openpty()
    try:
        run(
            "zsh",
            "-ic",
            'source "$1"',
            "zbs",
            ws.root / "scripts/test-git.zsh",
            cwd=demo,
            env=shell_env,
            stdin=slave,
        )
    finally:
        os.close(slave)
        os.close(master)
    print("OK · interactive shell, Git aliases, fzf selection and cancellation")


def check(ws: Workspace, commands: Iterable[str], *, render_only: bool = False) -> None:
    check_exports(ws)
    with tempfile.TemporaryDirectory(prefix="zbs.") as tmp:
        home = Path(tmp).resolve() / "home"
        home.mkdir()
        scratch = Workspace(ws.root, home)
        env = check_environment(home)
        check_render(scratch, env)
        if not render_only:
            check_settings(home)
            check_docs(ws.root, commands)
            check_shell(scratch, env)
