"""User-owned inputs. Also invoked by the chezmoi settings template in isolation."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from contextlib import ExitStack, contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path

if __name__ == "__main__":
    # Isolated chezmoi helper. Only import the trusted checkout's package.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from zbs import palette
else:
    from . import palette

DIRECTORY = Path(".config/zbs/local")
FILES = (
    "vscode.json",
    "git.config",
    "shell.zsh",
    "packages.txt",
    "extensions.txt",
    "theme.json",
)


@contextmanager
def open_directory(home: Path, *, create=False):
    """Keep each lookup anchored to the checked parent, including during mkdir."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    with ExitStack() as stack:
        parent = os.open(home, flags)
        stack.callback(os.close, parent)
        for part in DIRECTORY.parts:
            if create:
                with suppress(FileExistsError):
                    os.mkdir(part, 0o755 if part == ".config" else 0o700, dir_fd=parent)
            parent = os.open(part, flags, dir_fd=parent)
            stack.callback(os.close, parent)
        yield parent


def ensure_directory(home: Path) -> Path:
    with open_directory(home, create=True):
        return home / DIRECTORY


def read(parent: int, name: str) -> bytes | None:
    try:
        mode = os.stat(name, dir_fd=parent, follow_symlinks=False).st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        raise ValueError(f"Expected a regular file without symbolic links: {name}")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(name, flags, dir_fd=parent), "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError(f"Expected a regular file: {name}")
        return stream.read()


def inputs(home: Path, names=FILES) -> dict[str, bytes | None]:
    with ExitStack() as stack:
        try:
            parent = stack.enter_context(open_directory(home))
        except FileNotFoundError:
            return dict.fromkeys(names)
        return {name: read(parent, name) for name in names}


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def settings(data: bytes | None) -> dict:
    if data is None:
        return {}
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
        if not isinstance(obj, dict):
            raise ValueError
        # Reject non-finite numbers and unpaired Unicode surrogates.
        json.dumps(obj, allow_nan=False, ensure_ascii=False).encode("utf-8")
        return obj
    except (ValueError, RecursionError):
        raise ValueError(
            "Invalid vscode.json. Use a UTF-8 JSON object with unique keys."
        ) from None


def merge(base, overrides):
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            merge(base[key], value)
        else:
            base[key] = value
    return base


def digest(data):
    return "absent" if data is None else hashlib.sha256(data).hexdigest()


def fingerprints(files):
    # Keep journals created before theme support resumable when no palette is set.
    names = FILES if files["theme.json"] is not None else FILES[:-1]
    return tuple(digest(files[name]) for name in names)


def project_settings(overrides, steps):
    """Translate old literal keys into the new object structure in memory only."""
    for step in steps:
        moves = step.get("vscode", {})
        if not isinstance(moves, dict):
            raise ValueError("Invalid settings migration.")
        for key, path in moves.items():
            if (
                not key
                or not isinstance(path, list)
                or not path
                or not all(isinstance(item, str) and item for item in path)
                or path[0] == key
            ):
                raise ValueError("Invalid VS Code key migration.")
            if key not in overrides:
                continue
            target = overrides
            for segment in path[:-1]:
                target = target.setdefault(segment, {})
                if not isinstance(target, dict):
                    raise ValueError(
                        "A personal setting blocks migration. Review vscode.json."
                    )
            if path[-1] in target:
                raise ValueError("Conflicting personal keys. Review vscode.json.")
            target[path[-1]] = overrides.pop(key)
    return overrides


def theme_settings(data):
    try:
        return palette.validate(settings(data))
    except ValueError:
        raise ValueError(
            "Invalid theme.json. Check palette names and application keys."
        ) from None


def render_settings(home, shared):
    data = inputs(home, ("vscode.json",))["vscode.json"]
    expected = os.getenv("ZBS_EXPECTED_VSCODE")
    if expected and digest(data) != expected:
        raise ValueError("Local settings changed. Preview again.")
    overrides = settings(data)
    if not overrides:
        return shared
    # This file also runs as an isolated script from the trusted chezmoi source.
    history = Path(__file__).resolve().parents[2] / "scripts/migrations.json"
    if history.is_file():
        steps = json.loads(history.read_text(), object_pairs_hook=unique)["steps"]
        project_settings(overrides, steps)
    return (
        json.dumps(merge(json.loads(shared), overrides), indent=2, ensure_ascii=False)
        + "\n"
    )


def entries(name, data, pattern):
    for number, line in enumerate(data.splitlines(), 1):
        value = re.sub(r"(?:^|[ \t])#.*", "", line).strip(" \t")
        if not value:
            continue
        match = re.fullmatch(pattern, value, flags=re.ASCII)
        if not match:
            raise ValueError(f"Invalid declaration in {name} on line {number}.")
        yield match.groups()


def syntax(name, data, command):
    result = subprocess.run(
        command,
        input=data,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode:
        raise ValueError(f"Invalid syntax in {name}.")


@dataclass(frozen=True, repr=False)
class Local:
    fingerprints: tuple[str, ...]
    vscode: bytes | None
    packages: tuple[tuple[str, str], ...]
    extensions: tuple[str, ...]
    theme: bytes | None

    @classmethod
    def load(cls, home):
        return cls.parse(inputs(home))

    @classmethod
    def parse(cls, files):
        texts = {}
        for name, data in files.items():
            if data is None:
                continue
            try:
                texts[name] = data.decode("utf-8")
                if b"\0" in data:
                    raise ValueError
            except ValueError:
                raise ValueError(f"Expected UTF-8 text in {name}.") from None
        settings(files["vscode.json"])
        theme_settings(files["theme.json"])
        if "git.config" in texts:
            syntax(
                "git.config",
                files["git.config"],
                ["git", "config", "--no-includes", "--file", "-", "--list"],
            )
        if "shell.zsh" in texts:
            syntax("shell.zsh", files["shell.zsh"], ["zsh", "-dfn"])
        packages = entries(
            "packages.txt",
            texts.get("packages.txt", ""),
            r"(brew|cask)[ \t]+([a-z0-9][a-z0-9@+_.-]*)",
        )
        extensions = entries(
            "extensions.txt",
            texts.get("extensions.txt", ""),
            r"([A-Za-z0-9][A-Za-z0-9_-]*\.[A-Za-z0-9][A-Za-z0-9_-]*)",
        )
        return cls(
            fingerprints(files),
            files["vscode.json"],
            tuple(dict.fromkeys((kind, name) for kind, name in packages)),
            tuple(dict.fromkeys(ext.lower() for (ext,) in extensions)),
            files["theme.json"],
        )

    def verify(self, home):
        try:
            current = fingerprints(inputs(home))
        except (ValueError, OSError):
            current = ()
        if current != self.fingerprints:
            raise ValueError(
                "Local configuration changed after preview. Preview again."
            )


if __name__ == "__main__":
    try:
        home = Path(sys.argv[1])
        app = sys.argv[3] if len(sys.argv) > 3 else "vscode"
        theme = inputs(home, ("theme.json",))["theme.json"]
        if os.getenv("ZBS_EXPECTED_THEME", digest(theme)) != digest(theme):
            raise ValueError("Theme changed after preview.")
        shared = palette.render(
            app, theme_settings(theme).get(app, "mocha"), sys.argv[2]
        )
        rendered = render_settings(home, shared) if app == "vscode" else shared
        sys.stdout.buffer.write(rendered.encode("utf-8"))
    except (OSError, ValueError, RecursionError, AttributeError, KeyError, TypeError):
        sys.exit(
            "Cannot render settings. Check theme.json and vscode.json in ~/.config/zbs/local."
        )
