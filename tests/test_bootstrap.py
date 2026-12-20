"""Exercise the real Neovim startup without reaching any network service."""

import json
import subprocess
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "dot_config/nvim"


@pytest.fixture
def startup(tmp_path, mac_env):
    home = Path(mac_env["HOME"])
    config = home / ".config/nvim"
    config.mkdir(parents=True)
    origin = tmp_path.resolve() / "upstream"
    plugin = origin / "lua/lazy/init.lua"
    plugin.parent.mkdir(parents=True)
    (plugin.parent / "manage").mkdir()
    (plugin.parent / "manage/lock.lua").write_text(
        'return {update = function() vim.fn.writefile({"updated"}, vim.env.HOME .. "/updated") end}'
    )
    mac_env.update(GIT_ALLOW_PROTOCOL="file", XDG_DATA_HOME=str(home / ".local/share"))

    def git(*args):
        return subprocess.check_output(
            ["git", *args], env=mac_env, cwd=origin, text=True
        ).strip()

    git("init", "-q", "-b", "stable")
    git(
        "config",
        "--global",
        f"url.{origin.as_uri()}.insteadOf",
        "https://github.com/folke/lazy.nvim.git",
    )
    for revision in ("approved", "unapproved"):
        plugin.write_text(
            'vim.fn.writefile({"' + revision + '"}, vim.env.HOME .. "/loaded")\n'
            'return {setup = function() require("lazy.manage.lock").update() end}\n'
        )
        git("add", ".")
        git("commit", "-qm", revision)
    lock = config / "lazy-lock.json"
    pin = json.loads((SOURCE / "lazy-lock.json").read_text())["lazy.nvim"]["commit"]
    approved = git("rev-parse", "HEAD^")
    (config / "init.lua").write_text(
        (SOURCE / "init.lua").read_text().replace(pin, approved)
    )
    lock.write_text(json.dumps({"lazy.nvim": {"commit": approved}}))

    def start(*args):
        return subprocess.run(
            ["nvim", "--headless", "-i", "NONE", *args, "+qa"],
            cwd=home,
            env=mac_env,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    return start, home / "loaded", lock, home / ".local/share/nvim/lazy/lazy.nvim"


def test_load_only_pinned_commit(startup):
    start, marker, _, _ = startup

    first = start()
    second = start()

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert marker.read_text().strip() == "approved"
    assert not marker.with_name("updated").exists()


def test_manual_plugin_updates_still_write_the_lock(startup):
    start, marker, _, _ = startup

    result = start('+lua require("lazy.manage.lock").update()')

    assert result.returncode == 0, result.stderr
    assert marker.with_name("updated").is_file()


def test_headless_setup_failure_stops_the_installer(startup):
    start, _, _, _ = startup
    stub = 'lua package.preload["lazy"]=function() return {setup=function() error("setup failed") end} end'

    result = start("--cmd", stub)

    assert result.returncode != 0 and "setup failed" in result.stderr


@pytest.mark.parametrize(
    "fault", ["invalid", "unavailable", "mismatch", "dirty", "extra"]
)
def test_refuse_unverified_bootstrap(startup, fault):
    start, marker, lock, installed = startup
    if fault in ("dirty", "extra", "mismatch"):
        assert start().returncode == 0
        marker.unlink()
    if fault == "dirty":
        (installed / "lua/lazy/init.lua").write_text("error('changed')")
    elif fault == "extra":
        (installed / "lua/lazy.lua").write_text("error('extra')")
    else:
        commit = "stable" if fault == "invalid" else "a" * 40
        if fault == "unavailable":
            init = lock.with_name("init.lua")
            init.write_text(
                init.read_text().replace(
                    json.loads(lock.read_text())["lazy.nvim"]["commit"], commit
                )
            )
        lock.write_text(json.dumps({"lazy.nvim": {"commit": commit}}))

    result = start()

    assert result.returncode != 0 and "zbs:" in result.stderr, result.stderr
    assert not marker.exists()
    if fault in ("invalid", "unavailable"):
        assert not installed.exists()
        assert not list(installed.parent.glob("lazy.nvim.tmp.*"))


def test_git_editor_ignores_external_index(startup, mac_env):
    start, marker, _, _ = startup
    assert start().returncode == 0
    marker.unlink()
    index = marker.parent / "project.index"
    index.write_bytes(b"unrelated index")
    mac_env["GIT_INDEX_FILE"] = str(index)

    result = start()

    assert result.returncode == 0, result.stderr
    assert marker.read_text().strip() == "approved"
    assert index.read_bytes() == b"unrelated index"


@pytest.mark.parametrize(
    "selection,server",
    [
        ("nvim,ruby", "ruby_lsp"),
        ("nvim,ios", "sourcekit"),
        ("nvim,flutter", "dartls"),
        ("nvim,dotnet", "omnisharp"),
        ("nvim,php", "intelephense"),
        ("nvim,devops", "helm_ls terraformls"),
        ("nvim,elixir", "elixirls"),
        ("nvim,zig", "zls"),
        ("nvim,zig,elixir", "elixirls zls"),
        ("nvim", None),
        ("ruby", None),
    ],
)
def test_only_selected_servers_use_existing_launchers(startup, selection, server):
    start, marker, _, _ = startup
    profile = marker.parent / ".config/zbs/components"
    profile.parent.mkdir(parents=True)
    profile.write_text(f"shell,{selection}\n")
    stub = """lua package.preload["lazy"]=function() return {setup=function(config)
        for _,plugin in ipairs(config.spec) do
          if plugin[1] == "neovim/nvim-lspconfig" then
            vim.fn.writefile({vim.json.encode(plugin.opts.servers)}, vim.env.HOME .. "/servers")
          end
        end
      end} end
    vim.fn.executable=function() return 1 end
    vim.fn.exepath=function(cmd) return cmd=="lua-language-server" and "" or "/tools/" .. cmd end"""

    if selection == "nvim,zig,elixir":
        stub += """
        vim.fn.exepath=function() return "" end
        vim.fn.executable=function(cmd) return cmd:find("/mason/bin/") and 1 or 0 end"""

    result = start("--cmd", stub)

    assert result.returncode == 0, result.stderr
    servers = json.loads(marker.with_name("servers").read_text())
    if server:
        assert sorted(servers) == server.split()
        assert all(opts["mason"] is False for opts in servers.values())
        if "zls" in servers:
            expected = (
                marker.parent / ".local/share/nvim/mason/bin/zls"
                if "elixir" in selection
                else Path("/tools/zls")
            )
            assert servers["zls"]["cmd"] == [str(expected)]
    else:
        assert not servers


@pytest.mark.parametrize("external", [False, True])
def test_lazyvim_uses_one_lua_provider(startup, external):
    start, marker, _, _ = startup
    profile = marker.parent / ".config/zbs/components"
    profile.parent.mkdir(parents=True)
    profile.write_text("shell,nvim,lua\n")
    stub = """lua package.preload["lazy"]=function() return {setup=function(config)
        local opts = {ensure_installed={"stylua","shfmt"}}
        for _,plugin in ipairs(config.spec) do
          if plugin[1] == "neovim/nvim-lspconfig" then
            opts.servers = plugin.opts.servers
          elseif plugin[1] == "mason-org/mason.nvim" then
            plugin.opts(plugin, opts)
          end
        end
        vim.fn.writefile({vim.json.encode(opts)}, vim.env.HOME .. "/opts")
      end} end
    vim.fn.exepath=function() return "%s" end""" % (
        "/tools/external" if external else ""
    )

    result = start("--cmd", stub)

    assert result.returncode == 0, result.stderr
    opts = json.loads(marker.with_name("opts").read_text())
    assert opts["ensure_installed"] == (["shfmt"] if external else ["stylua", "shfmt"])
    if external:
        assert opts["servers"]["lua_ls"]["mason"] is False
    else:
        assert not opts["servers"]


@pytest.mark.parametrize("enabled", [True, False])
def test_helm_filetypes_require_a_chart_and_selected_server(startup, enabled):
    start, marker, _, _ = startup
    profile = marker.parent / ".config/zbs/components"
    profile.parent.mkdir(parents=True)
    profile.write_text("shell,nvim,devops\n" if enabled else "shell,nvim\n")
    for directory in ("chart", "plain"):
        folder = marker.parent / directory
        (folder / "templates").mkdir(parents=True)
        for path in (
            "templates/deployment.yaml",
            "templates/_helpers.tpl",
            "values.yaml",
            "config.yaml",
        ):
            (folder / path).touch()
    (marker.parent / "chart/Chart.yaml").touch()
    stub = """lua vim.fn.exepath=function(cmd) return cmd=="helm_ls" and "/tools/helm_ls" or "" end"""
    probe = """+lua local types = {}
    for _,dir in ipairs({"chart", "plain"}) do
      for _,path in ipairs({"templates/deployment.yaml","templates/_helpers.tpl","values.yaml","config.yaml"}) do
        table.insert(types, vim.filetype.match({filename=vim.env.HOME .. "/" .. dir .. "/" .. path}) or "")
      end
    end
    vim.fn.writefile(types, vim.env.HOME .. "/types")"""

    result = start("--cmd", stub, probe)

    assert result.returncode == 0, result.stderr
    types = marker.with_name("types").read_text().splitlines()
    assert types[:4] == (
        ["helm", "helm", "yaml.helm-values", "yaml"] if enabled else types[4:]
    )
    assert types[4] == types[6] == types[7] == "yaml" and types[5] != "helm"
