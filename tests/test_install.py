"""Isolated macOS tests with real Git/chezmoi and stand-ins for package installers."""

import json
import shutil
import sys

import pytest

from zbs import snapshots as zbs
from zbs.workspace import Workspace

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS installation")


def test_plan_is_read_only(mac):
    cmd, home, _, _ = mac

    report = cmd("./install.sh", "--plan", "--components", "shell")

    assert "replace  .zshrc" in report and "VS Code extensions" not in report
    assert not (home / zbs.BASE).exists() and not (home / "bundle").exists()
    assert (home / ".zshrc").read_text() == "# initial\n"


def test_blank_confirmation_cancels(mac):
    cmd, home, _, _ = mac

    cmd("./install.sh", "--apply", "--select", answer="shell\n\n")

    assert not (home / zbs.BASE).exists() and not (home / "bundle").exists()
    assert (home / ".zshrc").read_text() == "# initial\n"


@pytest.mark.parametrize("reason", ["component", "source", "directory"])
def test_refuse_bad_installation(mac, reason):
    cmd, home, repo, upstream = mac
    cwd = upstream if reason == "source" else repo
    parts = "bad" if reason == "component" else "all"
    if reason == "directory":
        (home / ".claude/skills/zbs-dotfiles").mkdir(parents=True)

    cmd(
        "./install.sh",
        "--apply",
        "--components",
        parts,
        answer="y\n",
        cwd=cwd,
        success=False,
    )

    assert not (home / "bundle").exists()
    assert not (home / zbs.BASE).exists()


@pytest.mark.parametrize("parts", ["shell", "go,vscode", "all"])
def test_component_scope(mac, parts):
    cmd, home, _, _ = mac
    vs = home / "Library/Application Support/Code/User/settings.json"
    mode = (home / "Library").stat().st_mode

    cmd("./install.sh", "--apply", "--components", parts, answer="y\n")

    assert (home / "Library").stat().st_mode == mode
    assert "name = Local test" in (home / ".gitconfig").read_text()
    assert "zbs" in cmd("zsh", "-ic", "whence -w zbs")
    assert cmd("chezmoi", "status", "--include=files,symlinks") == ""
    assert (home / ".config/zbs/components").is_file()
    assert (home / ".config/zbs").stat().st_mode & 0o777 == 0o700
    assert (home / ".local/state/zbs/backups/last.json").is_file()
    assert not (home / ".config/mac-setup").exists()
    assert (home / ".claude/skills/zbs-dotfiles").is_symlink() == (parts == "all")
    assert (home / ".config/git/config").exists() == (parts == "all")
    assert (home / ".config/nvim").exists() == (parts == "all")
    bundle = (home / "bundle").read_text()
    assert 'brew "jq"' in bundle and 'brew "yq"' in bundle
    for formula in ("rustup", "docker", "docker-compose"):
        assert (f'brew "{formula}"' in bundle) == (parts == "all")
    log = (home / "tools.log").read_text()
    assert ("ms-azuretools.vscode-containers" in log) == (parts == "all")
    assert ("code --install-extension golang.go" in log) == (parts != "shell")
    assert ("ms-python.python" in log) == (parts == "all")
    settings = json.loads(vs.read_text())
    assert ("[go]" in settings) == (parts != "shell")
    assert ("[rust]" in settings) == (parts == "all")
    assert ("[python]" in settings) == (parts == "all")
    if parts == "all":
        assert settings["python.analysis.typeCheckingMode"] == "basic"
    else:
        assert "python.analysis.typeCheckingMode" not in settings


@pytest.fixture
def installed(mac):
    cmd, home, repo, upstream = mac
    cmd("./install.sh", "--apply", "--components", "shell", answer="y\n")
    return cmd, home, repo, upstream


def test_chezmoi_respects_profile(installed):
    cmd, home, _, _ = installed

    cmd("chezmoi", "apply", "--include=files,symlinks")

    assert (
        home / "Library/Application Support/Code/User/settings.json"
    ).read_text() == "{}"
    assert not (home / ".config/git/config").exists()


