"""Time interactive startup through the first ZLE line, without typing a command."""

from __future__ import annotations

import errno
import os
import select
import signal
import subprocess
import tempfile
import time
from contextlib import ExitStack, suppress
from pathlib import Path
from statistics import median

from . import snapshots, terminal

STATE = ".local/state/zbs/bench.json"
LABELS = {
    "ready": "Zsh ready",
    "completion": "Completion",
    "modules": "Shell modules",
    "fzf": "fzf",
    "atuin": "Atuin",
    "zoxide": "zoxide",
    "starship": "Starship init",
    "plugins": "Zsh plugins",
    "overrides": "Personal settings",
    "cli": "zbs --help",
}
# Interpose only .zshenv. Zsh reads the remaining startup files as usual.
# A separate descriptor carries fixed timing labels, never terminal output.
STARTUP = r"""
unset ZDOTDIR
[[ ! -r $HOME/.zshenv ]] || source "$HOME/.zshenv"
zmodload zsh/datetime || exit 1
typeset -gF _zbs_last=$EPOCHREALTIME
_zbs_mark() {
  local -F now=$EPOCHREALTIME
  print -r -u @FD@ -- "$1 $(( (now - _zbs_last) * 1000 ))"
  _zbs_last=$now
}
_zbs_ready() {
  if (( $+widgets[_zbs_previous] )); then zle _zbs_previous; fi
  print -r -u @FD@ -- ready
  exec /usr/bin/true
}
_zbs_attach() {
  zmodload zsh/zleparameter
  if (( $+widgets[zle-line-init] )); then zle -A zle-line-init _zbs_previous; fi
  zle -N zle-line-init _zbs_ready
}
precmd_functions+=(_zbs_attach)
"""


def _reap_shell(proc):
    if proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        # macOS can report EPERM while the last process in a group exits.
        # Reap it before falling back to signalling the child directly.
        try:
            proc.wait(timeout=0.5)
            return
        except subprocess.TimeoutExpired:
            proc.kill()
    proc.wait(timeout=1)


def shell(home, timeout=15):
    with tempfile.TemporaryDirectory(prefix="zbs-bench-") as tmp:
        with ExitStack() as owned, ExitStack() as child_fds:
            master, slave = os.openpty()
            owned.callback(os.close, master)
            child_fds.callback(os.close, slave)
            read, write = os.pipe()
            owned.callback(os.close, read)
            child_fds.callback(os.close, write)
            (Path(tmp) / ".zshenv").write_text(STARTUP.replace("@FD@", str(write)))
            env = dict(os.environ, HOME=str(home), ZDOTDIR=tmp, ZBS_BENCH_ACTIVE="1")
            if env.get("TERM", "dumb") == "dumb":
                env["TERM"] = "xterm-256color"
            start = time.monotonic()
            proc = subprocess.Popen(
                ["zsh", "-il"],
                cwd=home,
                env=env,
                stdin=slave,
                stdout=slave,
                stderr=slave,
                start_new_session=True,
                pass_fds=(write,),
            )
            data = b""
            try:
                child_fds.close()
                while True:
                    remaining = timeout - (time.monotonic() - start)
                    if remaining <= 0 or len(data) > 4096:
                        raise ValueError(
                            "Zsh did not reach the first input line. Check startup prompts and ZLE hooks."
                        )
                    ready, _, _ = select.select(
                        [read, master], [], [], min(remaining, 0.1)
                    )
                    if read in ready:
                        chunk = os.read(read, 4096)
                        if not chunk:
                            raise ValueError("Zsh exited before the first input line.")
                        data += chunk
                        if b"ready\n" in data:
                            elapsed = (time.monotonic() - start) * 1000
                            break
                    if master in ready:
                        try:
                            os.read(master, 8192)
                        except OSError as exc:
                            if exc.errno != errno.EIO:
                                raise
                    if not ready and proc.poll() is not None:
                        raise ValueError("Zsh exited before the first input line.")
            finally:
                if b"ready\n" in data:
                    with suppress(subprocess.TimeoutExpired):
                        proc.wait(timeout=0.5)
                _reap_shell(proc)
    values = {"ready": elapsed}
    for line in data.splitlines():
        parts = line.decode("ascii", "ignore").split()
        if len(parts) == 2 and parts[0] in LABELS and parts[0] not in ("ready", "cli"):
            value = float(parts[1])
            if 0 <= value <= elapsed:
                values[parts[0]] = value
    return values


def sample(ws):
    result = shell(ws.home)
    start = time.monotonic()
    subprocess.run(
        [ws.root / "install.sh", "--help"],
        cwd=ws.home,
        env=dict(os.environ, HOME=str(ws.home)),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        timeout=15,
        check=True,
    )
    result["cli"] = (time.monotonic() - start) * 1000
    return result


def run(ws, runs, save):
    if os.getenv("ZBS_BENCH_ACTIVE"):
        raise ValueError("Cannot run a benchmark from benchmark startup.")
    if os.getenv("ZDOTDIR") and Path(os.environ["ZDOTDIR"]).resolve() != ws.home:
        raise ValueError("Benchmarking requires the standard Zsh startup directory.")
    path = snapshots.safe(ws.home, STATE)
    previous = {}
    if path.is_symlink():
        raise ValueError("Unsafe benchmark state.")
    if path.exists():
        previous = snapshots.read_json(path)
    terminal.title("Startup benchmark")
    print(
        f"  Starting {runs + 1} login shells with your local startup files.", flush=True
    )
    first = sample(ws)
    samples = [sample(ws) for _ in range(runs)]
    values = {
        key: round(median(row[key] for row in samples), 2)
        for key in LABELS
        if all(key in row for row in samples)
    }
    terminal.section(f"First run · {first['ready']:.1f} ms to input")
    terminal.section(
        f"Median of {runs} repeats"
        + (" · change since last saved run" if previous else "")
    )
    for key, value in values.items():
        prior = previous.get(key)
        delta = f"  {value - prior:+.1f} ms" if type(prior) in (int, float) else ""
        terminal.row(LABELS[key], f"{value:7.1f} ms{delta}")
    phases = [key for key in values if key not in ("ready", "cli")]
    if phases:
        slowest = max(phases, key=values.get)
        tips = {
            "completion": "Check for repeated compinit calls and stale completion dumps.",
            "modules": "Check startup commands in env.zsh and local.zsh.",
            "plugins": "Time autosuggestions and syntax highlighting separately.",
            "overrides": "Move slow commands in shell.zsh into on-demand functions.",
        }
        hint = tips.get(
            slowest, "Check for duplicate initialization in personal startup files."
        )
        terminal.row("Largest phase", f"{LABELS[slowest]}. {hint}")
    else:
        print("  No phase markers. Check that the current zbs .zshrc is installed.")
    if save:
        path = snapshots.safe(ws.home, STATE)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        snapshots.atomic_json(path, values)
        print("  Saved timings in ~/" + STATE)
    return 0
