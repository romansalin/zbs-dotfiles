"""Keyboard interface for terminals. No GUI or package manager required."""

from __future__ import annotations

import os
import select
import shutil
import sys
import termios
import tty
from contextlib import contextmanager
from dataclasses import dataclass

from . import terminal
from .terminal import paint


def interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty() and os.getenv("TERM") != "dumb"


@contextmanager
def keyboard(fullscreen=False):
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd, termios.TCSAFLUSH)
        sys.stdout.write(("\033[?1049h" if fullscreen else "") + "\033[?25l")
        yield fd
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        sys.stdout.write("\033[?25h" + ("\033[?1049l" if fullscreen else ""))
        sys.stdout.flush()


def key(fd: int) -> str:
    if not select.select([fd], [], [], 0.3)[0]:
        return "resize"
    char = os.read(fd, 1)
    if not char:
        return "cancel"
    if char == b"\x1b":
        if not select.select([fd], [], [], 0.08)[0]:
            return "cancel"
        if os.read(fd, 1) in (b"[", b"O") and select.select([fd], [], [], 0.08)[0]:
            return {b"A": "up", b"B": "down", b"C": "right", b"D": "left"}.get(
                os.read(fd, 1), ""
            )
        return ""
    if char in (b"\n", b"\r"):
        return "enter"
    return char.decode("ascii", errors="ignore").lower()


def highlight(text: str) -> str:
    if "NO_COLOR" in os.environ or not sys.stdout.isatty():
        return text
    bg, fg = terminal.highlight_colors
    return f"\033[48;2;{bg};38;2;{fg};1m{text}\033[0m"


@dataclass
class Menu:
    names: list[str]
    enabled: set[str]
    cursor: int = 1

    def move(self, event: str) -> None:
        if event in ("down", "j"):
            self.cursor = (self.cursor + 1) % len(self.names)
        elif event in ("up", "k"):
            self.cursor = (self.cursor - 1) % len(self.names)
        elif event == "a":
            self.enabled = set(self.names)
        elif event == "m":
            self.enabled = {"shell"}.intersection(self.names)
        elif event == " " and self.names[self.cursor] != "shell":
            self.enabled.symmetric_difference_update([self.names[self.cursor]])