@pytest.mark.parametrize("selection", ["shell", "inactive"])
def test_old_selection_blocks_unintentional_full_install(mac, selection):
    cmd, home, _, _ = mac
    previous = home / ".config/mac-setup/components"
    previous.parent.mkdir(parents=True)
    previous.write_text(selection + "\n")

    report = cmd("./install.sh", "--plan", success=False)
    managed = cmd("chezmoi", "managed")

    assert "Move ~/.config/mac-setup/components" in report
    assert managed == ""
    assert previous.read_text().strip() == selection
    assert not (home / zbs.PROFILE).exists()
    assert not (home / zbs.BASE).exists()


def test_restore_installation(installed):
    cmd, home, _, _ = installed
    ident = cmd("./install.sh", "--backups").splitlines()[1].split()[0]

    report = cmd("./install.sh", "--restore", ident, answer="y\n")

    assert "will be inactive" in report
    assert (home / ".zshrc").read_text() == "# initial\n"
    assert (home / zbs.PROFILE).read_text().strip() == "inactive"
    assert cmd("chezmoi", "managed") == ""
    cmd("chezmoi", "apply")
    assert (home / ".zshrc").read_text() == "# initial\n"
    assert len(list((home / zbs.BASE).glob("zbs.*"))) == 2


def test_current_upstream(installed):
    cmd, home, _, _ = installed

    report = cmd("./install.sh", "--update")

    assert "up to date" in report
    assert len(list((home / zbs.BASE).glob("zbs.*"))) == 1


@pytest.fixture
def newer(installed):
    cmd, home, repo, upstream = installed
    old = cmd("git", "rev-parse", "HEAD")
    with (upstream / "dot_zshrc").open("a") as f:
        f.write("\n# Upstream change\n")
    cmd("git", "commit", "-qam", "new", cwd=upstream)
    return cmd, home, repo, old


@pytest.mark.parametrize("reason", ["source", "target", "diverged", "cancel"])
def test_update_stops_before_merge(newer, reason):
    cmd, home, repo, _ = newer
    if reason == "source":
        (repo / "untracked").touch()
    if reason == "target":
        (home / ".zshrc").write_text("# custom")
    if reason == "diverged":
        cmd("git", "commit", "--allow-empty", "-qm", "local only")
    old = cmd("git", "rev-parse", "HEAD")
    before = (home / ".zshrc").read_bytes()

    cmd(
        "./install.sh",
        "--update",
        answer="n\n" if reason == "cancel" else "y\n",
        success=reason in ("cancel", "target"),
    )

    assert cmd("git", "rev-parse", "HEAD") == old
    assert (home / ".zshrc").read_bytes() == before
    assert len(list((home / zbs.BASE).glob("zbs.*"))) == 1


def test_fast_forward(newer):
    cmd, home, _, old = newer
    original = (home / ".zshrc").read_bytes()
    tools = (home / "tools.log").read_bytes()

    report = cmd("./install.sh", "--update", "--diff", answer="y\ny\n")

    assert "Upstream change" in report
    assert cmd("git", "rev-parse", "HEAD") != old
    assert "Upstream change" in (home / ".zshrc").read_text()
    assert (home / "tools.log").read_bytes() == tools
    assert not (home / ".config/git/config").exists()
    assert any(
        (d / ".zshrc").read_bytes() == original for d in (home / zbs.BASE).glob("zbs.*")
    )


def test_update_keeps_ignored_local_file(installed):
    cmd, home, repo, upstream = installed
    name = "dot_config/zsh/local.zsh"
    (repo / name).write_text("# personal")
    (upstream / name).write_text("# incoming")
    cmd("git", "add", "-f", name, cwd=upstream)
    cmd("git", "commit", "-qm", "path collision", cwd=upstream)
    original = cmd("git", "rev-parse", "HEAD")
    target = (home / ".zshrc").read_bytes()

    cmd("./install.sh", "--update", answer="y\ny\n", success=False)

    assert cmd("git", "rev-parse", "HEAD") == original
    assert (repo / name).read_text() == "# personal"
    assert (home / ".zshrc").read_bytes() == target


