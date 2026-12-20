"""Check optional development stacks with an isolated PATH and fake SDKs."""

from pathlib import Path
from unittest.mock import Mock

import pytest

from zbs import diagnostics, doctor, software, stack_checks, toolchains
from zbs.components import declarations, extensions, packages, selected
from zbs.snapshots import PROFILE
from zbs.stacks import Tools
from zbs.toolchains import COMMANDS, LUA_EDITOR, TERRAFORM, mason_bin, mason_tools
from zbs.workspace import Workspace


@pytest.fixture
def ws(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("PATH", str(home / "bin"))
    monkeypatch.setenv("HOMEBREW_PREFIX", str(home / "brew"))
    monkeypatch.setattr(toolchains, "DOTNET_SYSTEM", tmp_path / "dotnet")
    for key in (
        "ASDF_DATA_DIR",
        "MISE_DATA_DIR",
        "XDG_DATA_HOME",
        "DOTNET_ROOT",
        "DOTNET_ROOT_ARM64",
        "DOTNET_ROOT_X64",
    ):
        monkeypatch.delenv(key, raising=False)
    return Workspace(Workspace.locate().root, home)


def binary(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\nexit 99\n")
    path.chmod(0o755)
    return path


def rows(ws, group, deep=True):
    read = Mock(side_effect=AssertionError("Unexpected subprocess"))
    return {
        name: (status, detail)
        for name, status, detail in stack_checks.checks(ws, [group], deep, read)
    }


@pytest.mark.parametrize("group", COMMANDS)
def test_clean_stack_preview_and_editor_gate(ws, group):
    groups = selected(ws, group)
    catalog = ws.components[group]

    plan = software.inventory(ws, groups, [])

    assert groups == ["shell", group]
    assert set(catalog["conditional"]["packages"]) == set(COMMANDS[group])
    assert all(
        any(line.startswith(f'brew "{name}"') for line in plan.brewfile)
        for name in COMMANDS[group]
    )
    assert len(plan.brewfile) == len(set(plan.brewfile))
    assert not plan.missing_extensions and not plan.mason
    assert set(extensions(ws, ["vscode", group])) - set(
        extensions(ws, ["vscode"])
    ) == set(catalog["extensions"])
    assert not any("docker" in line for line in plan.brewfile)


@pytest.mark.parametrize("group", COMMANDS)
def test_existing_launchers_are_kept_and_checked(ws, group):
    for names in COMMANDS[group].values():
        for name in names:
            binary(ws.home / "bin" / name)
    if group == "dotnet":
        (ws.home / "bin/sdk/10").mkdir(parents=True)
        (ws.home / "bin/sdk/10/dotnet.dll").touch()

    plan = software.inventory(ws, [group], [])
    checks = rows(ws, group, deep=False)

    assert not plan.brewfile
    assert plan.shell_tools == (group,)
    assert all(
        checks[name][0] == "PASS"
        for names in COMMANDS[group].values()
        for name in names
    )


@pytest.mark.parametrize(
    "group,manager,blocked",
    [
        ("php", "phpbrew", {"php", "composer"}),
        ("elixir", "kerl", {"erlang", "elixir", "elixir-ls"}),
        ("elixir", "elixir", {"erlang", "elixir", "elixir-ls"}),
        ("lua", "lua", {"lua", "luarocks"}),
        ("zig", "zigup", {"zig", "zls"}),
        ("devops", "tfenv", {TERRAFORM}),
        ("devops", "tenv", {TERRAFORM}),
        ("devops", "kubens", {"kubectx"}),
    ],
)
def test_external_toolchains_block_transitive_dependencies(ws, group, manager, blocked):
    binary(ws.home / "bin" / manager)

    skip = Tools(ws.home).exclusions([group])

    assert set(skip) == blocked


@pytest.mark.parametrize(
    "manager,env", [("asdf", "ASDF_DATA_DIR"), ("mise", "MISE_DATA_DIR")]
)
def test_manager_must_have_the_relevant_installation(ws, monkeypatch, manager, env):
    binary(ws.home / "bin" / manager)
    root = ws.home / "custom"
    monkeypatch.setenv(env, str(root))
    (root / "installs/zig/0.15").mkdir(parents=True)

    skip = Tools(ws.home).exclusions(["zig", "php"])

    assert set(skip) == {"zig", "zls"}
    assert rows(ws, "zig")["zig"][0] == "REVIEW"


@pytest.mark.parametrize(
    "group,formula,command,blocked",
    [
        ("php", "php", "php", {"php", "composer"}),
        ("php", "php@8.3", "php", {"php", "composer"}),
        ("elixir", "erlang", "erl", {"erlang", "elixir", "elixir-ls"}),
        ("elixir", "elixir", "elixir", {"erlang", "elixir", "elixir-ls"}),
        ("lua", "lua", "lua", {"lua", "luarocks"}),
        ("zig", "zig", "zig", {"zig", "zls"}),
    ],
)
def test_new_formula_cannot_upgrade_existing_brew_runtime(
    ws, group, formula, command, blocked
):
    binary(ws.home / "brew/opt" / formula / "bin" / command)

    skip = Tools(ws.home).exclusions([group])

    assert set(skip) == blocked


def test_unlinked_brew_zig_also_blocks_zls(ws, monkeypatch):
    binary(ws.home / "bin/brew")
    monkeypatch.setattr(
        software, "output", Mock(side_effect=[str(ws.home / "brew"), "zig", ""])
    )

    plan = software.inventory(ws, ["zig"], [])

    assert not plan.brewfile


def test_dotnet_brew_wrapper_resolves_sdk_and_nuget(ws):
    opt = ws.home / "brew/opt/dotnet"
    root = opt / "libexec"
    binary(root / "dotnet")
    sdk = root / "sdk/10.0.1"
    sdk.mkdir(parents=True)
    (sdk / "dotnet.dll").touch()
    (sdk / "NuGet.CommandLine.XPlat.dll").touch()
    (ws.home / "bin").mkdir()
    (ws.home / "bin/dotnet").symlink_to(binary(opt / "bin/dotnet"))

    result = rows(ws, "dotnet")

    assert result[".NET SDK"] == result["NuGet"] == ("PASS", "10.0.1")


def test_dotnet_host_alone_does_not_count_as_sdk(ws, monkeypatch):
    binary(ws.home / "bin/dotnet")
    monkeypatch.setenv("DOTNET_ROOT", str(ws.home / "other"))

    result = rows(ws, "dotnet")

    assert (
        result["DOTNET_ROOT"][0]
        == result[".NET SDK"][0]
        == result["NuGet"][0]
        == "REVIEW"
    )
    assert "dotnet" in Tools(ws.home).exclusions(["dotnet"])


def test_inactive_sdk_is_preserved_but_unavailable(ws):
    binary(ws.home / ".dotnet/dotnet")

    plan = software.inventory(ws, ["dotnet"], [])

    assert not plan.brewfile
    assert rows(ws, "dotnet")["dotnet"][0] == "REVIEW"


@pytest.mark.parametrize("deep", [False, True])
def test_devops_doctor_never_executes_clients(ws, monkeypatch, capsys, deep):
    profile = ws.home / PROFILE
    profile.parent.mkdir(parents=True)
    profile.write_text("shell,devops\n")
    for name in ("kubectl", "kubectx", "helm", "k9s", "terraform"):
        binary(ws.home / "bin" / name)
    monkeypatch.setattr(doctor, "problems", lambda *_: [])
    monkeypatch.setattr(diagnostics, "restricted_host", lambda: False)
    monkeypatch.setattr(diagnostics, "fonts", lambda *_: "OK")
    monkeypatch.setattr(
        doctor.subprocess,
        "Popen",
        Mock(side_effect=AssertionError("Unexpected client")),
    )

    def bundle(*args, cwd, **kwargs):
        assert args[:3] == ("brew", "bundle", "check")
        manifest = (Path(cwd) / "Brewfile").read_text()
        assert all(pkg not in manifest for pkg in COMMANDS["devops"])
        assert "docker" not in manifest

    monkeypatch.setattr(diagnostics, "probe", bundle)

    result = doctor.doctor(ws, deep)

    report = capsys.readouterr().out
    assert result == 1 and "REVIEW     kubens" in report
    assert "PASS       terraform" in report
    assert ("terraform-ls" in report) == deep
    assert "1 item(s) to review." in report


def test_missing_devops_tools_do_not_resolve_taps(ws, monkeypatch):
    contents = []
    monkeypatch.setattr(
        diagnostics,
        "probe",
        lambda *args, cwd, **kw: contents.append((Path(cwd) / "Brewfile").read_text()),
    )

    diagnostics.homebrew(ws, ["shell", "devops"])

    assert 'brew "chezmoi"' in contents[0]
    assert all(name not in contents[0] for name in COMMANDS["devops"])


@pytest.mark.parametrize(
    "name", ["other/tap/terraform", "hashicorp/tap/vault", 'hashicorp/tap/terraform"']
)
def test_tap_exception_is_exact(name):
    spec = {"packages": [name]}

    with pytest.raises(ValueError, match="Invalid Homebrew"):
        list(declarations(spec))


@pytest.mark.parametrize("nvim", [False, True])
@pytest.mark.parametrize("provider", ["none", "path", "mason"])
def test_lua_editor_packages_have_one_provider(ws, monkeypatch, nvim, provider):
    monkeypatch.setenv("XDG_DATA_HOME", str(ws.home / "data"))
    groups = ["lua", "nvim"] if nvim else ["lua"]
    if provider != "none":
        root = mason_bin(ws.home) if provider == "mason" else ws.home / "bin"
        for name in LUA_EDITOR:
            binary(root / name)

    plan = software.inventory(ws, groups, [])

    for name in LUA_EDITOR:
        assert (f'brew "{name}"' in plan.brewfile) == (provider == "none" and not nvim)
        assert (name in plan.mason) == (nvim and provider == "none")
        assert (name in mason_tools(ws, groups)) == (nvim and provider != "path")
    if provider == "mason":
        assert rows(ws, "lua")["Neovim · stylua"][0] == "PASS"


def test_devops_and_containers_have_disjoint_packages(ws):
    docker = {name for _, name, *_ in packages(ws, ["containers"])}

    devops = {name for _, name, *_ in packages(ws, ["devops"])}

    assert docker.isdisjoint(devops)
    assert TERRAFORM in devops and "docker" in docker


@pytest.mark.parametrize("present", [False, True])
def test_trust_only_the_previewed_terraform_formula(ws, capsys, present):
    if present:
        binary(ws.home / "bin/terraform")

    plan = software.inventory(ws, ["devops"], [])

    trusted = [line for line in plan.brewfile if "trusted" in line]
    assert trusted == (
        [] if present else ['brew "hashicorp/tap/terraform", trusted: true']
    )
    assert ("Homebrew trust" in capsys.readouterr().out) == (not present)


@pytest.mark.parametrize("name,group", [("elixir-ls", "elixir"), ("zls", "zig")])
def test_existing_mason_language_servers_are_kept(ws, name, group):
    binary(mason_bin(ws.home) / name)

    plan = software.inventory(ws, [group, "nvim"], [])

    assert f'brew "{name}"' not in plan.brewfile
    assert name not in plan.mason
    assert rows(ws, group)[f"Neovim · {name}"][0] == "PASS"


@pytest.mark.parametrize(
    "release,warning", [("0.15.2", False), ("0.16.0", True), ("master", False)]
)
def test_zig_series_from_known_install_directories(ws, release, warning):
    (ws.home / "bin").mkdir()
    for name, version in [("zig", "0.15.1"), ("zls", release)]:
        path = binary(ws.home / "brew/Cellar" / name / version / "bin" / name)
        (ws.home / "bin" / name).symlink_to(path)

    checks = rows(ws, "zig")

    assert ("Zig and ZLS" in checks) == warning
    if warning:
        assert checks["Zig and ZLS"][0] == "REVIEW"


@pytest.mark.parametrize(
    "key", [None, "DOTNET_ROOT", "DOTNET_ROOT_ARM64", "DOTNET_ROOT_X64"]
)
def test_dotnet_shim_cannot_prove_sdk_or_hide_broken_roots(ws, monkeypatch, key):
    launcher = binary(ws.home / ".asdf/shims/dotnet")
    monkeypatch.setenv("PATH", str(launcher.parent))
    if key:
        monkeypatch.setenv(key, str(ws.home / "missing"))

    result = rows(ws, "dotnet")

    assert result[".NET SDK"][0] == result["NuGet"][0] == "INCOMPLETE"
    if key:
        assert result[key][0] == "REVIEW"
    assert "dotnet" in Tools(ws.home).exclusions(["dotnet"])


def test_dotnet_apphost_can_use_another_runtime(ws, monkeypatch):
    binary(ws.home / "bin/dotnet")
    apphost = binary(ws.home / "other/dotnet")
    monkeypatch.setenv("DOTNET_ROOT_X64", str(apphost.parent))

    report = rows(ws, "dotnet")

    assert report["DOTNET_ROOT_X64"][0] == "INFO"


@pytest.mark.parametrize("external", [True, False])
def test_zls_version_uses_the_server_selected_by_neovim(ws, external):
    (ws.home / "bin").mkdir()
    for name in ("zig", "zls") if external else ("zig",):
        path = binary(ws.home / "brew/Cellar" / name / "0.15.2/bin" / name)
        (ws.home / "bin" / name).symlink_to(path)
    mason = binary(mason_bin(ws.home) / "zls")
    receipt = mason.parent.parent / "packages/zls/mason-receipt.json"
    receipt.parent.mkdir(parents=True)
    receipt.write_text('{"source":{"id":"pkg:github/zigtools/zls@0.16.0"}}')

    checks = rows(ws, "zig")

    assert ("Zig and ZLS" in checks) == (not external)
    if not external:
        assert checks["Zig and ZLS"][0] == "REVIEW"
