"""Opt-in imports. Retain existing overrides and never evaluate incoming values."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .components import extensions, packages
from .configuration import VSCODE
from .local import DIRECTORY, Local, inputs, project_settings, settings
from .migrations import history
from .snapshots import safe
from .sync import setting_equal

# Match complete paths. In particular, never accept arbitrary editor.* objects,
# commands, executable paths, terminal profiles or workspace trust settings.
BOOL = {
    "editor.fontLigatures",
    "editor.formatOnSave",
    "editor.formatOnPaste",
    "editor.formatOnType",
    "editor.insertSpaces",
    "editor.detectIndentation",
    "editor.minimap.enabled",
    "editor.smoothScrolling",
    "editor.inlineSuggest.enabled",
    "editor.bracketPairColorization.enabled",
    "breadcrumbs.enabled",
    "explorer.compactFolders",
    "window.commandCenter",
    "workbench.statusBar.visible",
    "editor.stickyScroll.enabled",
    "editor.parameterHints.enabled",
}
NUMBER = {
    "editor.fontSize",
    "editor.lineHeight",
    "editor.tabSize",
    "terminal.integrated.fontSize",
    "workbench.tree.indent",
    "window.zoomLevel",
}
CHOICE = {
    "editor.wordWrap": ("off", "on", "wordWrapColumn", "bounded"),
    "editor.lineNumbers": ("on", "off", "relative", "interval"),
    "editor.inlayHints.enabled": ("on", "off", "offUnlessPressed", "onUnlessPressed"),
    "editor.renderWhitespace": ("none", "boundary", "selection", "trailing", "all"),
    "editor.cursorBlinking": ("blink", "smooth", "phase", "expand", "solid"),
    "workbench.sideBar.location": ("left", "right"),
    "python.analysis.typeCheckingMode": ("off", "basic", "standard", "strict"),
}
LANGUAGE = re.compile(r"(?:\[[a-zA-Z0-9_+.-]{1,40}\]){1,8}")


def compatible(path, value):
    if LANGUAGE.fullmatch(path[0]):
        path = path[1:]
    if len(path) == 2:
        parent, child = path
        if parent == "workbench.colorCustomizations":
            return bool(
                re.fullmatch(r"[a-zA-Z][\w.]{0,64}", child, re.ASCII)
                and isinstance(value, str)
                and re.fullmatch(r"#[a-fA-F0-9]{3,8}", value)
            )
        return (
            parent == "editor.quickSuggestions"
            and child in ("other", "comments", "strings")
            and (type(value) is bool or value in ("on", "inline", "off"))
        )
    if len(path) != 1:
        return False
    key = path[0]
    if key in BOOL:
        return type(value) is bool
    if key in NUMBER:
        return (
            type(value) in (int, float)
            and (-5 if key == "window.zoomLevel" else 0) <= value <= 200
        )
    if key in CHOICE:
        return value in CHOICE[key]
    if key in (
        "editor.fontFamily",
        "terminal.integrated.fontFamily",
        "workbench.colorTheme",
        "workbench.iconTheme",
    ):
        return isinstance(value, str) and bool(
            re.fullmatch(r"""[\w .,'"+()-]{1,160}""", value)
        )
    return False


def jsonc(data):
    """Replace comments with whitespace. Preserve strings and reject incomplete tokens."""
    text = data.decode("utf-8-sig")
    decoder = json.JSONDecoder()
    result = []
    i = 0
    while i < len(text):
        if text[i] == '"':
            _, end = decoder.raw_decode(text, i)
            result.append(text[i:end])
            i = end
        elif text.startswith("//", i):
            result.append(" ")
            i += 2
            while i < len(text) and text[i] not in "\n\r":
                i += 1
        elif text.startswith("/*", i):
            result.append(" ")
            i = text.index("*/", i + 2) + 2
        else:
            if text[i] in "]}":
                j = len(result) - 1
                while j >= 0 and result[j].isspace():
                    j -= 1
                if j >= 0 and result[j] == ",":
                    prev = j - 1
                    while prev >= 0 and result[prev].isspace():
                        prev -= 1
                    if prev < 0 or result[prev] in ("[", "{", ","):
                        raise ValueError("Unexpected comma")
                    result[j] = ""
            result.append(text[i])
            i += 1
    return settings("".join(result).encode())