def test_clean_mac_author_survives_reinstall_and_update(mac, mac_env):
    cmd, home, _, upstream = mac
    (home / ".gitconfig").unlink()
    for name in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL"):
        mac_env.pop(name)
    install = ("./install.sh", "--apply", "--components", "shell,git,security")
    cmd(*install, answer="y\n")
    shared = home / ".config/git/config"
    expected = shared.read_bytes()

    for key, value in (
        ("user.name", "Test Author"),
        ("user.email", "local@example.invalid"),
    ):
        cmd("git", "config", "--file", str(home / ".gitconfig"), key, value)
    cmd(*install, answer="y\n")
    cmd("git", "commit", "--allow-empty", "-qm", "next", cwd=upstream)
    cmd("./install.sh", "--update", answer="y\ny\n")

    assert cmd("git", "config", "user.name") == "Test Author"
    assert cmd("git", "config", "user.email") == "local@example.invalid"
    assert shared.read_bytes() == expected
    assert cmd("chezmoi", "verify", "--include=files,symlinks") == ""


@pytest.mark.parametrize("command", ["--apply", "apply", "--extensions", "extensions"])
def test_install_requires_command_line_tools(mac, command):
    cmd, home, _, _ = mac
    probe = home.parent / "bin/xcode-select"
    probe.write_text("#!/bin/sh\nexit 1\n")
    probe.chmod(0o755)

    report = cmd("./install.sh", command, "--select", success=False)

    assert "xcode-select --install" in report
    assert not (home / "tools.log").exists()


def test_check_preserves_unrelated_git_index(mac, mac_env):
    cmd, _, _, other = mac
    (other / "staged").write_text("staged only")
    cmd("git", "add", "staged", cwd=other)
    (other / "staged").write_text("working copy")
    index = other / ".git/index"
    before = index.read_bytes()
    mac_env["GIT_INDEX_FILE"] = str(index)

    cmd(str(Workspace.locate().root / "scripts/check.sh"))

    assert index.read_bytes() == before
    assert cmd("git", "show", ":staged", cwd=other) == "staged only"


def test_redirected_update_and_audit_stay_in_source(newer, mac_env):
    cmd, home, repo, old = newer
    other = home / "different"
    cmd("git", "clone", "-q", str(repo), str(other))
    index = other / ".git/index"
    before = index.read_bytes()
    scanner = home.parent / "bin/gitleaks"
    scanner.write_text(
        '#!/bin/sh\ngit rev-parse --show-toplevel >> "$HOME/scans"\necho "[]"\n'
    )
    scanner.chmod(0o755)
    mac_env.update(
        GIT_DIR=str(other / ".git"),
        GIT_WORK_TREE=str(other),
        GIT_INDEX_FILE=str(index),
        GIT_COMMON_DIR=str(other / ".git"),
    )

    cmd("./install.sh", "--update", answer="y\ny\n")
    cmd("./install.sh", "--audit", "--secrets")

    assert (home / "scans").read_text().splitlines() == [str(repo)] * 2
    assert index.read_bytes() == before
    assert "Upstream change" not in (other / "dot_zshrc").read_text()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        mac_env.pop(key)
    assert cmd("git", "rev-parse", "HEAD", cwd=other) == old
    assert cmd("git", "rev-parse", "HEAD") != old


@pytest.mark.parametrize("link", [False, True])
def test_global_ignore_remains_private_after_apply_and_update(mac, link):
    cmd, home, _, upstream = mac
    ignore = home / ".config/git/ignore"
    ignore.parent.mkdir(parents=True)
    if link:
        ignore.symlink_to(home / "personal-ignore")
    ignore.write_text(".env\n")
    ignore.chmod(0o600)
    project = home / "demo"
    cmd("git", "init", "-q", str(project))
    (project / ".env").write_text("synthetic")

    cmd("./install.sh", "--apply", "--components", "git", answer="y\n")
    cmd("git", "commit", "--allow-empty", "-qm", "next", cwd=upstream)
    cmd("./install.sh", "--update", answer="y\ny\n")
    cmd("git", "add", "--all", cwd=project)

    assert ignore.read_text() == ".env\n"
    assert ignore.is_symlink() == link
    assert ignore.stat().st_mode & 0o777 == 0o600
    assert cmd("git", "status", "--porcelain", cwd=project) == ""
    assert cmd("git", "ls-files", cwd=project) == ""


