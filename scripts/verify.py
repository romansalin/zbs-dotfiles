"""Check portable settings and repository links without loading user credentials."""

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

home = Path(sys.argv[1])
for path in home.rglob("*.json"):
    json.loads(path.read_text())

ids = (home / ".config/mac-setup/extensions.txt").read_text().splitlines()
assert ids == sorted(set(ids)) and ids
for ext in ids:
    assert re.fullmatch(r"[a-z0-9_-]+\.[a-z0-9_-]+", ext), ext
settings = json.loads(
    (home / "Library/Application Support/Code/User/settings.json").read_text()
)
for key, section in settings.items():
    if key.startswith("[") and "editor.defaultFormatter" in section:
        assert section["editor.defaultFormatter"].lower() in ids
for path in [*Path(".").glob("README*.md"), *Path("docs").rglob("*.md")]:
    for link in re.findall(r"\]\(([^)]+)\)", path.read_text()):
        if not link.startswith(("https://", "http://", "#")):
            assert (path.parent / unquote(link.split("#")[0])).is_file(), (path, link)
finder = Path("docs/keys.html").read_text()
for command in (
    "zbs doctor",
    "zbs audit",
    "zbs keys",
    "zbs audit --secrets",
    "zbs audit --json",
    "zbs plan",
    "zbs backups",
    "zbs backups --verify",
    "zbs restore",
    "zbs recover",
    "zbs undo",
    "zbs update",
):
    assert f"\n{command}|" in finder, command
for path in Path("scripts/managed.txt").read_text().splitlines():
    src = home / path
    if path == ".claude/skills/mac-dotfiles":
        assert src.is_symlink() and src.samefile(home / ".agents/skills/mac-dotfiles")
        continue
    assert src.is_file() and not src.is_symlink()
    assert not re.search(r"/Users/[\w.-]+/", src.read_text()), path
print(f"OK · JSON, {len(ids)} VS Code extensions, formatters and Markdown links")
