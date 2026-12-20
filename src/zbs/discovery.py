"""Local inventory. Never invoke a launcher, a package manager or a shell."""

from __future__ import annotations

import json
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from . import stacks
from .components import GIT_IGNORE, VSCODE
from .local import DIRECTORY, FILES
from .snapshots import PROFILE, safe
from .toolchains import COMMANDS, MANAGERS, command, dotnet_sdks, executable, setting

# These are inventory records, not the contents of editor or shell settings.
PACKAGE = re.compile(r"[a-z0-9][a-z0-9@+_.-]*")
EXTENSION = re.compile(r"([a-z0-9][a-z0-9_-]*\.[a-z0-9][a-z0-9_-]*)-\d+\.\d+\.\d+.*")
SHELL = (
    ".zshrc",
    ".zprofile",
    ".zshenv",
    ".zlogin",
    ".zlogout",
    ".config/zsh/local.zsh",
)
GIT = (".gitconfig", ".config/git/config", ".config/git/aliases.gitconfig", GIT_IGNORE)
FRAMEWORKS = {
    "Oh My Zsh": (".oh-my-zsh",),
    "Powerlevel10k": (
        ".p10k.zsh",
        ".oh-my-zsh/custom/themes/powerlevel10k",
        "powerlevel10k",
    ),
    "Prezto": (".zprezto", ".zpreztorc"),
    "Zinit": (".zinit", ".local/share/zinit"),
}


@dataclass(frozen=True)
class Inventory:
    configuration: tuple[str, ...]
    conflicts: tuple[str, ...]
    commands: tuple[str, ...]
    weak: tuple[str, ...]
    sdks: tuple[tuple[str, str], ...]
    formulae: frozenset[str]
    requested: frozenset[str]
    casks: frozenset[str]
    extensions: frozenset[str]
    extension_error: bool = False


def packages_at(folder):
    return {
        p.name
        for p in folder.glob("*")
        if PACKAGE.fullmatch(p.name) and not p.is_symlink() and p.is_dir()
    }


def record(path, limit=2**20):
    """Bound reads to one regular inventory record. Reject links and special files."""
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        return None
    try:
        parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            with os.fdopen(os.open(path.name, flags, dir_fd=parent), "rb") as stream:
                info = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_nlink != 1
                    or info.st_size > limit
                ):
                    return None
                data = stream.read(limit + 1)
                return json.loads(data) if len(data) <= limit else None
        finally:
            os.close(parent)
    except (OSError, ValueError, RecursionError):
        return None


def requested_formula(folder):
    for receipt in folder.glob("*/INSTALL_RECEIPT.json"):
        info = record(receipt)
        if isinstance(info, dict) and info.get("installed_on_request") is True:
            return True
    return False


def brew_inventory(prefix):
    if not prefix:
        return set(), set(), set()
    cellar = setting("HOMEBREW_CELLAR") or prefix / "Cellar"
    formulae = packages_at(cellar)
    requested = {name for name in formulae if requested_formula(cellar / name)}
    return formulae, requested, packages_at(prefix / "Caskroom")


def extension_ids(home):
    root = home / ".vscode/extensions"
    if root.is_symlink() or root.parent.is_symlink():
        return frozenset()
    # The default profile index excludes stale version folders. Older installs
    # can have just the directory entries and the pending-removal list.
    path = root / "extensions.json"
    index = record(path, 8 * 2**20)
    error = "Cannot read the VS Code extension index."
    if (path.exists() or path.is_symlink()) and not isinstance(index, list):
        raise ValueError(error)
    active = None
    if isinstance(index, list):
        active = set()
        for item in index:
            if not isinstance(item, dict) or not isinstance(
                item.get("identifier"), dict
            ):
                raise ValueError(error)
            name = item["identifier"].get("id")
            if not isinstance(name, str):
                raise ValueError(error)
            meta = item.get("metadata")
            if not (isinstance(meta, dict) and meta.get("isBuiltin")):
                active.add(name.lower())
    removed = record(root / ".obsolete")
    return frozenset(
        match[1]
        for p in root.glob("*")
        if (match := EXTENSION.fullmatch(p.name.lower()))
        and not match[1].startswith("vscode.")
        and (active is None or match[1] in active)
        and not (isinstance(removed, dict) and removed.get(p.name))
        and not p.is_symlink()
        and p.is_dir()
    )


def conflicts(ws, names):
    for name in names:
        if name == GIT_IGNORE:
            continue
        try:
            path = safe(ws.home, name)
        except ValueError:
            yield name
            continue
        if path.is_symlink() and not (
            name == ".claude/skills/zbs-dotfiles"
            and os.readlink(path) == "../../.agents/skills/zbs-dotfiles"
        ):
            yield name


