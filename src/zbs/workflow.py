"""Reduce Atuin rows to counts over a fixed vocabulary. No shell evaluation."""

from __future__ import annotations

import re
from collections import Counter, OrderedDict
from dataclasses import dataclass, field

from .atuin import DAY

MIN_COUNT = 5
MAX_GAP = 15 * 60 * 1_000_000_000
MAX_SESSIONS = 4096
GIT_ALIASES = {"s": "status", "st": "status", "d": "diff", "dc": "diff --staged"}
GIT_CHECKS = {name.encode(): "git-" + name for name in GIT_ALIASES}


@dataclass(frozen=True)
class Operation:
    command: str
    aliases: tuple[str, ...]
    variants: tuple[str, ...] = ()
    step: str = ""
    argument: str = ""
    suggest: bool = False

    @property
    def forms(self) -> tuple[str, ...]:
        """Preserve suffixes and the original typing cost of Git subcommands."""
        forms = [self.command, *self.variants]
        for form in (self.command, *self.variants):
            for alias, expansion in GIT_ALIASES.items():
                prefix = "git " + expansion
                if form == prefix or form.startswith(prefix + " "):
                    forms.append("git " + alias + form[len(prefix) :])
        return tuple(forms)


# Longest literal prefix wins. Only a fixed placeholder can describe a suffix.
OPERATIONS = (
    Operation("git status", ("gs",)),
    Operation("git diff", ("gd",)),
    Operation("git diff --staged", ("gds", "gdc"), ("git diff --cached",)),
    Operation("git show", ("gsh",)),
    Operation("git add --all", ("ga",), ("git add -A",), step="git add"),
    Operation("git add --patch", ("gap",), ("git add -p",), step="git add"),
    Operation("git commit", ("gci",)),
    Operation(
        "git commit -m",
        ("gcm", "gcim"),
        ("git commit --message",),
        "git commit",
        "<message>",
    ),
    Operation("git switch", ("gco",), argument="<branch>"),
    Operation("git stash list", ("gstl",)),
    Operation("git stash pop", ("gsp",)),
    Operation("git fetch", ("gf",)),
    Operation("git fetch --all", ("gfa",)),
    Operation("git fetch --prune", ("gfp",)),
    Operation("git pull", ("gpl",)),
    Operation("git pull --rebase", ("gplr",)),
    Operation("git push", ("gps",)),
    Operation("cd ..", ("..",)),
    Operation("cd ../..", ("...",)),
    Operation("docker compose up -d", ("dcup",), suggest=True),
    Operation("docker compose logs -f", ("dcl",), suggest=True),
    Operation("uv run pytest", ("pyt",), suggest=True),
)
TOOLS = {"cd": ("z", "zoxide"), "grep": ("rg", "rg"), "find": ("fd", "fd")}
STEPS = (
    "git add",
    "git log",
    "git branch",
    "pytest",
    "npm test",
    "npm run build",
    "cargo test",
    "go test ./...",
)
FORMS = {s.encode(): (op, s) for op in OPERATIONS for s in op.forms}
SHORT = {a.encode(): (op, a) for op in OPERATIONS for a in op.aliases}
OTHER = {s.encode(): s for s in (*STEPS, *TOOLS, "z", "zi", "rg", "fd")}
COMPOUND = re.compile(rb"[\x00-\x1f\x7f;&|<>$\x60()\\#]")
BRANCH = re.compile(rb"git switch (?:-|[A-Za-z0-9_][A-Za-z0-9_./-]*)")


