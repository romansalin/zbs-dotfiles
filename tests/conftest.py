"""Local Git and chezmoi sources. All installation programs are stand-ins."""

import json
import os
import shutil
import subprocess

import pytest

from zbs.workspace import Workspace


@pytest.fixture
def mac_env(tmp_path):
    tmp = tmp_path.resolve()
    home = tmp / "home"
    tools = tmp / "bin"
    env = {"LANG": "en_US.UTF-8", "TMPDIR": str(tmp)}
    env.update(
        HOME=str(home),
        PATH=f"{tools}:{os.environ['PATH']}",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="Local test",
        GIT_COMMITTER_NAME="Local test",
        GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_EMAIL="test@example.invalid",
    )
    return env


@pytest.fixture
def mac(tmp_path, mac_env):
    tmp = tmp_path.resolve()
    home = tmp / "home"
    upstream = tmp / "upstream"
    repo = home / ".local/share/chezmoi"
    tools = tmp / "bin"
    for d in (home, upstream, tools):
        d.mkdir()
    # Copy only the source and scripts. Never clone remotes or use personal Git settings.
    for entry in Workspace.locate().root.iterdir():
        if entry.name.startswith("dot_") or entry.name in {
            "private_Library",
            ".chezmoiignore",
            ".gitignore",
            "scripts",
            "src",
            "install.sh",
            "dot_zprofile",
            "dot_zshrc",
        }:
            if entry.is_dir():
                shutil.copytree(
                    entry,
                    upstream / entry.name,
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
            else:
                shutil.copy2(entry, upstream / entry.name)

    def cmd(*args, cwd=repo, answer="", success=True):
        result = subprocess.run(
            args,
            input=answer,
            env=mac_env,
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        assert (result.returncode == 0) == success, (args, result.stdout)
        return result.stdout.strip()

    plugin = tmp / "plugin"
    cmd("git", "init", "-q", plugin, cwd=home)
    cmd("git", "commit", "--allow-empty", "-qm", "pinned", cwd=plugin)
    pin = cmd("git", "rev-parse", "HEAD", cwd=plugin)
    lock = upstream / "dot_config/nvim/lazy-lock.json"
    init = lock.with_name("init.lua")
    original = json.loads(lock.read_text())["lazy.nvim"]["commit"]
    init.write_text(init.read_text().replace(original, pin))
    lock.write_text(json.dumps({"lazy.nvim": {"commit": pin}}))

    for tool in ["brew", "rustup", "nvim", "code", "tldr"]:
        binary = tools / tool
        binary.write_text("""#!/bin/sh
set -eu
echo "${0##*/} $*" >> "$HOME/tools.log"
case "${0##*/}:$1" in
  brew:--prefix) echo "$HOME/fakebrew" ;;
  brew:bundle) cat "${4#--file=}" > "$HOME/bundle" ;;
  nvim:*) mkdir -p "$HOME/.local/share/nvim/mason/bin"
    plugin="$HOME/.local/share/nvim/lazy/lazy.nvim"
    if [ "$2" = "+Lazy! restore" ] && [ ! -d "$plugin" ]; then
      mkdir -p "$(dirname "$plugin")"
      cp -R "$HOME/../plugin" "$plugin"
    fi
    if [ "$2" = "-u" ]; then
      for name in ${7#* }; do
        ln -sf /usr/bin/true "$HOME/.local/share/nvim/mason/bin/$name"
      done
    fi ;;
esac
""")
        binary.chmod(0o755)
    cmd("git", "init", "-q", "-b", "main", cwd=upstream)
    cmd("git", "add", ".", cwd=upstream)
    cmd("git", "commit", "-qm", "first", cwd=upstream)
    cmd("git", "clone", "-q", str(upstream), str(repo), cwd=home)
    (home / ".zshrc").write_text("# initial\n")
    (home / ".gitconfig").write_text("[user]\n name = Local test\n")
    vs = home / "Library/Application Support/Code/User/settings.json"
    vs.parent.mkdir(parents=True)
    vs.write_text("{}")
    return cmd, home, repo, upstream