def screen(
    menu: Menu,
    components: dict,
    size: os.terminal_size,
    *,
    files=False,
    heading=None,
    instructions=None,
) -> str:
    width = min(size.columns - 4, 82)
    if width < 44 or size.lines < 14:
        return "  Enlarge the terminal or press Esc."
    bar = paint("─" * width, "mauve")
    tags = f"{len(menu.enabled)} / {len(menu.names)} selected"
    title = "~ zbs  /  Select files" if files else "~ zbs  /  Choose components"
    if heading:
        title = "~ zbs  /  " + heading
        if len(title) + len(tags) >= width:
            tags = ""
    lines = [
        paint(title, "mauve")
        + " " * (width - len(tags) - len(title))
        + paint(tags, "teal"),
        bar,
    ]
    if instructions:
        lines.extend(instructions)
    elif size.lines >= 22:
        lines += [
            "",
            "Select the files to sync."
            if files
            else "Start with the shell. Add the tools you use.",
            "",
        ]
    if heading:
        name = menu.names[menu.cursor]
        if len(name) + 6 > width:
            # Keep a long preference distinguishable even on a narrow screen.
            room = max(1, size.lines - len(lines) - 7)
            chunks = [name[i : i + width] for i in range(0, len(name), width)]
            lines.extend(chunks[-room:])
    visible = max(1, size.lines - len(lines) - 6)
    start = max(0, min(menu.cursor - visible // 2, len(menu.names) - visible))
    for i, name in enumerate(menu.names[start : start + visible], start):
        focus = i == menu.cursor
        label = components[name]["label"]
        prefix = ("❯ " if focus else "  ") + (
            "[✓] " if name in menu.enabled else "[ ] "
        )
        line = f"{prefix}{name:<10} {label}"
        line = line[: width - 1] + "…" if len(line) > width else line.ljust(width)
        lines.append(
            highlight(line)
            if focus
            else paint(line, "green")
            if name in menu.enabled
            else line
        )
    lines += [
        bar,
        "↑↓ Move   Space Toggle   A All   M Minimal",
        paint(
            "Enter Continue   ← Back   Esc Cancel"
            if heading
            else "Enter Preview   Esc Cancel",
            "teal",
        ),
    ]
    return "\n".join("  " + line for line in lines)


class Back(Exception):
    """Return to the preceding step without losing the selection."""


def checklist(title, menu, labels, instructions):
    items = {name: {"label": labels.get(name, "")} for name in menu.names}

    def move(event):
        if event in ("left", "h"):
            raise Back
        menu.move(event)

    _navigate(
        lambda size: screen(
            menu, items, size, heading=title, instructions=instructions
        ),
        move,
        48,
        14,
    )


def _navigate(render, move, min_columns, min_lines):
    """Redraw on selection or resize. Never accept a hidden choice."""
    with keyboard(fullscreen=True) as fd:
        last = ""
        while True:
            size = shutil.get_terminal_size()
            small = size.columns < min_columns or size.lines < min_lines
            display = "  Enlarge the terminal or press Esc." if small else render(size)
            if last != display:
                sys.stdout.write("\033[H\033[2J" + display)
                sys.stdout.flush()
                last = display
            event = key(fd)
            if event in ("q", "cancel"):
                raise Cancelled
            if small:
                continue
            if event == "enter":
                return
            move(event)


def choose(components: dict, initial: list[str]) -> list[str]:
    menu = Menu(list(components), set(initial) | {"shell"})
    _navigate(lambda size: screen(menu, components, size), menu.move, 48, 14)
    return [name for name in menu.names if name in menu.enabled]


def pick(
    title: str, entries: list[tuple[str, str, str]], cursor=0, *, back=False
) -> int:
    """Show the command for the highlighted action without running it."""

    def move(event):
        nonlocal cursor
        if event in ("up", "k"):
            cursor = (cursor - 1) % len(entries)
        elif event in ("down", "j"):
            cursor = (cursor + 1) % len(entries)

    def render(size):
        width = min(size.columns - 4, 72)
        bar = paint("─" * width, "mauve")
        header = f"~ zbs  /  {title}"
        command = entries[cursor][2]
        hint = f"zbs {command}" if command else "More options"
        lines = [
            paint(header, "mauve") + paint(hint.rjust(width - len(header)), "teal"),
            bar,
        ]
        for i, (label, description, _) in enumerate(entries):
            prefix = "❯ " if i == cursor else "  "
            row = f"{prefix}{label:<12} {description}".ljust(width)
            lines.append(highlight(row) if i == cursor else row)
        exit_label = "Back" if back else "Exit"
        lines += [bar, paint(f"↑↓ Move   Enter Open   Esc {exit_label}", "teal")]
        return "\n".join("  " + line for line in lines)

    _navigate(render, move, 52, len(entries) + 5)
    return cursor


class Cancelled(Exception):
    """A deliberate cancellation before installation."""


def confirm(question, label="Install") -> bool:
    """Use the same safe default for all interactive and scripted changes."""
    if not interactive():
        try:
            return (
                input(paint("  ❯ ", "green") + question + " [y/N] ").strip().lower()
                == "y"
            )
        except EOFError:
            return False
    return approve(question, label)


def approve(question="Install the selected components?", label="Install") -> bool:
    """Keep the preview visible and select Cancel initially."""
    yes = False
    print("\n  " + paint(question, "mauve"))
    print("  ← → Select   Enter Confirm   Esc Cancel")
    with keyboard() as fd:
        previous = None
        while True:
            no_button = "   Cancel  " if yes else highlight(" ❯ Cancel  ")
            yes_button = highlight(f" ❯ {label} ") if yes else f"   {label} "
            if previous != yes:
                sys.stdout.write("\r\033[2K  " + no_button + "  " + yes_button)
                sys.stdout.flush()
                previous = yes
            event = key(fd)
            if event in ("left", "h", "n"):
                yes = False
            elif event in ("right", "l", "y"):
                yes = True
            elif event == "\t":
                yes = not yes
            elif event in ("q", "cancel", "enter"):
                print()
                return event == "enter" and yes


def action(title, options, default=None, *, back=False):
    """Choose a file operation. Esc always leaves the current files alone."""
    items = [*options, (None, "Cancel")]
    if back:
        items.insert(-1, ("back", "Back"))
    cursor = next(i for i, (k, _) in enumerate(items) if k == default)
    print("\n  " + paint(title, "mauve"))
    if not interactive():
        for key_name, label in options:
            print(f"  {key_name}  {label}")
        try:
            choice = input("  Choice (blank to cancel): ").strip()
        except EOFError:
            raise Cancelled from None
        if choice not in dict(options):
            raise Cancelled
        return choice
    print("  ↑↓ Select   Enter Confirm   Esc Cancel")
    with keyboard() as fd:
        last = None
        while True:
            size = shutil.get_terminal_size()
            if size.lines < len(items) + 4 or size.columns < 36:
                if last != "small":
                    print("  Enlarge the terminal or press Esc.")
                    last = "small"
                if key(fd) in ("cancel", "q"):
                    raise Cancelled
                continue
            if last == "small":
                last = None
            if (cursor, size) != last:
                if last is not None:
                    sys.stdout.write(f"\033[{len(items)}A")
                for i, (_, label) in enumerate(items):
                    line = (" ❯ " if cursor == i else "   ") + label
                    line = line[: max(12, shutil.get_terminal_size().columns - 4)]
                    print("\r\033[2K  " + (highlight(line) if cursor == i else line))
                sys.stdout.flush()
                last = (cursor, size)
            event = key(fd)
            if back and event in ("left", "h"):
                raise Back
            if event in ("up", "k"):
                cursor = (cursor - 1) % len(items)
            if event in ("down", "j"):
                cursor = (cursor + 1) % len(items)
            if event in ("q", "cancel") or (
                event == "enter" and items[cursor][0] is None
            ):
                raise Cancelled
            if event == "enter":
                if back and items[cursor][0] == "back":
                    raise Back
                return items[cursor][0]


def files(names):
    """Use the component selector with no required file."""
    menu = Menu(names, set(), 0)
    items = {n: {"label": ""} for n in names}
    _navigate(
        lambda size: screen(menu, items, size, files=True),
        menu.move,
        48,
        14,
    )
    if not menu.enabled:
        raise Cancelled
    return [n for n in names if n in menu.enabled]
