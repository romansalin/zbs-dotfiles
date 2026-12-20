"""Resolve the dotfiles source separately from the installed Python package."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path


def output(*args, **kwargs) -> str:
    kwargs.setdefault("env", git_environment())
    return subprocess.check_output(args, text=True, **kwargs).strip()


def run(*args, **kwargs) -> None:
    kwargs.setdefault("env", git_environment())
    subprocess.run(args, check=True, **kwargs)


def restricted_host():
    """Known constrained hosts can return default values for protected services."""
    return bool(os.getenv("CODEX_SANDBOX") or os.getenv("APP_SANDBOX_CONTAINER_ID"))


def git_environment(**overrides):
    """Drop repository overrides inherited from hooks, retaining transport settings."""
    local = {
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_IMPLICIT_WORK_TREE",
        "GIT_GRAFT_FILE",
        "GIT_NO_REPLACE_OBJECTS",
        "GIT_REPLACE_REF_BASE",
        "GIT_PREFIX",
        "GIT_SHALLOW_FILE",
        "GIT_NAMESPACE",
        "GIT_CONFIG",
        "GIT_CONFIG_COUNT",
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_GLOBAL",
        "GIT_CONFIG_SYSTEM",
        "GIT_QUARANTINE_PATH",
        "GIT_EXEC_PATH",
        "GIT_ATTR_SOURCE",
        "GIT_EXTERNAL_DIFF",
        "GIT_DIFF_OPTS",
        "GIT_REDIRECT_STDERR",
        "GIT_REDIRECT_STDOUT",
    }
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in local
        and not key.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_", "GIT_TRACE"))
    }
    return {**env, **overrides}


@dataclass(frozen=True)
class Workspace:
    root: Path
    home: Path

    def require_repository(self):
        if (
            Path(
                output(
                    "git",
                    "-C",
                    self.root,
                    "rev-parse",
                    "--show-toplevel",
                    stderr=subprocess.DEVNULL,
                )
            ).resolve()
            != self.root
        ):
            raise ValueError(
                "The zbs source must be the root of its own Git repository."
            )

    @classmethod
    def locate(cls, source: Path | None = None) -> Workspace:
        if source is None:
            checkout = Path(__file__).resolve().parents[2]
            if (checkout / "scripts/components.json").is_file():
                source = checkout
            else:
                source = Path(output("chezmoi", "source-path"))
        try:
            root = source.expanduser().resolve()
            home = Path.home().resolve()
        except RuntimeError as exc:
            # Path.resolve raises RuntimeError for symlink loops on older Python.
            raise ValueError("Cannot resolve the checkout or home directory.") from exc
        for name in (
            "scripts/managed.txt",
            "scripts/components.json",
            ".chezmoiignore",
        ):
            if not (root / name).is_file():
                raise ValueError(f"No zbs source at {root}. Specify --source PATH.")
        return cls(root, home)

    @property
    def manifest(self) -> Path:
        return self.root / "dot_config/private_zbs"

    @cached_property
    def components(self) -> dict:
        return json.loads((self.root / "scripts/components.json").read_text())

    @cached_property
    def paths(self) -> list[str]:
        return (self.root / "scripts/managed.txt").read_text().splitlines()
