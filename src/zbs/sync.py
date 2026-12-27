"""Review one direction at a time. Never import a rendered template into Git."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
from collections import Counter
from dataclasses import replace
from pathlib import Path

from . import recovery, wizard
from . import snapshots as s
from .components import GIT_CONFIGS, check_exports, extensions, packages, selected
from .configuration import LABELS, VSCODE, difference, owners, plan
from .installer import PROTECTED_GIT, check_git_config, install, source_check
from .local import (
    DIRECTORY,
    Local,
    ensure_directory,
    inputs,
    merge,
    project_settings,
    settings,
)
from .migrations import history
from .software import require_installation_host
from .workspace import Workspace, git_environment, output, run

PERSONAL = {
    "vscode": "vscode.json",
    "shell": "shell.zsh",
    "git": "git.config",
    "packages": "packages.txt",
    "extensions": "extensions.txt",
}
CATALOG = "scripts/components.json"
MANUAL = "Cannot safely extract this change. Use zbs edit to make it manually."


def choose(title, options):
    if not options:
        raise ValueError("No applicable files.")
    if len(options) == 1:
        return options[0][0]
    return wizard.action(title, options)


def select_files(p, component):
    if component and component not in p.groups:
        raise ValueError("Choose a selected component.")
    if not component:
        groups = list(dict.fromkeys(p.owners[n] for n in p.changes))
        options = [(g, LABELS.get(g, g)) for g in groups]
        component = choose(
            "Sync configuration",
            options + ([("all", "All changed components")] if len(groups) > 1 else []),
        )
    names = [n for n in p.changes if component in ("all", p.owners[n])]
    if len(names) < 2:
        return names
    if wizard.interactive():
        return wizard.files(names)
    print("Use all or comma-separated file numbers.")
    for i, name in enumerate(names, 1):
        print(i, name)
    answer = input("Files (blank to cancel): ").strip()
    if not answer:
        raise wizard.Cancelled
    if answer == "all":
        return names
    indices = {int(i) for i in answer.split(",")}
    if not indices <= set(range(1, len(names) + 1)):
        raise ValueError("Invalid file number.")
    return [n for i, n in enumerate(names, 1) if i in indices]


def source_name(ws, name):
    from .palette import SOURCES

    if name in SOURCES:
        source = s.safe(ws.root, SOURCES[name])
        if source.is_symlink() or not source.is_file():
            raise ValueError(MANUAL)
        return SOURCES[name]
    if name == VSCODE:
        return "scripts/vscode.json.tmpl"
    if name in (".config/zbs/Brewfile", ".config/zbs/extensions.txt"):
        return CATALOG
    source = Path(output("chezmoi", "source-path", ws.home / name))
    relative = str(source.relative_to(ws.root))
    if (
        s.safe(ws.root, relative).is_symlink()
        or not source.is_file()
        or relative.startswith(".git/")
    ):
        raise ValueError(MANUAL)
    return relative


def setting_equal(a, b):
    # Python considers False and 0 equal, unlike JSON.
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def delta(base, live, expected):
    """Keep pending preferences. Import only independent changes from the editor."""
    changes = {}
    for key in base.keys() - live.keys():
        if key in expected:
            raise ValueError(
                "Removed JSON keys need manual review. Use zbs edit vscode."
            )
    for key, value in live.items():
        if key in base and setting_equal(base[key], value):
            continue
        if key in expected and setting_equal(expected[key], value):
            continue
        if (
            isinstance(value, dict)
            and isinstance(base.get(key, {}), dict)
            and isinstance(expected.get(key), dict)
        ):
            nested = delta(base.get(key, {}), value, expected[key])
            if nested:
                changes[key] = nested
        elif (key in base) != (key in expected) or (
            key in base and not setting_equal(base[key], expected[key])
        ):
            raise ValueError(
                "Conflicting pending settings. Review them with zbs edit vscode."
            )
        else:
            changes[key] = value
    return changes


def vscode_delta(p, expected, actual):
    applied = recovery.applied_files(p.ws, s.last(p.ws.home)).get(VSCODE)
    desired = settings(expected)
    base = desired
    if applied != p.after[VSCODE]:
        # A new personal file can change the preview before it reaches VS Code.
        # Reuse a clean render only when its fingerprint proves it was applied.
        with plan(p.ws, p.groups, replace(p.local, vscode=None)) as clean:
            if not applied or clean.after[VSCODE] != applied:
                raise ValueError(
                    "Cannot verify the previous settings. Use zbs edit vscode."
                )
            base = settings((clean.folder / VSCODE).read_bytes())
    patch = delta(base, settings(actual), desired)
    if not patch:
        raise ValueError(
            "No independent VS Code edits to save. Review pending settings with zbs edit vscode."
        )
    return patch


def portable(name, expected, actual):
    """Allow a small language of portable changes in otherwise identical files."""
    if name in (".config/zsh/aliases.zsh", ".zshrc"):
        pattern = r"alias [a-z]{1,8}='(?:git (?:status|diff|log|branch)|ls|eza|pwd)(?: -[a-zA-Z]{1,4})*'"
    elif name == ".config/nvim/lua/config/options.lua":
        pattern = r"vim\.opt\.(?:number|relativenumber|termguicolors|expandtab|wrap|ignorecase|smartcase) = (?:true|false)"
    else:
        pattern = None
    if pattern and actual.startswith(expected):
        extra = actual[len(expected) :].decode()
        return extra.strip() and all(
            re.fullmatch(pattern, line) for line in extra.split("\n") if line
        )
    if name in (
        ".config/git/config",
        ".config/starship.toml",
        ".config/nvim/lua/config/options.lua",
    ):
        a, b = expected.split(b"\n"), actual.split(b"\n")
        return len(a) == len(b) and all(
            x == y
            or (
                x.endswith((b" = true", b" = false"))
                and y
                == x.rsplit(b" ", 1)[0]
                + (b" false" if x.endswith(b" true") else b" true")
            )
            for x, y in zip(a, b)
        )
    return False


def extract(p, names, shared):
    files = inputs(p.ws.home)
    result = {}
    for name in names:
        path = s.safe(p.ws.home, name)
        if not path.is_file() or path.is_symlink() or (p.folder / name).is_symlink():
            raise ValueError(MANUAL)
        expected = (p.folder / name).read_bytes()
        actual = path.read_bytes()
        if name == VSCODE and not shared:
            patch = vscode_delta(p, expected, actual)
            result["vscode.json"] = (
                json.dumps(
                    merge(
                        project_settings(settings(p.local.vscode), history(p.ws)), patch
                    ),
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n"
            ).encode()
            continue
        source = source_name(p.ws, name)
        if shared and name == ".config/starship.toml":
            # Apply only verified Boolean edits to the original, never copy local colors.
            base = s.safe(p.ws.root, source)
            if (
                base.is_symlink()
                or not portable(name, expected, actual)
                or actual == expected
            ):
                raise ValueError(MANUAL)
            original = base.read_bytes().split(b"\n")
            lines = expected.split(b"\n")
            if len(original) != len(lines):
                raise ValueError(MANUAL)
            for index, line in enumerate(actual.split(b"\n")):
                if line != lines[index]:
                    if original[index] != lines[index]:
                        raise ValueError(MANUAL)
                    original[index] = line
            result[source] = b"\n".join(original)
            continue
        if (
            source == CATALOG
            or source.endswith(".tmpl")
            or (p.ws.root / source).read_bytes() != expected
        ):
            raise ValueError(MANUAL)
        if shared:
            if not portable(name, expected, actual) or expected == actual:
                raise ValueError(MANUAL)
            result[source] = actual
        else:
            if not actual.startswith(expected) or not expected.endswith(b"\n"):
                raise ValueError(MANUAL)
            addition = actual[len(expected) :].decode()
            if name in (
                ".zshrc",
                ".config/zsh/aliases.zsh",
                ".config/zsh/env.zsh",
                ".config/zsh/git-aliases.zsh",
            ):
                dest = "shell.zsh"
            elif name in GIT_CONFIGS and addition.lstrip().startswith("["):
                # Moving a relative include changes its meaning. Check both
                # Git sources before writing any personal file.
                probe = subprocess.run(
                    [
                        "git",
                        "config",
                        "--file",
                        "-",
                        "--no-includes",
                        "--get-regexp",
                        PROTECTED_GIT,
                    ],
                    input=addition.encode(),
                    env=git_environment(),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                if probe.returncode != 1:
                    raise ValueError(
                        "Review Git identity, excludes and includes manually before sync."
                    )
                dest = "git.config"
            else:
                raise ValueError(MANUAL)
            prior = result.get(dest, files[dest] or b"")
            block = addition.strip("\n").encode()
            if not block.strip() or b"\n" + block + b"\n" in b"\n" + prior + b"\n":
                raise ValueError(
                    "Possible duplicate. Review your personal file with zbs edit."
                )
            result[dest] = prior + (b"\n" if prior else b"") + addition.encode()
            print(f"~/{name} → ~/{DIRECTORY}/{dest}")
        if shared:
            print(f"~/{name} → {source}")
    if "vscode.json" in result:
        print(f"~/{VSCODE} → ~/{DIRECTORY}/vscode.json")
    return result


def apply(p, names):
    if not names:
        return
    check_git_config(p.ws, names)
    for name in names:
        difference(p.ws.home, p.folder, name, old="Mac", new="shared + personal")
    if not wizard.confirm("Apply the reviewed settings to this Mac?", "Apply"):
        return
    p.verify()
    before = {n: p.before[n] for n in names}
    home = p.ws.home
    ident = s.backup(home, before, "before sync")
    with recovery.guidance(home, ident):
        recovery.stage(
            home,
            ident,
            p.folder,
            {n: p.after[n] for n in names},
            s.last(home).get("origins", {}),
            applied={
                **recovery.applied_files(p.ws, s.last(home)),
                **{n: p.after[n] for n in names},
            },
        )
        p.verify_inputs()
        recovery.finish(home, p.ws.paths, "resume", initial=True)


def save(p, names, shared):
    result = extract(p, names, shared)
    home = p.ws.home
    root = p.ws.root if shared else home
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if not shared:
            (folder / DIRECTORY).mkdir(parents=True)
            for key, data in inputs(home).items():
                if data is not None:
                    (folder / DIRECTORY / key).write_bytes(data)
        paths = []
        for name, data in result.items():
            relative = name if shared else str(DIRECTORY / name)
            paths.append(relative)
            path = s.safe(folder, relative)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod((root / name).stat().st_mode & 0o777 if shared else 0o600)
            difference(
                root, folder, relative, old="current", new="proposed", private=shared
            )
        before = s.state(root, paths)
        desired = s.state(folder, paths)
        if not shared:
            Local.load(folder)
        if not wizard.confirm("Save these changes?", "Save"):
            return False
        p.verify()
        if s.state(folder, paths) != desired or s.state(root, paths) != before:
            raise ValueError("Files changed. Preview again.")
        if not shared:
            ensure_directory(home)
        for name in paths:
            recovery._write(root, folder, name, before[name], desired[name])
    print(
        "Saved. Review shared edits with git diff."
        if shared
        else "Saved locally. Apply to remove duplicate settings from managed files."
    )
    return True


def sync(ws, component=None):
    source_check(ws)
    with plan(ws) as p:
        if not p.changes:
            print("In sync.")
            return
        names = select_files(p, component)
        if not names:
            print("In sync.")
            return
        for name in names:
            difference(p.folder, ws.home, name)
        direction = wizard.action(
            "Choose direction",
            [
                ("apply", "Apply shared configuration to this Mac"),
                ("personal", "Save changes as personal overrides"),
                ("shared", "Update shared dotfiles"),
            ],
        )
        if direction == "apply":
            apply(p, names)
        elif save(p, names, direction == "shared") and direction == "personal":
            with plan(ws) as refreshed:
                # A saved editor change can match the render byte for byte.
                # Record that agreement even when there is no file to apply.
                if VSCODE in names and VSCODE not in refreshed.changes:
                    refreshed.verify()
                    previous = s.last(ws.home)
                    applied = recovery.applied_files(ws, previous)
                    applied[VSCODE] = refreshed.after[VSCODE]
                    s.atomic_json(
                        s.safe(ws.home, s.LAST), dict(previous, applied=applied)
                    )
                apply(refreshed, [n for n in names if n in refreshed.changes])


def editor():
    for value in (
        os.getenv("VISUAL"),
        os.getenv("EDITOR"),
        "nvim",
        "vim",
        "vi",
        "nano",
    ):
        args = shlex.split(value or "")
        if args and shutil.which(args[0]):
            return args
    raise ValueError("Set VISUAL or EDITOR to an installed editor.")


def refresh_exports(ws):
    """Keep the annotated Brewfile order. Generate only from the shared catalog."""
    names = [
        str((ws.manifest / n).relative_to(ws.root))
        for n in ("Brewfile", "extensions.txt")
    ]
    before = s.state(ws.root, [CATALOG, *names])
    if any(value is None or value.startswith("link ") for value in before.values()):
        raise ValueError("Expected regular catalog and export files.")
    remaining = Counter(line for *_, line in packages(ws, ws.components))
    brew = []
    for line in (ws.root / names[0]).read_text().splitlines():
        if not line or line.startswith("#"):
            brew.append(line)
        elif remaining[line]:
            brew.append(line)
            remaining[line] -= 1
    brew.extend(remaining.elements())
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        changes = {}
        for name, lines in zip(names, (brew, extensions(ws, ws.components))):
            file = folder / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("".join(line + "\n" for line in lines))
            file.chmod((ws.root / name).stat().st_mode & 0o777)
            if before[name] != s.fingerprint(file):
                difference(
                    ws.root,
                    folder,
                    name,
                    old="shared lists",
                    new="catalog",
                    private=True,
                )
                changes[name] = s.fingerprint(file)
        if changes and not wizard.confirm(
            "Refresh these shared lists from the edited catalog?", "Refresh"
        ):
            print(
                "The catalog edit remains in the source. Review the shared lists before installation."
            )
            return False
        if s.state(ws.root, before) != before:
            raise ValueError("Source changed. Preview again.")
        for name, value in changes.items():
            recovery._write(ws.root, folder, name, before[name], value)
    check_exports(ws)
    return True


def edit(ws, component=None):
    source_check(ws)
    # Let users repair an invalid override before parsing or rendering it.
    selection = selected(ws)
    mapping = owners(ws, selection)
    before = s.state(ws.home, [*mapping, s.PROFILE])
    local = inputs(ws.home)
    groups = {}
    for name, owner in mapping.items():
        key = {
            ".config/starship.toml": "starship",
            ".config/atuin/config.toml": "atuin",
            ".config/zbs/Brewfile": "packages",
            ".config/zbs/extensions.txt": "extensions",
        }.get(name, owner)
        if key == "extensions" and "vscode" not in selection:
            continue
        groups.setdefault(key, []).append(name)
    if not component:
        component = choose(
            "Edit configuration", [(g, LABELS.get(g, g.title())) for g in groups]
        )
    if component not in groups:
        raise ValueError("Choose a selected configuration.")
    options = [("shared", "Shared configuration")]
    if component in PERSONAL:
        options.insert(0, ("personal", "Personal settings"))
    personal = wizard.action("Edit configuration", options) == "personal"
    names = groups[component]
    if personal:
        name = str(DIRECTORY / PERSONAL[component])
        root = ws.home
    else:
        target = choose("Shared file", [(str(i), n) for i, n in enumerate(names, 1)])
        names = [names[int(target) - 1]]
        name = source_name(ws, names[0])
        root = ws.root
    path = s.safe(root, name)
    if path.is_symlink():
        raise ValueError(MANUAL)
    previous = s.fingerprint(path)
    command = editor()
    if personal and not previous:
        ensure_directory(ws.home)
    print(f"Editing {path}", flush=True)
    mask = os.umask(0o077) if personal else None
    try:
        run(*command, path)
    finally:
        if mask is not None:
            os.umask(mask)
    if previous == s.fingerprint(path):
        return
    if component in ("packages", "extensions"):
        edited = Workspace(ws.root, ws.home)
        if name == CATALOG and not refresh_exports(edited):
            return
        Local.load(ws.home)
        if wizard.confirm(
            "Review the installation plan before deciding whether to apply?",
            "Review",
        ):
            require_installation_host()
            install(edited, selected(edited), True, False)
        return
    if personal and component != "vscode":
        Local.load(ws.home)
        print(
            "Open a new terminal tab."
            if component == "shell"
            else "Git reads these settings on its next run."
        )
        return
    if not personal and inputs(ws.home) != local:
        raise ValueError("Local configuration changed. Preview again.")
    if s.state(ws.home, before) != before:
        raise ValueError("Targets changed. Preview again.")
    with plan(Workspace(ws.root, ws.home)) as fresh:
        apply(fresh, [n for n in names if n in fresh.changes])
