"""Preview the selected changes. Install software only after confirmation."""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from . import recovery, terminal, wizard
from .components import GIT_CONFIG, GIT_CONFIGS, GIT_IGNORE, check_exports, targets
from .diagnostics import verify_plugins
from .local import DIRECTORY, Local, digest
from .snapshots import (
    BASE,
    PROFILE,
    backup,
    last,
    preview,
    read_json,
    safe,
    state,
)
from .software import Software, brew_environment, install_extensions, inventory
from .toolchains import mason_tools, missing_mason
from .workspace import Workspace, git_environment, output, run

if TYPE_CHECKING:
    from .preferences import Changes


def stage_profile(home, staged, groups):
    """Keep existing selection permissions, using the umask for a new file."""
    current = safe(home, PROFILE)
    staged.write_text(",".join(groups) + "\n")
    try:
        mode = current.lstat().st_mode
    except FileNotFoundError:
        return
    if not stat.S_ISREG(mode):
        raise ValueError(f"Expected a regular file: {current}")
    staged.chmod(mode & 0o777)


def render(ws: Workspace, folder, groups, names, local):
    """Evaluate the chosen profile without changing the real home or chezmoi state."""
    env = {
        k: v
        for k, v in git_environment().items()
        if not k.startswith(("XDG_", "CHEZMOI_"))
    }
    env["HOME"] = str(folder)
    profile = folder / PROFILE
    profile.parent.mkdir(parents=True)
    stage_profile(ws.home, profile, groups)
    if "vscode" in groups and local.vscode is not None:
        (folder / DIRECTORY).mkdir(mode=0o700)
        (folder / DIRECTORY / "vscode.json").write_bytes(local.vscode)
    if local.theme is not None:
        (folder / DIRECTORY).mkdir(mode=0o700, exist_ok=True)
        target = folder / DIRECTORY / "theme.json"
        target.write_bytes(local.theme)
        target.chmod(0o600)
    private_ignore = GIT_IGNORE in ws.paths and GIT_IGNORE not in names
    if private_ignore:
        # Reproduce the presence of a private ignore file without copying it.
        (folder / GIT_IGNORE).parent.mkdir(parents=True)
        (folder / GIT_IGNORE).touch()
    cm = [
        "chezmoi",
        "--source",
        ws.root,
        "--destination",
        folder,
        "--persistent-state",
        folder / "state.boltdb",
    ]
    if set(output(*cm, "managed", "-i", "files,symlinks", env=env).splitlines()) != set(
        names
    ):
        raise ValueError("The selected files differ from scripts/managed.txt.")
    run(*cm, "apply", "--include=files,dirs,symlinks", env=env)
    if private_ignore:
        (folder / GIT_IGNORE).unlink()
    for name in names:
        if name.endswith((".zsh", ".zshrc", ".zprofile")):
            run("zsh", "-dfn", folder / name, env=env)
    return state(folder, [*names, PROFILE])


def render_again(ws, folder, groups, names, local, *, original=None):
    """Re-read the approved source and profile inputs before a write."""
    (original or local).verify(ws.home)
    current = Workspace(ws.root, ws.home)
    if current.components != ws.components or current.paths != ws.paths:
        raise ValueError("Source changed after preview. Preview again.")
    return render(current, folder, groups, names, local)


def check_layout(ws: Workspace):
    for key, expected in (
        ("XDG_CONFIG_HOME", ws.home / ".config"),
        ("ZDOTDIR", ws.home),
    ):
        if os.getenv(key) and Path(os.environ[key]).resolve() != expected.resolve():
            raise ValueError(f"Custom {key} is unsupported. zbs expects {expected}.")
    if shutil.which("chezmoi"):
        if (
            output("chezmoi", "execute-template", "{{ .chezmoi.config.mode }}")
            != "file"
        ):
            raise ValueError(
                "zbs requires chezmoi file mode. Check your chezmoi configuration."
            )
        mask = int(output("chezmoi", "execute-template", "{{ .chezmoi.config.umask }}"))
        current = os.umask(0o077)
        os.umask(current)
        if mask != current:
            raise ValueError(
                f"chezmoi umask {mask:03o} differs from shell umask {current:03o}. "
                "Use matching masks before you preview or install."
            )


def source_check(ws: Workspace):
    check_layout(ws)
    if Path(output("chezmoi", "source-path")).resolve() != ws.root:
        raise ValueError(
            "This directory is not your chezmoi source. See docs/install.md."
        )
    if (
        Path(output("chezmoi", "execute-template", "{{ .chezmoi.destDir }}")).resolve()
        != ws.home
    ):
        raise ValueError("zbs requires a chezmoi destination equal to HOME.")


