"""Resolve a single Atuin profile and stream read-only, bounded history rows."""

from __future__ import annotations

import os
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    tomllib = None

DAY = 86_400_000_000_000
# Atuin 18.29 uses the recorded kind first, then legacy agent names.
AGENTS = (
    "claude-code",
    "codex",
    "copilot",
    "opencode",
    "pi",
    "hermes",
    "amp",
    "antigravity",
    "grok",
    "kiro",
    "omp",
    "vibe",
)


class ProfileError(Exception):
    """The active history cannot be resolved safely."""


class SchemaError(Exception):
    """The history schema does not support this report."""


class HistoryChanged(Exception):
    """A writer appeared while opening a closed database."""


def _path(value, home, *, relative_to=None):
    """Resolve Atuin paths without invoking a shell or guessing missing variables."""
    if not isinstance(value, str) or not value or "\0" in value:
        raise ProfileError
    # Only TOML paths support expansion. Never guess an environment root.
    if relative_to is None and not Path(value).is_absolute():
        raise ProfileError
    if relative_to is not None:

        def expand(match):
            key = match[1] or match[2]
            replacement = str(home) if key == "HOME" else os.getenv(key)
            if not replacement:
                raise ProfileError
            return replacement

        value = re.sub(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))", expand, value)
    if "$" in value or value.startswith(("sqlite:", "file:", ":memory:")):
        raise ProfileError
    if value.startswith("~/"):
        return home / value[2:].lstrip("/")
    path = Path(value)
    if path.is_absolute():
        return path
    if relative_to is None or value.startswith("~"):
        raise ProfileError
    return relative_to / path


def _config_path(home: Path, base: Path) -> Path:
    directory = os.getenv("ATUIN_CONFIG_DIR")
    if directory:
        return _path(directory, home) / "config.toml"
    config = base / "config.toml"
    if not os.getenv("ATUIN_HOME") and not config.exists():
        legacy = os.getenv("XDG_CONFIG_HOME") or str(home / ".config")
        old = _path(legacy, home) / "atuin/config.toml"
        if old.exists():
            return old
    return config


def _config(config: Path):
    if not config.exists():
        return {}
    if not config.is_file() or config.stat().st_size > 1024 * 1024:
        raise ProfileError
    try:
        text = config.read_text(encoding="utf-8")
        if tomllib is not None:
            return tomllib.loads(text)
        # Do not approximate TOML path parsing on older Python versions.
        # Quoted array elements are values, not configuration keys.
        if re.search(
            r"""(?m)^[ \t]*(?:db_path|data_dir|"[^\n]*"|'[^\n]*')[ \t]*=""",
            text,
        ):
            raise ProfileError
    except (OSError, ValueError) as exc:
        raise ProfileError from exc
    return {}


def database(home: Path) -> Path:
    """Never fall through to another profile if the selected one is empty."""
    override = os.getenv("ZBS_ATUIN_DB")
    if override:
        return _path(override, home)
    root = os.getenv("ATUIN_HOME")
    base = _path(root, home) if root else home / ".atuin"
    file = _config_path(home, base)
    db = os.getenv("ATUIN_DB_PATH")
    if db:
        return _path(db, home)
    config = _config(file)
    db = config.get("db_path", "")
    if db != "":
        return _path(db, home, relative_to=file.parent)
    directory = os.getenv("ATUIN_DATA_DIR")
    if directory:
        return _path(directory, home) / "history.db"
    directory = config.get("data_dir", "")
    if directory != "":
        return _path(directory, home, relative_to=file.parent) / "history.db"
    modern = base / "data"
    if root or modern.exists():
        return modern / "history.db"
    legacy = os.getenv("XDG_DATA_HOME") or str(home / ".local/share")
    return _path(legacy, home) / "atuin/history.db"


def _author_filter(columns):
    fallback = "1"
    if "author" in columns:
        names = ",".join("?" for _ in AGENTS)
        fallback = f"coalesce(author,'') NOT IN ({names})"
        if "hostname" in columns:
            # Atuin may populate author with the username from host:user.
            username = "substr(hostname, instr(hostname, ':') + 1)"
            host = "substr(hostname, 1, instr(hostname, ':') - 1)"
            fallback = (
                f"({fallback} OR author = CASE WHEN {username} = 'unknown-user' "
                f"THEN {host} ELSE {username} END)"
            )
    if "author_kind" in columns:
        fallback = f"CASE author_kind WHEN 1 THEN 1 WHEN 2 THEN 0 ELSE {fallback} END"
    return fallback, AGENTS if "author" in columns else ()


def _closed_wal(path):
    """A checkpointed WAL database can lack both auxiliary files on macOS."""
    info = path.stat()
    if any(Path(str(path) + ext).exists() for ext in ("-wal", "-shm", "-journal")):
        return None
    with path.open("rb") as header:
        if header.read(20)[18:20] != b"\x02\x02":
            return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def read(path: Path, days: int, now: int, aggregate):
    """Return aggregates only after verifying the snapshot is still valid."""
    if not path.is_file() or path.is_symlink():
        raise FileNotFoundError
    closed = _closed_wal(path)
    uri = path.as_uri() + "?mode=ro"
    if closed:
        # Apple SQLite cannot open an inactive WAL read-only without sidecars.
        uri += "&immutable=1"
    with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("BEGIN")
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='history'"
        ).fetchone():
            raise SchemaError
        columns = {row[1] for row in db.execute("PRAGMA table_info(history)")}
        if not {"timestamp", "command", "exit", "session", "deleted_at"} <= columns:
            raise SchemaError
        human, names = _author_filter(columns)
        filtering = (
            "kind_and_name"
            if {"author_kind", "author"} <= columns
            else (
                "name_only"
                if "author" in columns
                else "kind_only"
                if "author_kind" in columns
                else "unavailable"
            )
        )
        duration = "NULL"
        if "duration" in columns:
            duration = "CASE WHEN typeof(duration) = 'integer' AND duration >= 0 THEN duration END"
        query = f"""
            SELECT timestamp,
                   CASE WHEN length(CAST(session AS BLOB)) BETWEEN 1 AND 128
                        THEN CAST(session AS BLOB) END,
                   CASE WHEN deleted_at IS NULL AND exit = 0 AND ({human})
                             AND typeof(command) = 'text'
                             AND length(CAST(command AS BLOB)) BETWEEN 1 AND 4096
                        THEN CAST(command AS BLOB) END, {duration}
            FROM history
            WHERE typeof(timestamp) = 'integer' AND timestamp BETWEEN ? AND ?
            ORDER BY timestamp, rowid
        """
        result = aggregate(db.execute(query, (*names, now - days * DAY, now)))
    if closed and _closed_wal(path) != closed:
        raise HistoryChanged
    return result, filtering