def differences(live, shared, local, path=()):
    for key, value in live.items():
        current = (*path, key)
        if isinstance(value, dict) and len(current) < 3:
            base, override = shared.get(key, {}), local.get(key, {})
            if isinstance(base, dict) and isinstance(override, dict):
                yield from differences(value, base, override, current)
        elif (
            key not in local
            and compatible(current, value)
            and not setting_equal(shared.get(key), value)
        ):
            yield current, value


@dataclass(frozen=True, repr=False)
class Options:
    settings: tuple
    extensions: tuple[str, ...]
    packages: tuple[str, ...]
    manual: bool = False

    @property
    def labels(self):
        return [
            *("Setting · " + " / ".join(path) for path, _ in self.settings),
            *("Extension · " + ext for ext in self.extensions),
            *self.packages,
        ]

    def select(self, home, local, chosen):
        local.verify(home)
        files = inputs(home)
        values = settings(local.vscode)
        count = 0
        for (path, value), label in zip(self.settings, self.labels):
            if label in chosen:
                target = values
                for key in path[:-1]:
                    target = target.setdefault(key, {})
                target[path[-1]] = value
                count += 1
        writes = {}
        if count:
            writes["vscode.json"] = (
                json.dumps(values, ensure_ascii=False, indent=2) + "\n"
            ).encode()
        counts = [count]
        for name, items, prefix in (
            ("extensions.txt", self.extensions, "Extension · "),
            ("packages.txt", self.packages, ""),
        ):
            added = [item for item in items if prefix + item in chosen]
            counts.append(len(added))
            if added:
                old = files[name] or b""
                if old and not old.endswith(b"\n"):
                    old += b"\n"
                writes[name] = old + ("\n".join(added) + "\n").encode()
        local.verify(home)
        return Changes(
            local,
            Local.parse({**files, **writes}),
            tuple(writes.items()),
            tuple(counts),
            tuple(label for label in self.labels if label in chosen),
        )


@dataclass(frozen=True, repr=False)
class Changes:
    original: Local
    desired: Local
    writes: tuple[tuple[str, bytes], ...]
    counts: tuple[int, ...]
    labels: tuple[str, ...]

    @property
    def paths(self):
        return [str(DIRECTORY / name) for name, _ in self.writes]

    def stage(self, folder: Path):
        for name, data in self.writes:
            path = folder / DIRECTORY / name
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            path.write_bytes(data)
            path.chmod(0o600)


def options(plan, inventory):
    ws, groups, local = plan.ws, plan.groups, plan.local
    extra = set()
    settings_list = ()
    manual = False
    if "vscode" in groups:
        extra = inventory.extensions.difference(
            extensions(ws, groups), local.extensions
        )
        if plan.before[VSCODE] is not None:
            path = safe(ws.home, VSCODE)
            if path.is_symlink():
                raise ValueError("Keep the VS Code link. Omit VS Code.")
            shared = settings((plan.folder / VSCODE).read_bytes())
            overrides = project_settings(settings(local.vscode), history(ws))
            try:
                if path.stat().st_size > 2**20:
                    raise ValueError
                settings_list = tuple(
                    differences(jsonc(path.read_bytes()), shared, overrides)
                )
            except (ValueError, RecursionError):
                manual = True
    known = {(kind, name.split("/")[-1]) for kind, name, *_ in packages(ws, groups)}
    known.update(local.packages)
    extra_packages = tuple(
        f"{kind} {name}"
        for kind, names in (("brew", inventory.requested), ("cask", inventory.casks))
        for name in sorted(names)
        if (kind, name) not in known
    )
    plan.verify_inputs()
    return Options(settings_list, tuple(sorted(extra)), extra_packages, manual)