def apply_files(ws: Workspace, groups, names, before, local, *, changed=None):
    source_check(ws)
    local.verify(ws.home)
    if state(ws.home, before) != before:
        raise ValueError("Targets changed. Inspect the backup and run the plan again.")
    profile = safe(ws.home, PROFILE)
    profile.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=profile.parent) as tmp:
        p = Path(tmp) / "components"
        stage_profile(ws.home, p, groups)
        os.replace(p, profile)
    if set(output("chezmoi", "managed", "-i", "files,symlinks").splitlines()) != set(
        names
    ):
        raise ValueError(
            "Unexpected chezmoi targets. Inspect the profile before continuing."
        )
    if changed is not None:
        names = [n for n in names if n in changed]
        if not names:
            return
    paths = [safe(ws.home, name) for name in names]
    for path in paths:
        recovery.ensure_parents(ws.home, path)
    local.verify(ws.home)
    if state(ws.home, names) != {n: before[n] for n in names}:
        raise ValueError("Targets changed. Preview again.")
    # Guard even a change between the last check and the live template read.
    env = git_environment(
        ZBS_EXPECTED_VSCODE=digest(local.vscode), ZBS_EXPECTED_THEME=digest(local.theme)
    )
    run("chezmoi", "apply", "--include=files,symlinks", "--force", *paths, env=env)
    if GIT_IGNORE in names:
        # The new file is now personal and excluded by .chezmoiignore.
        created = safe(ws.home, GIT_IGNORE)
        if (
            created.is_symlink()
            or created.read_bytes() != (ws.root / "dot_config/git/ignore").read_bytes()
        ):
            raise ValueError("Could not verify the initial Git exclusions.")
        paths.remove(created)
    run("chezmoi", "verify", *paths)


PROTECTED_GIT = r"^(user\.(name|email)|core\.excludesfile|include(if\..*)?\.path)$"


def check_git_config(ws: Workspace, names=GIT_CONFIGS):
    """Check only files that this operation can replace, without following includes."""
    for name in GIT_CONFIGS:
        if name in names:
            _check_git_file(ws, name)