@pytest.mark.parametrize("layout", ["XDG_CONFIG_HOME", "ZDOTDIR", "umask"])
def test_custom_layout_stops_before_packages(mac, mac_env, layout):
    cmd, home, _, _ = mac
    if layout == "umask":
        config = home / ".config/chezmoi/chezmoi.toml"
        config.parent.mkdir(parents=True)
        mask = int(cmd("chezmoi", "execute-template", "{{ .chezmoi.config.umask }}"))
        config.write_text("umask = " + ("0o077" if mask != 0o077 else "0o022") + "\n")
    else:
        mac_env[layout] = str(home / "custom")

    report = cmd(
        "./install.sh", "--apply", "--components", "git", answer="y\n", success=False
    )

    assert layout in report
    assert not (home / "bundle").exists()
    assert not (home / zbs.BASE).exists()


@pytest.mark.parametrize(
    "field",
    ["[user]\n email = helper@example.invalid", "[core]\n excludesFile = ~/personal"],
)
def test_personal_git_settings_need_migration(mac, field):
    cmd, home, _, _ = mac
    config = home / ".config/git/config"
    config.parent.mkdir(parents=True)
    config.write_text(field)

    report = cmd(
        "./install.sh", "--apply", "--components", "git", answer="y\n", success=False
    )

    assert "personal Git settings" in report
    assert config.read_text() == field
    assert not (home / "bundle").exists()


def test_private_chezmoi_paths_block_publication(mac):
    cmd, home, repo, _ = mac
    private = home / zbs.BASE
    private.mkdir(parents=True, mode=0o700)
    (private / "note").write_text("sample")
    (home / ".gitconfig").chmod(0o600)
    cmd("chezmoi", "add", str(private), str(home / ".gitconfig"))
    backup = next(repo.glob("*dot_local/*state/*zbs/private_backups/note"))
    identity = repo / "private_dot_gitconfig"
    assert identity.is_file()
    for name in (
        backup,
        identity,
        repo / "private_dot_ssh/config",
        repo / "private_dot_zsh_history",
    ):
        cmd("git", "check-ignore", str(name))
    scanner = home.parent / "bin/gitleaks"
    scanner.write_text('#!/bin/sh\necho "[]"\n')
    scanner.chmod(0o755)
    cmd("git", "add", "-f", str(backup), str(identity))

    report = cmd("./install.sh", "--audit", "--secrets", success=False)

    assert "private_backups/note" in report
    assert "private_dot_gitconfig" in report


def test_private_file_deleted_from_head_is_reported(mac):
    cmd, home, repo, _ = mac
    scanner = home.parent / "bin/gitleaks"
    scanner.write_text('#!/bin/sh\necho "[]"\n')
    scanner.chmod(0o755)
    target = repo / "private_dot_gitconfig"
    target.write_text("# fixture")
    cmd("git", "add", "-f", target.name)
    cmd("git", "commit", "-qm", "added")
    target.unlink()
    cmd("git", "commit", "-qam", "removed")

    report = cmd("./install.sh", "--audit", "--secrets", success=False)

    assert "private_dot_gitconfig" in report


def test_shell_only_fallback_editor(mac, mac_env):
    cmd, home, repo, _ = mac
    (home / ".config/zsh").mkdir(parents=True)
    editor = home / "editors/test-editor"
    editor.parent.mkdir()
    editor.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    editor.chmod(0o755)
    mac_env.update(PATH=str(editor.parent), EDITOR="test-editor --wait")
    script = 'source "$1"\neval "zshlocal; zshconfig"\nprint -r -- "$PWD"'

    result = cmd(
        "/bin/zsh", "-fc", script, "zsh", str(repo / "dot_config/zsh/aliases.zsh")
    )

    assert result.splitlines() == [
        "--wait",
        str(home / ".config/zsh/local.zsh"),
        str(home / ".config/zsh"),
    ]


