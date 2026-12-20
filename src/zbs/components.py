"""Map a local component selection to managed paths, packages and extensions."""

import re

from . import terminal, wizard
from .snapshots import INACTIVE, PROFILE, safe
from .stacks import STACKS
from .toolchains import TERRAFORM
from .workspace import Workspace

VSCODE = "Library/Application Support/Code/User/settings.json"
GIT_CONFIG = ".config/git/config"
GIT_CONFIGS = (GIT_CONFIG, ".config/git/aliases.gitconfig")
GIT_IGNORE = ".config/git/ignore"


def selected(ws: Workspace, value=None, menu=False):
    profile = safe(ws.home, PROFILE)
    if profile.is_symlink():
        raise ValueError(f"Expected a regular file: {profile}")
    legacy = ws.home / ".config/mac-setup/components"
    if not profile.exists() and (legacy.exists() or legacy.is_symlink()):
        raise ValueError(
            "Move ~/.config/mac-setup/components to ~/.config/zbs/components "
            "before continuing. See docs/maintenance.md."
        )
    saved = profile.read_text().strip() if profile.exists() else None
    if menu and wizard.interactive():
        initial = (
            selected(ws)
            if saved not in (None, INACTIVE)
            else ["shell", "git", "security"]
        )
        return wizard.choose(ws.components, initial)
    if menu:
        terminal.title("Choose components")
        print()
        for key, spec in ws.components.items():
            terminal.row(key, spec["label"], "✓" if key == "shell" else "·")
        print("\n  Enter names such as shell,git,security or enter all.")
        value = input(terminal.paint("  ❯ ", "green")).strip()
    if value is None:
        if saved == INACTIVE:
            return []
        if saved is None:
            # Keep the legacy CLI default without opting into new SDK downloads.
            return [name for name in ws.components if name not in STACKS]
        value = saved
    if value == "all":
        return list(ws.components)
    requested = {item.strip() for item in value.split(",")}
    if requested - ws.components.keys():
        raise ValueError(f"Invalid components. Use all or {', '.join(ws.components)}.")
    return [name for name in ws.components if name == "shell" or name in requested]


def omitted(ws: Workspace, groups, field):
    return {
        v
        for name, spec in ws.components.items()
        if name not in groups
        for v in spec.get(field, [])
    }


def targets(ws: Workspace, groups):
    skip = omitted(ws, groups, "paths")
    # Seed the global exclusions once. Users own the file from then on.
    if GIT_IGNORE in ws.paths and not any(
        GIT_IGNORE == n or GIT_IGNORE.startswith(n + "/") for n in skip
    ):
        ignore = safe(ws.home, GIT_IGNORE)
        if ignore.exists() or ignore.is_symlink():
            skip.add(GIT_IGNORE)
    return [
        t for t in ws.paths if not any(t == x or t.startswith(x + "/") for x in skip)
    ]


def packages(ws: Workspace, groups, *, skip=()):
    """Keep guarded entries invisible to older CLIs and validate before filtering."""
    for group in groups:
        spec = ws.components[group]
        for section in (spec, spec.get("conditional", {})):
            for entry in declarations(section):
                if entry[1] not in skip:
                    yield entry


def declarations(spec):
    """Build Homebrew declarations from reviewed data, never evaluate input Ruby."""
    for kind, entries in (
        ("brew", ((item, None) for item in spec.get("packages", []))),
        ("cask", spec.get("casks", {}).items()),
    ):
        for name, app in entries:
            if (kind, name) != ("brew", TERRAFORM) and not re.fullmatch(
                r"[a-z0-9][a-z0-9@+_.-]*", name
            ):
                raise ValueError("Invalid Homebrew package name.")
            line = f'{kind} "{name}"'
            if name == TERRAFORM:
                # Grant trust only to the reviewed formula, never the whole tap.
                line += ", trusted: true"
            if app is not None:
                if not re.fullmatch(r"/Applications/[\w .+-]+\.app", app):
                    raise ValueError("Invalid macOS application path.")
                line += f' unless File.directory?("{app}")'
            yield kind, name, app, line


def extensions(ws: Workspace, groups):
    if "vscode" not in groups:
        return []
    ids = {ext for name in groups for ext in ws.components[name].get("extensions", [])}
    for ext, owners in ws.components["vscode"]["sharedExtensions"].items():
        if set(owners).intersection(groups):
            ids.add(ext)
    if not all(re.fullmatch(r"[a-z0-9_-]+\.[a-z0-9_-]+", ext) for ext in ids):
        raise ValueError("Invalid VS Code extension ID.")
    return sorted(ids)


def check_exports(ws):
    """The two portable lists must match the component catalog."""
    expected = sorted(line for *_, line in packages(ws, ws.components))
    actual = (ws.manifest / "Brewfile").read_text().splitlines()
    if sorted(line for line in actual if line and not line.startswith("#")) != expected:
        raise ValueError("Brewfile differs from scripts/components.json.")
    if (ws.manifest / "extensions.txt").read_text().splitlines() != extensions(
        ws, ws.components
    ):
        raise ValueError("extensions.txt differs from scripts/components.json.")