@dataclass
class Usage:
    commands: int = 0
    recognized: int = 0
    full: Counter = field(default_factory=Counter)
    forms: Counter = field(default_factory=Counter)
    shortcuts: Counter = field(default_factory=Counter)
    steps: Counter = field(default_factory=Counter)
    sequences: Counter = field(default_factory=Counter)
    days: dict = field(default_factory=dict)
    gaps: dict = field(default_factory=dict)
    estimated: set = field(default_factory=set)
    aliases: Counter = field(default_factory=Counter)

    def record(self, raw: bytes, active: set[str]) -> str | None:
        self.commands += 1
        if COMPOUND.search(raw):
            return None
        raw = raw.strip(b" ")
        head = raw.partition(b" ")[0]
        if head in SHORT:
            op, alias = SHORT[head]
            if alias not in active or op.suggest:
                return None
            if op.argument and raw == head:
                return None
            if op.command == "git switch" and not BRANCH.fullmatch(
                b"git switch" + raw[len(head) :]
            ):
                return None
            if op.command.startswith("cd ") and raw != head:
                return "cd"
            self.shortcuts[op.command] += 1
            self.aliases[head.decode("ascii")] += 1
            return op.step or op.command
        # Do not store or decode arguments, file names or messages.
        words = raw.split(b" ", 4)
        if head == b"git" and len(words) > 1:
            required = GIT_CHECKS.get(words[1])
            if required and required not in active:
                return None
        for n in range(min(4, len(words)), 0, -1):
            prefix = b" ".join(words[:n])
            if prefix in FORMS:
                op, form = FORMS[prefix]
                if op.command == "git switch" and not BRANCH.fullmatch(raw):
                    return None
                if op.command.startswith("cd ") and raw != prefix:
                    return "cd"
                if op.argument and raw == prefix:
                    return None
                self.full[op.command] += 1
                self.forms[form] += 1
                return op.step or op.command
            if prefix in OTHER:
                return OTHER[prefix]
        return None


def count_records(records, active: set[str]) -> Usage:
    usage = Usage()
    recent = OrderedDict()
    for timestamp, session, raw, *timing in records:
        previous = recent.pop(session, None)
        step = usage.record(raw, active) if raw else None
        if not step:
            continue
        usage.recognized += 1
        usage.steps[step] += 1
        if not session:
            continue
        duration = timing[0] if timing else None
        chain = (step,)
        gaps = ()
        if previous:
            end, tail, prior_gaps, approximate = previous
            gap = timestamp - end
            if 0 <= gap <= MAX_GAP:
                chain = (*tail, step)
                gaps = (*prior_gaps, (gap // 1_000_000_000, approximate))
                for length in (2, 3):
                    pattern = chain[-length:]
                    # Distinct steps prevent self-overlap within a pattern.
                    if len(set(pattern)) != length:
                        continue
                    usage.sequences[pattern] += 1
                    usage.days.setdefault(pattern, set()).add(timestamp // DAY)
                    histogram = usage.gaps.setdefault(pattern, Counter())
                    for seconds, estimated in gaps[-(length - 1) :]:
                        histogram[seconds] += 1
                        if estimated:
                            usage.estimated.add(pattern)
        recent[session] = (
            timestamp + (duration or 0),
            chain[-2:],
            gaps[-1:],
            duration is None,
        )
        if len(recent) > MAX_SESSIONS:
            recent.popitem(last=False)
    return usage


def median_gap(histogram):
    """Lower median in seconds, at most 901 bins even for very long histories."""
    remaining = (sum(histogram.values()) + 1) // 2
    for seconds, count in sorted(histogram.items()):
        remaining -= count
        if remaining <= 0:
            return seconds


def top_workflows(usage):
    """Rank across days, then by support and predictability of the final step."""
    stats = {}
    for pattern, count in usage.sequences.items():
        if count < MIN_COUNT:
            continue
        prefix = (
            usage.steps[pattern[0]]
            if len(pattern) == 2
            else usage.sequences[pattern[:-1]]
        )
        confidence = count / prefix
        lift = confidence * usage.recognized / usage.steps[pattern[-1]]
        stats[pattern] = {
            "active_days": len(usage.days[pattern]),
            "median_gap_seconds": median_gap(usage.gaps[pattern]),
            "estimated_gap": pattern in usage.estimated,
            "confidence": round(confidence, 4),
            "lift": round(lift, 4),
        }

    def rank(pattern):
        row = stats[pattern]
        score = usage.sequences[pattern] * row["confidence"] * min(row["lift"], 3)
        return -row["active_days"], -score, -len(pattern), pattern

    # Prefer a triple if it explains every occurrence of a shorter pair.
    covered = {
        pair
        for triple in stats
        if len(triple) == 3
        for pair in (triple[:2], triple[1:])
        if usage.sequences[pair] == usage.sequences[triple]
    }
    rows, details = [], []
    for steps in sorted(stats, key=rank):
        if steps in covered:
            continue
        rows.append({"steps": list(steps), "count": usage.sequences[steps]})
        details.append({"steps": list(steps), **stats[steps]})
        covered.update(steps[i:] + steps[:i] for i in range(len(steps)))
        if len(rows) == 5:
            break
    return rows, details