def test_restore_removed_and_undo(mac):
    cmd, home, _, _ = mac
    init = home / ".config/nvim/init.lua"
    init.parent.mkdir(parents=True)
    init.write_text("-- original")
    cmd("./install.sh", "--apply", "--components", "git,nvim,ai", answer="y\n")
    init.write_text("-- personal")
    flags = ("--components", "shell", "--restore-removed", "git,nvim")

    plan = cmd("./install.sh", "--plan", *flags)
    cmd("./install.sh", "--apply", *flags, answer="y\nn\n")

    assert "Personal changes" in plan
    assert init.read_text() == "-- personal"
    assert (home / ".config/git/config").exists()

    cmd("./install.sh", "--apply", *flags, answer="y\ny\n")

    assert init.read_text() == "-- original"
    assert not (home / ".config/git/config").exists()
    assert (home / ".claude/skills/zbs-dotfiles").is_symlink()
    assert "Verified 2/2" in cmd("./install.sh", "--backups", "--verify")

    cmd("./install.sh", "--undo", answer="y\n")

    assert init.read_text() == "-- personal"
    assert (home / ".config/git/config").exists()
    assert "nvim" in (home / zbs.PROFILE).read_text()


def test_undo_confirms_later_edits(installed):
    cmd, home, _, _ = installed
    (home / ".zshrc").write_text("# personal")

    report = cmd("./install.sh", "--undo", answer="n\n")

    assert "later edits" in report
    assert (home / ".zshrc").read_text() == "# personal"


@pytest.mark.parametrize("option", ["mode", "NVIM_APPNAME"])
def test_reject_redirected_install(mac, mac_env, option):
    cmd, home, _, _ = mac
    if option == "mode":
        config = home / ".config/chezmoi/chezmoi.toml"
        config.parent.mkdir(parents=True)
        config.write_text('mode = "symlink"\n')
    else:
        mac_env["NVIM_APPNAME"] = "personal"

    report = cmd(
        "./install.sh", "--apply", "--components", "nvim", answer="y\n", success=False
    )

    assert option in report
    assert not (home / "tools.log").exists()
    assert not (home / zbs.BASE).exists()
    assert not (home / ".zshrc").is_symlink()
    assert (home / ".zshrc").read_text() == "# initial\n"


def test_keep_reselect_restore_original(mac):
    cmd, home, _, _ = mac
    init = home / ".config/nvim/init.lua"
    init.parent.mkdir(parents=True)
    init.write_text("-- personal")
    for selection in ("nvim", "shell", "nvim"):
        cmd("./install.sh", "--apply", "--components", selection, answer="y\n")

    cmd(
        "./install.sh",
        "--apply",
        "--components",
        "shell",
        "--restore-removed",
        "nvim",
        answer="y\n",
    )

    assert init.read_text() == "-- personal"
    assert "nvim" not in zbs.last(home)["origins"]


def test_repeat_install_preserves_undo(mac):
    cmd, home, _, _ = mac
    for _ in range(2):
        cmd("./install.sh", "--apply", "--components", "shell", answer="y\n")

    cmd("./install.sh", "--undo", answer="y\n")

    assert (home / ".zshrc").read_text() == "# initial\n"
    assert (home / zbs.PROFILE).read_text().strip() == zbs.INACTIVE


def test_render_checks_only_included_identity(mac):
    cmd, _, repo, _ = mac
    cmd("git", "config", "--local", "user.email", "local@example.invalid")
    cmd("./scripts/check.sh", "--render")
    aliases = repo / "dot_config/git/aliases.gitconfig"
    cmd("git", "config", "--file", aliases, "user.name", "Example")

    report = cmd("./scripts/check.sh", "--render", success=False)

    assert "Personal identity" in report


@pytest.mark.parametrize("fault", ["checkout", "lock"])
def test_install_verifies_original_pins_before_mason(mac, fault):
    cmd, home, _, _ = mac
    if fault == "checkout":
        cmd(
            "git",
            "commit",
            "--allow-empty",
            "-qm",
            "latest",
            cwd=home.parent / "plugin",
        )
        message = "Different commit: lazy.nvim"
    else:
        tool = home.parent / "bin/nvim"
        tool.write_text(
            tool.read_text() + '\necho "{}" > "$HOME/.config/nvim/lazy-lock.json"\n'
        )
        message = "changed the approved lock"

    report = cmd(
        "./install.sh", "--apply", "--components", "nvim", answer="y\n", success=False
    )

    assert message in report
    assert "--restore zbs." in report
    assert "MasonInstall" not in (home / "tools.log").read_text()