def _check_git_file(ws, name):
    config = safe(ws.home, name)
    if config.is_symlink():
        raise ValueError(
            "Git config is a symbolic link. Keep your personal settings or omit Git."
        )
    if config.exists():
        found = subprocess.run(
            [
                "git",
                "config",
                "--file",
                config,
                "--no-includes",
                "-z",
                "--get-regexp",
                PROTECTED_GIT,
            ],
            env=git_environment(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if found.returncode not in (0, 1):
            raise ValueError(f"Cannot read ~/{name}. Check your Git settings.")
        # Accept both generations of the managed file, never arbitrary includes.
        aliases = b"include.path\naliases.gitconfig\0"
        personal = b"include.path\n~/.config/zbs/local/git.config\0"
        if found.stdout and not (
            name == GIT_CONFIG and found.stdout in (aliases, aliases + personal)
        ):
            raise ValueError(
                "Preserve personal Git settings in ~/.gitconfig before selecting Git. See docs/install.md."
            )


@dataclass(frozen=True)
class InstallationPlan:
    """The approved software, file fingerprints and sources of restored settings."""

    groups: tuple[str, ...]
    names: tuple[str, ...]
    local: Local
    software: Software
    before: tuple[tuple[str, str | None], ...]
    after: tuple[tuple[str, str | None], ...]
    originals: tuple[tuple[str, tuple[Path, str | None]], ...]
    edits: tuple[str, ...]
    startup: tuple[str, ...]
    preferences: Changes | None = None

    @property
    def original(self):
        return self.preferences.original if self.preferences else self.local

    def verify(self, ws, folder):
        render_again(
            ws, folder, self.groups, self.names, self.local, original=self.original
        )
        if self.preferences:
            self.preferences.stage(folder)
        recovery.add_originals(folder, dict(self.originals))
        if state(folder, dict(self.before)) != dict(self.after):
            raise ValueError("Source changed after preview. Preview again.")


def startup_replacements(home, changes, before):
    """Never evaluate startup files to guess which statements set up an SDK."""
    for name in changes:
        if name not in (".zprofile", ".zshrc") and not name.startswith(".config/zsh/"):
            continue
        if not before.get(name):
            continue
        path = safe(home, name)
        if path.is_symlink():
            yield name
            continue
        with path.open("rb") as stream:
            if any(
                line.strip() and not line.lstrip().startswith(b"#") for line in stream
            ):
                yield name


def prepare_plan(
    ws: Workspace,
    groups,
    apply,
    detail,
    restore_removed=None,
    menu=False,
    *,
    preferences=None,
    detected=None,
) -> InstallationPlan | None:
    local = preferences.desired if preferences else Local.load(ws.home)
    check_layout(ws)
    if "nvim" in groups and os.getenv("NVIM_APPNAME", "nvim") != "nvim":
        raise ValueError("Unset NVIM_APPNAME or omit the Neovim component.")
    if apply and "git" in groups:
        check_git_config(ws)
    check_exports(ws)
    names = targets(ws, groups)
    software = inventory(ws, groups, names, local, detected=detected)
    sources = recovery.removed_files(
        ws, groups, restore_removed, apply and menu and wizard.interactive()
    )
    personal = preferences.paths if preferences else []
    before = state(ws.home, names + list(sources) + [PROFILE] + personal)
    terminal.section("Configuration")
    terminal.row("Managed targets", f"{len(names)} files and links + local selection")
    if sources:
        terminal.row("Original settings", f"{len(sources)} paths")
    if not shutil.which("chezmoi"):
        if preferences:
            raise ValueError("The onboarding preview requires chezmoi.")
        print(
            f"New: {list(before.values()).count(None)}. Install chezmoi for an exact comparison."
        )
        for name, value in before.items():
            print(f"  {'exists' if value else 'create':8} {name}")
        if not apply:
            return
        if not shutil.which("brew"):
            raise ValueError("Install Homebrew first. See https://brew.sh/.")
        if not wizard.confirm(
            "Install chezmoi with Homebrew to prepare the full preview?"
        ):
            return
        local.verify(ws.home)
        run("brew", "install", "chezmoi", env=brew_environment())
    if apply:
        source_check(ws)
    with tempfile.TemporaryDirectory(prefix="zbs-plan-") as tmp:
        folder = Path(tmp)
        after = render(ws, folder, groups, names, local)
        recovery.add_originals(folder, sources)
        if preferences:
            preferences.stage(folder)
        after.update(state(folder, [*sources, *personal]))
        changes = preview(ws.home, folder, before, after, detail)
    previous = recovery.applied_files(ws, last(ws.home))
    edits = [
        k
        for k in sources
        if k in changes and (k not in previous or previous[k] != before[k])
    ]
    startup = (
        tuple(startup_replacements(ws.home, changes, before))
        if software.shell_tools
        else ()
    )
    plan = InstallationPlan(
        tuple(groups),
        tuple(names),
        local,
        software,
        tuple(before.items()),
        tuple(after.items()),
        tuple(sources.items()),
        tuple(edits),
        startup,
        preferences,
    )
    if plan.edits:
        terminal.row("Personal changes", ", ".join(plan.edits), "!", "peach")
    if startup:
        terminal.row("Startup files", ", ".join(startup), "!", "peach")
        terminal.row("At risk", ", ".join(software.shell_tools), "!", "peach")
        print(
            "  Replacing these files can hide tools found in this shell.\n"
            "  Keep SDK setup in ~/.config/zbs/local/shell.zsh or the existing local.zsh.\n"
            "  Cancel and migrate those settings first if needed."
        )
    new = sum(before[n] is None for n in changes)
    removed = sum(after[n] is None for n in changes)
    terminal.row(
        "Total",
        f"{new} new · {len(changes) - new - removed} replaced · {removed} removed · {len(before) - len(changes)} unchanged",
    )
    terminal.section("Recovery")
    terminal.row("Local backup", f"~/{BASE}/")
    terminal.row("Scope", "Files, links and component selection")
    print()
    return plan


def install(ws: Workspace, groups, apply, detail, restore_removed=None, menu=False):
    plan = prepare_plan(ws, groups, apply, detail, restore_removed, menu)
    if plan is None:
        return
    if not apply:
        print(
            terminal.paint(
                "  Preview only. No packages installed or targets changed.", "green"
            )
        )
        return
    if not shutil.which("brew"):
        raise ValueError("Install Homebrew first.")
    print(
        "Close VS Code. Restore covers files and links only, not packages or editor data."
    )
    if not wizard.confirm("Install selected tools and apply these changes?"):
        print("  Cancelled. No target files changed.")
        return
    if plan.startup and not wizard.confirm(
        "Have you preserved the SDK settings outside the listed files?", "Replace"
    ):
        print("  Cancelled. No target files changed.")
        return
    if plan.edits and not wizard.confirm(
        "Save a backup and replace the listed personal changes?", "Replace"
    ):
        return

    apply_plan(ws, plan)


def apply_plan(ws, plan):
    source_check(ws)
    with tempfile.TemporaryDirectory(prefix="zbs-recheck-") as tmp:
        plan.verify(ws, Path(tmp))
    before = dict(plan.before)
    ident = backup(ws.home, before, "before install")
    with recovery.guidance(ws.home, ident):
        origins = recovery.origins_after_install(
            ws, plan.groups, ident, {name for name, _ in plan.originals}
        )
        plan.original.verify(ws.home)
        install_packages(plan)
        with tempfile.TemporaryDirectory(prefix="zbs-recheck-") as tmp:
            plan.verify(ws, Path(tmp))
            recovery.stage(
                ws.home,
                ident,
                Path(tmp),
                dict(plan.after),
                origins,
                applied={n: v for n, v in plan.after if n in plan.names},
            )
        if plan.preferences:
            if state(ws.home, before) != before:
                raise ValueError(
                    "Targets changed during installation. Review recovery."
                )
            plan.original.verify(ws.home)
            recovery.apply_preferences(
                ws.home, plan.preferences.paths, before, dict(plan.after)
            )
        apply_files(ws, plan.groups, plan.names, before, plan.local)
        recovery.finish(ws.home, recovery.allowed_paths(ws), "resume", initial=True)
        finish_install(ws, plan)


def install_packages(plan):
    if plan.software.brewfile:
        with tempfile.TemporaryDirectory(prefix="zbs-brew-") as tmp:
            brewfile = Path(tmp) / "Brewfile"
            brewfile.write_text("\n".join(plan.software.brewfile) + "\n")
            private = any(
                f'{kind} "{name}"' in plan.software.brewfile
                for kind, name in plan.local.packages
            )
            if private:
                print(
                    "Installing Homebrew packages. Output hidden for personal entries."
                )
            quiet = subprocess.DEVNULL if private else None
            try:
                run(
                    "brew",
                    "bundle",
                    "install",
                    "--no-upgrade",
                    f"--file={brewfile}",
                    cwd=tmp,
                    env=brew_environment(),
                    stdout=quiet,
                    stderr=quiet,
                )
            except subprocess.CalledProcessError as exc:
                if not private:
                    raise
                raise ValueError(
                    f"Homebrew failed (exit {exc.returncode}). Check brew doctor and "
                    "packages.txt privately. Preview missing software with "
                    f"./install.sh plan --components {','.join(plan.groups)} "
                    "(or use zbs plan with the same components)."
                ) from None
    if "rust" in plan.groups:
        os.environ["PATH"] = (
            output(
                "brew",
                "--prefix",
                "rustup",
                env=brew_environment(),
            )
            + "/bin:"
            + os.environ["PATH"]
        )
        run(
            "rustup",
            "toolchain",
            "install",
            "stable",
            "--profile",
            "default",
            "--component",
            "rust-src,rust-analyzer",
        )
        if subprocess.call(
            ["rustup", "default"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        ):
            run("rustup", "default", "stable")


def finish_install(ws, plan):
    projects = ws.home / "Developer"
    if projects.is_symlink():
        print("Keeping the Developer link. Skipping project directories.")
    else:
        for sub in ("personal", "work", "experiments", "opensource", "scripts"):
            (projects / sub).mkdir(parents=True, exist_ok=True)
    plan.local.verify(ws.home)
    install_extensions(plan.software.missing_extensions, plan.local.extensions)
    if "nvim" in plan.groups:
        name = ".config/nvim/lazy-lock.json"
        expected = dict(plan.after)[name]
        data = Path(os.getenv("XDG_DATA_HOME") or ws.home / ".local/share") / "nvim"
        lock = read_json(safe(ws.home, name))
        if state(ws.home, [name])[name] != expected:
            raise ValueError("Neovim lock file changed after preview.")
        run(
            "nvim",
            "--headless",
            "+Lazy! restore",
            "+qa",
            env=git_environment(ZBS_NVIM_INSTALL="1", NVIM_APPNAME="nvim"),
        )
        if state(ws.home, [name])[name] != expected:
            raise ValueError("Neovim changed the approved lock file during restore.")
        verify_plugins(lock, data)
        # LazyVim can supply some of the approved tools during restore.
        missing = missing_mason(ws.home, plan.software.mason)
        if missing:
            run(
                "nvim",
                "--headless",
                "-u",
                "NONE",
                "-i",
                "NONE",
                '+lua vim.opt.rtp:prepend(vim.fn.stdpath("data") .. "/lazy/mason.nvim"); require("mason").setup()',
                "+MasonInstall " + " ".join(missing),
                "+qa",
                env=git_environment(NVIM_APPNAME="nvim"),
            )
        missing = missing_mason(ws.home, mason_tools(ws, plan.groups))
        if missing:
            raise ValueError("Missing Mason tool: " + ", ".join(missing))
    run("tldr", "--update")
    print("Select Mocha in iTerm2. Open a new terminal tab and enter zbs doctor.")
