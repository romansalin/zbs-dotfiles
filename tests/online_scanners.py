"""Run explicitly on a disposable Mac. The default pytest suite stays offline."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from zbs import audit
from zbs.workspace import Workspace


def test_brew_vulns_json():
    package = "osv-scanner"

    result = audit.formulae("Homebrew", package)

    assert isinstance(result, audit.Result) and result.status in ("PASS", "FINDINGS"), (
        result
    )


@pytest.fixture
def bootstrap(mac_env, monkeypatch):
    home = Path(mac_env["HOME"])
    ws = Workspace(Workspace.locate().root, home)
    config = home / ".config/nvim"
    config.mkdir(parents=True)
    for name in ("init.lua", "lazy-lock.json"):
        shutil.copy2(ws.root / "dot_config/nvim" / name, config)
    monkeypatch.setenv("XDG_DATA_HOME", str(home / ".local/share"))
    if local := os.getenv("ZBS_TEST_LAZY_PATH"):
        mac_env["GIT_ALLOW_PROTOCOL"] = "file"
        subprocess.run(
            [
                "git",
                "config",
                "--global",
                f"url.{Path(local).as_uri()}.insteadOf",
                "https://github.com/folke/lazy.nvim.git",
            ],
            cwd=home,
            env=mac_env,
            check=True,
        )
    # Test the real fetch and verification without starting the plugin manager.
    stub = 'lua package.preload["lazy"]=function() return {setup=function() end} end'

    subprocess.run(
        ["nvim", "--headless", "-i", "NONE", "--cmd", stub, "+qa"],
        cwd=home,
        env=mac_env,
        timeout=120,
        check=True,
    )
    return ws


def test_real_bootstrap_and_git_scan(bootstrap):
    result = audit.plugins("Neovim", bootstrap)

    assert isinstance(result, audit.Result) and result.status == "PASS", result


def test_nested_plugin_uses_original_lock(bootstrap, mac_env):
    """Run the pinned manager with local repositories and a two-pass install."""
    home = bootstrap.home
    config = home / ".config/nvim"
    remotes = home / "remotes"
    mac_env.update(GIT_ALLOW_PROTOCOL="file", ZBS_NVIM_INSTALL="1")

    def git(repo, *args):
        return subprocess.check_output(
            ["git", *args], cwd=repo, env=mac_env, text=True
        ).strip()

    def publish(repo, filename, content):
        path = repo / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        if not (repo / ".git").exists():
            git(repo, "init", "-q", "-b", "main")
        path.write_text(content)
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "fixture")
        return {"branch": "main", "commit": git(repo, "rev-parse", "HEAD")}

    git(
        home,
        "config",
        "--global",
        f"url.{remotes.as_uri()}/.insteadOf",
        "https://github.com/",
    )
    git(
        home,
        "clone",
        "--bare",
        ".local/share/nvim/lazy/lazy.nvim",
        remotes / "folke/lazy.nvim.git",
    )
    (config / "lua/plugins").mkdir(parents=True)
    (config / "lua/plugins/init.lua").write_text("return {}")
    manager = remotes / "LazyVim/LazyVim.git"
    nested = remotes / "demo/nested.git"
    lock = config / "lazy-lock.json"
    pins = {
        "lazy.nvim": json.loads(lock.read_text())["lazy.nvim"],
        "LazyVim": publish(
            manager,
            "lua/lazyvim/plugins/init.lua",
            'return {{"demo/nested", lazy=false}}',
        ),
        "nested": publish(
            nested,
            "plugin/version.lua",
            'vim.fn.writefile({"pinned"}, vim.env.HOME .. "/loaded")',
        ),
    }
    publish(
        nested,
        "plugin/version.lua",
        'vim.fn.writefile({"latest"}, vim.env.HOME .. "/loaded")',
    )
    lock.write_text(json.dumps(pins))

    result = subprocess.run(
        ["nvim", "--headless", "-i", "NONE", "+Lazy! restore", "+qa"],
        cwd=home,
        env=mac_env,
        timeout=60,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert (home / "loaded").read_text().strip() == "pinned", result.stderr
    assert lock.read_text() == json.dumps(pins)
    installed = home / ".local/share/nvim/lazy/nested"
    assert git(installed, "rev-parse", "HEAD") == pins["nested"]["commit"]