def test_stack_reinstall_and_undo(mac, mac_env):
    cmd, home, _, _ = mac
    tools = home.parent / "bin"
    for tool in ("adb", "ruby", "java", "javac", "flutter", "dart", "gem", "gradlew"):
        path = tools / tool
        path.write_text('#!/bin/sh\necho invoked >> "$HOME/unexpected"\nexit 1\n')
        path.chmod(0o755)
    mac_env["JAVA_HOME"] = str(tools.parent)
    local = home / ".config/zsh/local.zsh"
    local.parent.mkdir(parents=True)
    local.write_text("# personal\n")
    choice = "ruby,ios,android,jvm,flutter"
    flags = ("--components", choice)

    cmd("./install.sh", "--apply", *flags, answer="y\n")
    cmd("./install.sh", "--apply", answer="y\n")

    bundle = (home / "bundle").read_text()
    assert 'brew "swiftformat"' in bundle
    for package in (
        "openjdk",
        "rbenv",
        "ruby-build",
        "android-platform-tools",
        "flutter",
    ):
        assert package not in bundle
    assert (home / zbs.PROFILE).read_text().strip() == "shell," + choice
    assert not (home / "unexpected").exists()
    assert "code --install-extension" not in (home / "tools.log").read_text()
    assert local.read_text() == "# personal\n"

    cmd("./install.sh", "--undo", answer="y\n")

    assert (home / zbs.PROFILE).read_text().strip() == "inactive"
    assert local.read_text() == "# personal\n"
    assert (home / ".zshrc").read_text() == "# initial\n"


@pytest.mark.parametrize("personal", [True, False])
def test_existing_neovim_profile_restores_without_claiming_extra_files(mac, personal):
    cmd, home, _, _ = mac
    config = home / ".config/nvim"
    extra = config / "lua/plugins/languages.lua"
    extra.parent.mkdir(parents=True)
    if personal:
        extra.write_text("-- personal")
    init = config / "init.lua"
    init.write_text("-- original")
    cmd("./install.sh", "--apply", "--components", "nvim", answer="y\n")

    cmd("./install.sh", "--apply", "--components", "nvim,ruby", answer="y\n")
    assert extra.exists() == personal
    cmd(
        "./install.sh",
        "--apply",
        "--components",
        "shell",
        "--restore-removed",
        "nvim",
        answer="y\n",
    )

    assert init.read_text() == "-- original"
    assert extra.exists() == personal
    if personal:
        assert extra.read_text() == "-- personal"


@pytest.mark.parametrize(
    "startup", [".zshrc", ".zprofile", ".config/zsh/env.zsh", ".config/zsh/aliases.zsh"]
)
def test_shell_replacement_requires_separate_sdk_consent(mac, mac_env, startup):
    cmd, home, _, _ = mac
    sdk = home / "custom tools/bin"
    sdk.mkdir(parents=True)
    for name in ("flutter", "dart"):
        tool = sdk / name
        tool.write_text('#!/bin/sh\ntouch "$HOME/unexpected"\n')
        tool.chmod(0o755)
    original = 'export PATH="$HOME/custom tools/bin:$PATH"\n'
    path = home / startup
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(original + 'touch "$HOME/unexpected"\n')
    clean_path = mac_env["PATH"]
    mac_env["PATH"] = f"{sdk}:{clean_path}"
    flags = ("--components", "flutter")

    plan = cmd("./install.sh", "--plan", *flags)
    result = cmd("./install.sh", "--apply", *flags, answer="y\n")

    assert "At risk" in plan and "local.zsh" in plan and startup in plan
    assert "Cancelled" in result and "SDK settings" in result
    assert path.read_text().startswith(original)
    assert not (home / zbs.PROFILE).exists()
    assert not (home / zbs.BASE).exists()
    assert not (home / "bundle").exists()
    assert not (home / "unexpected").exists()

    local = home / ".config/zsh/local.zsh"
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(original)
    cmd("./install.sh", "--apply", *flags, answer="y\ny\n")
    assert local.read_text() == original
    assert 'cask "flutter"' not in (home / "bundle").read_text()
    mac_env["PATH"] = clean_path
    result = cmd("zsh", "-ic", "command -v flutter && ./install.sh --plan")
    assert str(sdk / "flutter") in result
    assert "Skip flutter" in result and "At risk" not in result
    assert not (home / "unexpected").exists()