def sdk_evidence(tools):
    home = tools.home
    chain = tools.toolchains
    data = setting("XDG_DATA_HOME") or home / ".local/share"
    roots = (
        (
            "python",
            setting("UV_PYTHON_INSTALL_DIR") or data / "uv/python",
            "*/bin/python3",
        ),
        ("python", setting("PYENV_ROOT") or home / ".pyenv", "versions/*/bin/python"),
        ("ruby", setting("RBENV_ROOT") or home / ".rbenv", "versions/*/bin/ruby"),
        ("ruby", setting("RVM_PATH") or home / ".rvm", "rubies/*/bin/ruby"),
        ("web", setting("NVM_DIR") or home / ".nvm", "versions/node/*/bin/node"),
        ("rust", setting("RUSTUP_HOME") or home / ".rustup", "toolchains/*/bin/rustc"),
        (
            "flutter",
            setting("FVM_CACHE_PATH") or home / "fvm/versions",
            "*/bin/flutter",
        ),
    )
    for group, root, pattern in roots:
        if any(executable(p) for p in root.glob(pattern)):
            yield group, "Managed toolchain"
    for group, aliases, binary in (
        ("python", ("python",), "python3"),
        ("ruby", ("ruby",), "ruby"),
        ("web", ("node", "nodejs"), "node"),
        ("go", ("go", "golang"), "go"),
        ("rust", ("rust",), "rustc"),
        ("jvm", ("java",), "javac"),
        ("flutter", ("flutter",), "flutter"),
        *(
            (group, (pkg.split("/")[-1],), names[0])
            for group, items in COMMANDS.items()
            for pkg, names in items.items()
            if binary_candidate(names[0])
        ),
    ):
        for alias in aliases:
            if any(
                executable(root / "bin" / binary) or executable(root / binary)
                for root in chain.managed_versions(alias)
            ):
                yield group, f"Managed {binary}"
    if tools.sdk:
        yield "android", "Android SDK"
    if tools.studio:
        yield "android", "Android Studio"
    if tools.java and tools.java != tools.jbr and "shims" not in tools.java.parts:
        yield "jvm", "JDK"
    if (
        tools.flutter
        and tools.flutter != command("flutter")
        and "shims" not in tools.flutter.parts
    ):
        yield "flutter", "Flutter SDK"
    if setting("GOROOT") and executable(Path(os.environ["GOROOT"]) / "bin/go"):
        yield "go", "Go SDK"
    developer = setting("DEVELOPER_DIR")
    if any(
        (root / "Contents/Developer/usr/bin/xcodebuild").is_file()
        for folder in tools.apps
        for root in folder.glob("Xcode*.app")
    ) or (
        developer
        and executable(
            (
                developer / "Contents/Developer"
                if developer.suffix == ".app"
                else developer
            )
            / "usr/bin/xcodebuild"
        )
    ):
        yield "ios", "Full Xcode"
    roots = [
        chain.dotnet_root(command("dotnet")),
        *chain.dotnet_roots,
        *chain.managed_versions("dotnet"),
        *chain.managed_versions("dotnet-core"),
    ]
    if any(dotnet_sdks(root) for root in roots):
        yield "dotnet", ".NET SDK"


def binary_candidate(name):
    return name in ("php", "elixir", "lua", "zig", "terraform", "kubectl")


def discover(ws):
    tools = stacks.Tools(ws.home)
    formulae, requested, casks = brew_inventory(tools.prefix)
    names = {name for spec in ws.components.values() for name in spec.get("tools", ())}
    names.update(
        n
        for group in COMMANDS.values()
        for commands in group.values()
        for n in commands
    )
    names.update(n for managers in MANAGERS.values() for n in managers)
    names.update(
        "zsh stow yadm zinit vim code npm python ruby rbenv rvm chruby mise asdf pyenv nvm java javac flutter dart fvm adb sdkmanager".split()
    )
    commands, weak = [], []
    for name in sorted(names):
        path = command(name)
        if not path:
            continue
        commands.append(name)
        try:
            real = path.resolve()
        except RuntimeError:
            weak.append(name)
            continue
        if (
            real.parent == Path("/usr/bin")
            or "shims" in path.parts
            or "shims" in real.parts
        ):
            weak.append(name)
        elif "Cellar" in real.parts:
            keg = real.parts[real.parts.index("Cellar") + 1 :]
            if not keg or keg[0] not in requested:
                weak.append(name)
        elif name in ("rustc", "cargo") and (
            real.name == "rustup"
            or (
                path.parent == (setting("CARGO_HOME") or ws.home / ".cargo") / "bin"
                and command("rustup")
            )
        ):
            weak.append(name)
    config = []
    for name in (
        *SHELL,
        *GIT,
        VSCODE,
        ".config/nvim",
        ".vimrc",
        ".vim",
        ".local/share/nvim/lazy/LazyVim",
        ".config/chezmoi",
        ".local/share/yadm/repo.git",
        ".yadm/repo.git",
        "Library/Preferences/com.googlecode.iterm2.plist",
    ):
        if (ws.home / name).exists() or (ws.home / name).is_symlink():
            config.append(name)
    if (stacks.LIBRARY / "Developer/CommandLineTools").is_dir():
        config.append("Apple Command Line Tools")
    for label, paths in FRAMEWORKS.items():
        if any((ws.home / p).exists() for p in paths):
            config.append(label)
    for group in ("shell", "vscode"):
        for app in ws.components[group]["casks"].values():
            if app and tools.has_app(app):
                config.append(Path(app).stem)
    data = setting("XDG_DATA_HOME") or ws.home / ".local/share"
    if data != ws.home / ".local/share":
        for name in ("yadm/repo.git", "nvim/lazy/LazyVim"):
            if (data / name).exists() or (data / name).is_symlink():
                config.append("$XDG_DATA_HOME/" + name)
    source = data / "chezmoi"
    if source.exists():
        config.append(
            "chezmoi source" if source.resolve() == ws.root else "Other chezmoi source"
        )
    paths = [*ws.paths, PROFILE, *(str(DIRECTORY / f) for f in FILES)]
    try:
        extensions = extension_ids(ws.home)
        extension_error = False
    except ValueError:
        extensions = frozenset()
        extension_error = True
    return Inventory(
        tuple(config),
        tuple(conflicts(ws, paths)),
        tuple(commands),
        tuple(weak),
        tuple(dict.fromkeys(sdk_evidence(tools))),
        frozenset(formulae),
        frozenset(requested),
        frozenset(casks),
        extensions,
        extension_error,
    )
