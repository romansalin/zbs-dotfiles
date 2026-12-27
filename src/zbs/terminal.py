"""Small, dependency-free terminal styles for interactive previews."""

import os
import shutil
import sys
import textwrap

ACCENTS = {
    "mauve": "203;166;247",
    "teal": "148;226;213",
    "green": "166;227;161",
    "peach": "250;179;135",
    "red": "243;139;168",
}


def printable(text: str) -> str:
    return "".join(c if c.isprintable() else "?" for c in text)


def paint(text: str, color: str) -> str:
    if (
        not sys.stdout.isatty()
        or "NO_COLOR" in os.environ
        or os.getenv("TERM") == "dumb"
    ):
        return text
    return f"\033[38;2;{ACCENTS[color]}m{text}\033[0m"


def title(text: str) -> None:
    print(f"\n  {paint('~ zbs', 'mauve')}  /  {text}")


def section(text: str) -> None:
    print("\n  " + paint(text, "teal"))


def row(name: str, value: str, mark: str = "·", color: str = "teal") -> None:
    width = min(96, shutil.get_terminal_size().columns)
    label = f"  {paint(mark, color)} {name:<20}  "
    if width < 52:
        print(label.rstrip())
        label = "    "
    indent = len(label) if width < 52 else 26
    lines = textwrap.wrap(
        value,
        width=max(18, width - indent),
        break_long_words=False,
        break_on_hyphens=False,
    )
    if lines:
        print(label + ("\n" + " " * indent).join(lines))


def count(name: str, new: int, present: int) -> None:
    row(
        name,
        f"{new} new · {present} installed",
        "+" if new else "✓",
        "peach" if new else "green",
    )


def configure(home):
    from . import palette
    from .local import inputs, theme_settings

    try:
        data = inputs(home, ("theme.json",))["theme.json"]
        choice = theme_settings(data).get("zbs", "mocha")
    except (OSError, ValueError):
        choice = "mocha"
    colors = palette.colors(choice)
    for role in ACCENTS:
        ACCENTS[role] = palette.rgb(colors[role])
    global highlight_colors
    highlight_colors = (
        ("54;50;76", "232;234;255")
        if choice == "mocha"
        else (palette.rgb(colors["surface0"]), palette.rgb(colors["text"]))
    )


highlight_colors = ("54;50;76", "232;234;255")