def test_additional_stacks_install_only_previewed_tools(mac, mac_env):
    cmd, home, _, _ = mac
    tools = home.parent / "bin"
    for name in ("python3", "chezmoi"):
        (tools / name).symlink_to(shutil.which(name))
    mac_env["PATH"] = f"{tools}:/usr/bin:/bin:/usr/sbin:/sbin"
    for name in ("terraform", "php", "stylua"):
        path = tools / name
        path.write_text('#!/bin/sh\necho invoked >> "$HOME/unexpected"\nexit 1\n')
        path.chmod(0o755)
    choice = "vscode,nvim,dotnet,php,devops,elixir,lua,zig"

    report = cmd("./install.sh", "--apply", "--components", choice, answer="y\n")

    bundle = (home / "bundle").read_text()
    log = (home / "tools.log").read_text()
    assert (home / zbs.PROFILE).read_text().strip() == "shell," + choice
    assert "Skip hashicorp/tap/terraform" in report and "Skip composer" in report
    assert "Mason tools: shfmt, lua-language-server" in " ".join(report.split())
    assert "+MasonInstall shfmt lua-language-server +qa" in log
    for name in ("kubernetes-cli", "helm", "kubectx", "elixir-ls", "luarocks", "zls"):
        assert f'brew "{name}"' in bundle
    for name in (
        "php",
        "composer",
        "terraform",
        "docker",
        "stylua",
        "lua-language-server",
    ):
        assert name not in bundle
    for ext in (
        "ms-dotnettools.csharp",
        "bmewburn.vscode-intelephense-client",
        "ms-kubernetes-tools.vscode-kubernetes-tools",
        "hashicorp.terraform",
        "jakebecker.elixir-ls",
        "sumneko.lua",
        "ziglang.vscode-zig",
    ):
        assert ext in report and f"code --install-extension {ext}" in log
    assert not (home / "unexpected").exists()


def test_nvim_alone_protects_lua_tools_from_shell_replacement(mac, mac_env):
    cmd, home, _, _ = mac
    tools = home / "tools"
    tools.mkdir()
    for name in ("stylua", "lua-language-server"):
        (tools / name).symlink_to("/usr/bin/true")
    original = 'export PATH="$HOME/tools:$PATH"\n'
    (home / ".zshrc").write_text(original)
    clean_path = mac_env["PATH"]
    mac_env["PATH"] = f"{tools}:{clean_path}"

    report = cmd("./install.sh", "--apply", "--components", "nvim", answer="y\n")

    assert "Neovim Lua tools" in report and "Cancelled" in report
    assert (home / ".zshrc").read_text() == original
    assert not (home / "bundle").exists()

    local = home / ".config/zsh/local.zsh"
    local.parent.mkdir(parents=True)
    local.write_text(original)
    cmd("./install.sh", "--apply", "--components", "nvim", answer="y\ny\n")
    mac_env["PATH"] = clean_path

    fresh = cmd(
        "zsh", "-ic", "command -v stylua lua-language-server && ./install.sh --plan"
    )

    assert (
        str(tools / "stylua") in fresh and str(tools / "lua-language-server") in fresh
    )
    assert "none missing" in fresh and "At risk" not in fresh
    assert "+MasonInstall shfmt +qa" in (home / "tools.log").read_text()
    assert {p.name for p in (home / ".local/share/nvim/mason/bin").iterdir()} == {
        "shfmt"
    }


def test_nvim_reinstall_keeps_mason_tools(mac):
    cmd, home, _, _ = mac
    flags = ("--apply", "--components", "nvim,lua")
    cmd("./install.sh", *flags, answer="y\n")
    log = home / "tools.log"
    assert "+MasonInstall" in log.read_text()
    log.write_text("")

    cmd("./install.sh", *flags, answer="y\n")

    assert "+Lazy! restore" in log.read_text()
    assert "+MasonInstall" not in log.read_text()


def test_keep_linked_projects_outside_home(mac):
    cmd, home, _, _ = mac
    other = home.parent / "external"
    other.mkdir()
    projects = home / "Developer"
    projects.symlink_to(other)

    result = cmd("./install.sh", "apply", "--components", "shell", answer="y\n")

    assert "Skipping project directories" in result
    assert projects.is_symlink() and not list(other.iterdir())
