"""Synthetic history only. Never open the developer's Atuin database."""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing

import pytest

from zbs import atuin, cli, insights, workflow
from zbs.workspace import Workspace


def create_history(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE history(
            timestamp INTEGER, session TEXT, command TEXT, exit INTEGER,
            deleted_at INTEGER, author_kind INTEGER)""")
        db.executemany("INSERT INTO history VALUES(?,?,?,?,?,?)", entries)
        db.commit()


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    for key in tuple(os.environ):
        if key.startswith(("ATUIN_", "XDG_", "ZBS_")):
            monkeypatch.delenv(key)


@pytest.fixture
def local(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setattr(
        insights.shutil,
        "which",
        lambda name, **_: (
            name
            if name in ("rg", "fd", "zoxide", "git", "uv", "docker", "docker-compose")
            else None
        ),
    )
    monkeypatch.setenv(
        "ZBS_INSIGHTS_SHELL",
        "v3 git-st git-s git-d git-dc rg fd uv docker gs gd gds gdc gco gci gcm gap gps .. ... z free-dcup free-dcl free-pyt",
    )
    aliases = home / ".config/zsh/git-aliases.zsh"
    aliases.parent.mkdir(parents=True)
    aliases.write_text("alias gs='git st'")
    return Workspace(Workspace.locate().root, home)


def history(ws, commands):
    now = time.time_ns()
    path = ws.home / ".local/share/atuin/history.db"
    create_history(
        path,
        [
            (now - 10000 + i, "private-session", cmd, 0, None, 1)
            for i, cmd in enumerate(commands)
        ],
    )
    return path


def test_alternate_database_and_explicit_selection(local, monkeypatch):
    alternate = local.home / ".atuin/data/history.db"
    create_history(alternate, [(time.time_ns(), "s", "git status", 0, None, 1)])

    result = insights.analyze(local, 1)

    assert result["commands"] == 1
    create_history(local.home / ".local/share/atuin/history.db", [])
    assert insights.analyze(local, 1) == result
    monkeypatch.setenv(
        "ZBS_ATUIN_DB", str(local.home / ".local/share/atuin/history.db")
    )
    assert insights.analyze(local, 1)["commands"] == 0


def test_private_values_never_reach_either_report(local, capsys):
    inputs = [
        "git status",
        "git diff",
        "cd /private-path",
        "grep private-token",
        "git switch private-branch",
        "git add private-file",
        "git commit -m 'private-message'",
        "git push",
        "ssh private-user@private-host",
        "git status; echo private-key",
        "git status\nprivate-input",
        "uv run pytest",
        "docker compose up -d",
    ]
    path = history(local, inputs * 6)
    before = path.read_bytes()

    assert cli.main(["insights", "--json"]) == 0
    result = capsys.readouterr()
    data = json.loads(result.out)
    assert cli.main(["insights"]) == 0
    terminal = capsys.readouterr()

    assert "private" not in result.out + result.err + terminal.out + terminal.err
    assert path.read_bytes() == before
    assert "Workflow insights" in terminal.out and "grep → rg (ripgrep)" in terminal.out
    assert data["commands"] == 6 * len(inputs)
    assert any(
        row["command"] == "git status" and row["alias"] == "gs" and row["count"] == 6
        for row in data["shortcuts"]
    )
    assert {row["alias"] for row in data["suggested_aliases"]} == {"dcup", "pyt"}
    assert {"steps": ["git add", "git commit", "git push"], "count": 6} in data[
        "workflows"
    ]
    assert {r["tool"] for r in data["tools"]} == {"z", "rg"}


def test_tool_tips_explain_each_tool_without_history_arguments(local, capsys):
    history(local, ["cd private-dir", "grep private-key", "find private-path"] * 8)

    report = insights.analyze(local, 30)
    insights.show(report)

    text = capsys.readouterr().out
    assert "private" not in text
    assert "cd → z (zoxide)   8×" in text and "z myproject" in text
    assert "grep → rg (ripgrep)   8×" in text and "rg TODO" in text
    assert "find → fd   8×" in text and "fd README" in text
    assert all(
        set(t) == {"command", "count", "tool", "tool_uses"} for t in report["tools"]
    )


def test_partial_usage_retains_savings_and_rare_patterns_are_omitted(local):
    history(local, ["git status"] * 8 + ["gs"] + ["git diff"] * 4 + ["git push"] * 5)

    result = insights.analyze(local, 30)

    assert [row["alias"] for row in result["shortcuts"]] == ["gs", "gps"]
    assert result["potential_characters_saved"] == 64 + 25
    assert not result["workflows"]


def test_git_short_form_can_be_shortened_again(local):
    history(local, ["git s"] * 7)

    data = insights.analyze(local, 1)

    assert [(r["alias"], r["count"]) for r in data["shortcuts"]] == [("gs", 7)]
    assert data["potential_characters_saved"] == 21


def test_disabled_git_and_unavailable_names(local, monkeypatch):
    history(
        local, ["git push", "docker compose logs -f", "uv run pytest", "find ."] * 6
    )
    profile = local.home / ".config/zbs/components"
    profile.parent.mkdir()
    profile.write_text("shell\n")
    monkeypatch.setenv("ZBS_INSIGHTS_SHELL", "v3 free-pyt")
    monkeypatch.setattr(insights.shutil, "which", lambda name: name == "pyt")

    data = insights.analyze(local, 7)

    assert data["shell_checked"]
    assert not data["suggested_aliases"]
    assert not data["shortcuts"]
    assert not data["tools"]


def test_time_scope_and_filtered_entries(local, monkeypatch, tmp_path):
    now = time.time_ns()
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "test # data"))
    path = atuin.database(local.home)
    create_history(
        path,
        [
            (now - 8 * atuin.DAY, "s", "git status", 0, None, None),
            (now + atuin.DAY, "s", "git status", 0, None, 1),
            (now, "s", "git status", 1, None, 1),
            (now, "s", "git status", 0, now, 1),
            (now, "s", "git status", 0, None, 2),
            (now, "s", "a" * 4097, 0, None, 1),
            (now, "s", "git diff", 0, None, None),
        ],
    )

    week = insights.analyze(local, 7)
    month = insights.analyze(local, 30)

    assert week["commands"] == 1
    assert month["commands"] == 2
    assert not week["shortcuts"] and not week["workflows"]


def test_workflow_sessions_gaps_and_unknown_commands():
    records = [
        (1, b"a", b"git status"),
        (2, b"b", b"git commit"),
        (3, b"a", b"git diff"),
        (4, b"a", None),
        (5, b"a", b"git push"),
        (6, b"a", b"unknown"),
        (7, b"a", b"git status"),
        (8 + workflow.MAX_GAP, b"a", b"git fetch"),
        (9 + workflow.MAX_GAP, None, b"git push"),
        (10 + workflow.MAX_GAP, None, b"git fetch"),
    ]

    workflows = workflow.count_records(records, set()).sequences

    assert workflows == {("git status", "git diff"): 1}


@pytest.mark.parametrize("invalid", ["0", "-1", "366", "today", "3.1"])
def test_invalid_days_do_not_start_analysis(invalid):
    args = ["insights", "--days", invalid]

    with pytest.raises(SystemExit) as exc:
        cli.main(args)

    assert exc.value.code == 2


@pytest.mark.parametrize("state", ["missing", "corrupt", "unexpected"])
def test_database_errors_are_private_and_do_not_create_history(local, capsys, state):
    path = atuin.database(local.home)
    if state != "missing":
        path.parent.mkdir(parents=True)
        if state == "corrupt":
            path.write_bytes(b"private text")
        else:
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE VIEW history AS SELECT 'private' AS command")

    status = cli.main(["insights", "--json"])

    output = capsys.readouterr()
    assert status == 1 and json.loads(output.out)["error"]
    assert not output.err and "private" not in output.out
    assert path.exists() == (state != "missing")


def test_zsh_conflicts_and_cli_in_disposable_home(mac, mac_env):
    _, home, repo, _ = mac
    history(
        Workspace(repo, home),
        [op.command for op in workflow.OPERATIONS if op.suggest] * 5,
    )
    script = """
        source ./dot_config/zsh/aliases.zsh
        alias dcup='echo private'
        dcl() { echo private; }
        alias pyt='echo private'
        zbs --source "$PWD" insights --days 7 --json
    """

    text = subprocess.check_output(
        ["zsh", "-dfc", script], cwd=repo, env=mac_env, text=True
    )

    data = json.loads(text)
    assert data["days"] == 7 and data["shell_checked"]
    assert not data["suggested_aliases"] and "private" not in text


def test_fixture_does_not_follow_external_paths(local, tmp_path, monkeypatch):
    outside = tmp_path / "unrelated"
    for key in ("ATUIN_HOME", "XDG_DATA_HOME", "ATUIN_DB_PATH", "ZBS_ATUIN_DB"):
        monkeypatch.setenv(key, str(outside))

    path = history(local, ["git status"])

    assert path.is_relative_to(local.home)
    assert not outside.exists()


def test_profile_never_falls_back_to_personal_data(local, tmp_path, monkeypatch):
    history(local, ["git status"] * 6)
    monkeypatch.setenv("XDG_DATA_HOME", str(local.home / ".local/share"))
    profile = tmp_path / "other"
    monkeypatch.setenv("ATUIN_HOME", str(profile))

    with pytest.raises(FileNotFoundError):
        insights.analyze(local, 7)
    create_history(
        profile / "data/history.db", [(time.time_ns(), "s", "git s", 0, None, 1)] * 12
    )
    report = insights.analyze(local, 7)

    assert report["commands"] == 12


def test_configured_location_and_priority(local, tmp_path, monkeypatch):
    root = tmp_path / "cfg"
    root.mkdir()
    monkeypatch.setenv("ATUIN_CONFIG_DIR", str(root))
    config = root / "config.toml"
    config.write_text('data_dir = "~/custom"\n')

    assert atuin.database(local.home) == local.home / "custom/history.db"
    monkeypatch.setenv("ATUIN_DATA_DIR", str(tmp_path / "env"))
    assert atuin.database(local.home) == tmp_path / "env/history.db"
    config.write_text('db_path = "~/other.db"\n')
    assert atuin.database(local.home) == local.home / "other.db"
    monkeypatch.setenv("ATUIN_DB_PATH", str(tmp_path / "override.db"))
    assert atuin.database(local.home) == tmp_path / "override.db"
    monkeypatch.setenv("ZBS_ATUIN_DB", str(tmp_path / "explicit.db"))
    assert atuin.database(local.home) == tmp_path / "explicit.db"


@pytest.mark.parametrize("has_kind", [False, True])
def test_legacy_agent_names_and_explicit_human(local, has_kind):
    path = history(local, [])
    now = time.time_ns()
    with closing(sqlite3.connect(path)) as db:
        db.execute("ALTER TABLE history ADD COLUMN author TEXT")
        db.executemany(
            "INSERT INTO history VALUES(?, 's', 'git push', 0,NULL,?,?)",
            [
                (now, None, name)
                for name in (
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
            ]
            + [(now, 1, "codex"), (now, None, "test")],
        )
        if not has_kind:
            db.execute("ALTER TABLE history DROP COLUMN author_kind")
        db.commit()

    report = insights.analyze(local, 30)

    assert report["commands"] == (2 if has_kind else 1)
    assert report["author_filter"] == ("kind_and_name" if has_kind else "name_only")


def test_open_and_checkpointed_wal(local):
    path = history(local, ["git status"])
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA journal_mode=wal").fetchone() == ("wal",)
        db.execute("INSERT INTO history SELECT * FROM history")
        db.commit()
        db.execute("INSERT INTO history SELECT * FROM history")

        active = insights.analyze(local, 30)
        db.rollback()
    assert not path.with_name("history.db-wal").exists()
    closed = insights.analyze(local, 30)

    assert closed["commands"] == active["commands"] == 2
    assert not path.with_name("history.db-wal").exists()


def test_mixed_forms_count_once_and_sum_actual_lengths(local):
    history(local, ["git status", "git st", "git s"] * 4)

    report = insights.analyze(local, 7)

    assert [(r["alias"], r["count"]) for r in report["shortcuts"]] == [("gs", 12)]
    assert report["potential_characters_saved"] == 60


def test_mostly_short_forms_and_alternatives(local):
    history(
        local, ["git status"] * 99 + ["gs"] + ["git diff --cached"] * 6 + ["gdc"] * 50
    )

    results = insights.analyze(local, 30)

    assert [(row["alias"], row["shortcut_uses"]) for row in results["shortcuts"]] == [
        ("gs", 1)
    ]
    assert results["potential_characters_saved"] == 792


def test_arguments_never_become_labels(local):
    inputs = [
        "git status -sb",
        "git diff -- private",
        "git add -p private",
        "git commit -m 'private'",
        "git push origin private",
        "git switch -",
        "uv run pytest -q",
        "docker compose logs -f private",
        "cd ..",
        "cd ../..",
        "git status \x00private",
        "git diff \x1b[31mprivate",
        "git push $(echo private)",
        "git commit -m 'private ☃'",
    ]
    history(local, inputs * 6)

    data = insights.analyze(local, 30)

    assert data["recognized"] == 11 * 6
    assert "private" not in json.dumps(data)
    assert {r["alias"] for r in data["shortcuts"]} == {
        "gs",
        "gd",
        "gap",
        "gcm",
        "gps",
        "gco",
        "..",
        "...",
    }
    assert {r["alias"] for r in data["suggested_aliases"]} == {"dcl", "pyt"}


def test_verified_aliases_link_workflows_and_suppress_rotations(local):
    history(local, ["gs", "git diff"] * 15)

    result = insights.analyze(local, 30)

    assert result["workflows"] == [{"steps": ["git status", "git diff"], "count": 15}]


def test_unsupported_tools_do_not_inflate_savings(local, monkeypatch):
    history(local, ["uv run pytest", "docker compose up -d", "cd private"] * 6)
    monkeypatch.setenv("ZBS_INSIGHTS_SHELL", "v3 free-pyt free-dcup")
    monkeypatch.setattr(
        insights.shutil,
        "which",
        lambda name, **_: name if name in ("docker", "zoxide") else None,
    )

    result = insights.analyze(local, 30)

    assert not result["tools"] and not result["suggested_aliases"]
    assert result["potential_characters_saved"] == 0


@pytest.mark.parametrize(
    "argv,code",
    [
        (["--source", "/private/absent", "insights", "--json"], "source"),
        (["insights", "--days", "private", "--json"], "arguments"),
        (["insights", "--json", "--private"], "arguments"),
    ],
)
def test_json_cli_errors_are_redacted(argv, code, capsys):
    status = cli.main(argv)

    captured = capsys.readouterr()
    assert status and not captured.err and "private" not in captured.out
    assert json.loads(captured.out)["code"] == code


@pytest.mark.parametrize(
    "commands,reason",
    [
        ([], "empty"),
        (["other"] * 6, "unknown"),
        (["git s"], "rare"),
        (["git status"] * 4 + ["gs"], "rare"),
        (["gs"] + ["grep pattern"] * 4, "rare"),
        (["gs"] * 5, "adopted"),
        (["git status"] * 6 + ["gs"] * 15, "adopted"),
    ],
)
def test_distinct_empty_results(local, commands, reason):
    history(local, commands)

    data = insights.analyze(local, 1)

    assert data["empty_reason"] == reason


def test_zsh_checks_effective_definitions(mac, mac_env):
    _, home, repo, _ = mac
    history(
        Workspace(repo, home),
        ["git status", "git push", "git switch private", "git diff", "cd private"] * 6,
    )
    (home / ".gitconfig").write_text(
        (repo / "dot_config/git/aliases.gitconfig").read_text()
    )
    shutil.copytree(repo / "dot_config/zsh", home / ".config/zsh", dirs_exist_ok=True)
    script = """
        source ~/.config/zsh/aliases.zsh
        source ~/.config/zsh/git-aliases.zsh
        source ~/.config/zsh/git-functions.zsh
        zbs insights --json
        alias gs='echo private'
        unalias gps
        unfunction gco
        git config --global alias.d 'private'
        zbs --source "$PWD" insights --json
    """

    text = subprocess.check_output(
        ["zsh", "-dfc", script], cwd=repo, env=mac_env, text=True
    )

    before, after = map(json.loads, text.splitlines())
    assert {r["alias"] for r in before["shortcuts"]} == {"gs", "gps", "gco", "gd"}
    assert "private" not in text and after["shell_checked"]
    assert not after["shortcuts"] and not after["tools"]


def test_three_verified_tips_are_ranked_by_remaining_characters(local, capsys):
    history(
        local,
        ["git add -p"] * 83
        + ["git status"] * 60
        + ["git push"] * 70
        + ["git diff"] * 15
        + ["uv run pytest"] * 90,
    )

    data = insights.analyze(local, 30)
    insights.show(data)

    text = capsys.readouterr().out
    assert "git add -p → gap" in text and "83×" in text and "581 characters" in text
    assert text.index("→ gap") < text.index("→ gs") < text.index("→ gps")
    assert "→ gd" not in text and text.index("New alias ideas") > text.index("→ gps")
    assert data["potential_characters_saved"] == 581 + 480 + 350


def test_no_verified_claims_from_files_alone(local, monkeypatch, capsys):
    history(local, ["git status"] * 30 + ["uv run pytest"] * 20)
    monkeypatch.delenv("ZBS_INSIGHTS_SHELL")
    (local.home / ".config/zsh/git-aliases.zsh").write_text("")

    data = insights.analyze(local, 30)
    insights.show(data)

    text = capsys.readouterr().out
    assert not data["shell_checked"] and not data["potential_characters_saved"]
    assert "→ gs" not in text and "→ pyt" not in text
    assert all(
        r["status"] == "unverified"
        for r in data["shortcuts"] + data["suggested_aliases"]
    )


def test_time_boundaries_and_session_eviction(local, monkeypatch):
    now = time.time_ns()
    path = local.home / ".local/share/atuin/history.db"
    start = now - atuin.DAY
    create_history(
        path,
        [
            (start - 1, "s", "git status", 0, None, 1),
            (start, "s", "git status", 0, None, 1),
            (start + workflow.MAX_GAP, "s", "git diff", 0, None, 1),
            (now, "s", "git push", 0, None, 1),
            (now + 1, "s", "git push", 0, None, 1),
        ],
    )
    monkeypatch.setattr(workflow, "MAX_SESSIONS", 2)
    other = [
        (1, b"a", b"git status"),
        (2, b"b", b"git status"),
        (3, b"c", b"git status"),
        (4, b"a", b"git push"),
    ]

    stats, _ = atuin.read(
        path, 1, now, lambda rows: workflow.count_records(rows, set())
    )

    assert stats.commands == 3
    assert stats.sequences == {("git status", "git diff"): 1}
    assert not workflow.count_records(other, set()).sequences


def test_profile_errors_expose_no_path_or_input(local, capsys):
    profile = local.home / ".config/zbs/components"
    profile.parent.mkdir()
    profile.write_text("private-selection")

    status = cli.main(["insights", "--json"])

    output = capsys.readouterr()
    assert status == 1 and json.loads(output.out)["code"] == "profile"
    assert "private" not in output.out and not output.err


def test_closed_wal_changed_during_read_drops_result(local, monkeypatch, capsys):
    history(local, ["git status"] * 8)
    versions = iter([("first",), None])
    monkeypatch.setattr(atuin, "_closed_wal", lambda _: next(versions))

    status = cli.main(["insights", "--json"])

    data = json.loads(capsys.readouterr().out)
    assert status == 1 and data["code"] == "busy"
    assert "shortcuts" not in data


def test_cancelled_menu_never_opens_history(monkeypatch):
    from zbs import wizard

    monkeypatch.setattr(wizard, "interactive", lambda: True)
    monkeypatch.setattr(atuin, "database", lambda *_: pytest.fail("unexpected read"))

    def cancel(*args):
        raise wizard.Cancelled

    monkeypatch.setattr(wizard, "pick", cancel)

    result = cli.main(["menu"])

    assert result == 0


def test_missing_author_columns_are_reported(local):
    path = history(local, ["git status"])
    with closing(sqlite3.connect(path)) as db:
        db.execute("ALTER TABLE history DROP COLUMN author_kind")

    data = insights.analyze(local, 30)

    assert data["author_filter"] == "unavailable" and data["commands"] == 1


def test_older_python_requires_explicit_path_for_custom_config(local, monkeypatch):
    config = local.home / ".atuin/config.toml"
    config.parent.mkdir()
    config.write_text('db_path = "~/other.db"')
    monkeypatch.setattr(atuin, "tomllib", None)

    with pytest.raises(atuin.ProfileError):
        atuin.database(local.home)

    monkeypatch.setenv("ZBS_ATUIN_DB", str(local.home / "other.db"))
    assert atuin.database(local.home) == local.home / "other.db"


@pytest.mark.parametrize(
    "key,template",
    [
        ("db_path", "~/$USER/history.db"),
        ("db_path", "~//fixture/history.db"),
        ("db_path", "$HOME/fixture/history.db"),
        ("db_path", "${HOME}/fixture/history.db"),
        ("data_dir", "~/$USER"),
    ],
)
def test_config_expands_variables_before_database_lookup(
    local, monkeypatch, key, template
):
    config = local.home / ".atuin/config.toml"
    config.parent.mkdir()
    config.write_text(f'{key} = "{template}"\n')
    monkeypatch.setenv("USER", "fixture")
    entry = (time.time_ns(), "s", "git status", 0, None, 1)
    create_history(local.home / "$USER/history.db", [entry] * 6)
    create_history(local.home / "fixture/history.db", [entry])

    data = insights.analyze(local, 1)

    assert data["commands"] == 1


@pytest.mark.parametrize(
    "config,expected",
    [
        ('db_path = "custom.db"', "custom.db"),
        ('data_dir = "elsewhere"', "elsewhere/history.db"),
        ('db_path = ""', "data/history.db"),
        ('data_dir = ""', "data/history.db"),
    ],
)
def test_relative_and_empty_locations(local, monkeypatch, config, expected):
    root = local.home / "profile"
    root.mkdir()
    monkeypatch.setenv("ATUIN_HOME", str(root))
    (root / "config.toml").write_text(config)

    path = atuin.database(local.home)

    assert path == root / expected


@pytest.mark.parametrize(
    "template",
    ["~/$ZBS_UNDEFINED/history.db", "$(echo private)", "file:private?mode=ro"],
)
def test_unsupported_config_does_not_fall_back(local, template, capsys):
    config = local.home / ".atuin/config.toml"
    config.parent.mkdir()
    config.write_text(f'db_path = "{template}"\n')
    history(local, ["git status"] * 8)

    status = cli.main(["insights", "--json"])

    out = capsys.readouterr()
    assert status == 1 and json.loads(out.out)["code"] == "location"
    assert "private" not in out.out and not out.err


def test_legacy_config_ignores_comment_only_paths(local, monkeypatch):
    config = local.home / ".atuin/config.toml"
    config.parent.mkdir()
    config.write_text(
        '# db_path = "~/else/custom.db"\n   # data_dir = "private"\nstyle = "compact" # db_path = ""\n'
    )
    monkeypatch.setattr(atuin, "tomllib", None)
    path = history(local, ["git status"])

    resolved = atuin.database(local.home)

    assert resolved == path


@pytest.mark.parametrize(
    "kind,host,expected",
    [
        (None, "host:pi", 1),
        (None, "pi:unknown-user", 1),
        (None, "host:other", 0),
        (2, "host:pi", 0),
        (1, "host:other", 1),
    ],
)
def test_author_kind_takes_priority_over_username(local, kind, host, expected):
    path = history(local, [])
    with closing(sqlite3.connect(path)) as db:
        db.execute("ALTER TABLE history ADD COLUMN author TEXT")
        db.execute("ALTER TABLE history ADD COLUMN hostname TEXT")
        db.execute(
            "INSERT INTO history VALUES(?, 's', 'git status', 0,NULL,?, 'pi',?)",
            (time.time_ns(), kind, host),
        )
        if kind is None:
            db.execute("ALTER TABLE history DROP COLUMN author_kind")
        db.commit()

    data = insights.analyze(local, 1)

    assert data["commands"] == expected


@pytest.mark.parametrize("variant", ["git d --cached", "git d --staged"])
def test_staged_alias_normalized_before_classification(local, variant):
    history(local, ["git diff --cached", variant] * 4)

    result = insights.analyze(local, 7)

    assert not result["workflows"]
    assert [
        (r["alias"], r["count"], r["characters_saved"]) for r in result["shortcuts"]
    ] == [("gds", 8, 4 * (len("git diff --cached") + len(variant) - 2 * len("gds")))]


def test_cycle_in_source_path_keeps_error_private(tmp_path, capsys):
    source = tmp_path / "private-loop"
    source.symlink_to(source)

    status = cli.main(["--source", str(source), "insights", "--json"])

    output = capsys.readouterr()
    assert status == 1 and json.loads(output.out)["code"] == "source"
    assert not output.err and "private-loop" not in output.out


def test_zsh_only_trusts_enabled_bindings_and_unshadowed_commands(mac, mac_env):
    _, home, repo, _ = mac
    history(
        Workspace(repo, home),
        ["git status", "git switch private", "grep private", "find private", "cd .."]
        * 6,
    )
    (home / ".gitconfig").write_text(
        (repo / "dot_config/git/aliases.gitconfig").read_text()
    )
    shutil.copytree(repo / "dot_config/zsh", home / ".config/zsh", dirs_exist_ok=True)
    (home / ".config/zsh/git-functions.zsh").write_text("gco() { echo private; }\n")
    for tool in ("rg", "fd"):
        (home.parent / "bin" / tool).symlink_to("/usr/bin/true")
    script = """
        source ~/.config/zsh/aliases.zsh
        source ~/.config/zsh/git-aliases.zsh
        source ~/.config/zsh/git-functions.zsh
        zbs insights --json
        alias rg='echo private'
        fd() { echo private; }
        zbs insights --json
        unsetopt aliases
        zbs insights --json
    """

    text = subprocess.check_output(
        ["zsh", "-dfc", script], cwd=repo, env=mac_env, text=True
    )

    original, shadowed, disabled = map(json.loads, text.splitlines())
    assert {r["alias"] for r in original["shortcuts"]} == {"gs", ".."}
    assert {r["tool"] for r in original["tools"]} == {"rg", "fd"}
    assert not shadowed["tools"] and not disabled["shortcuts"]
    assert "private" not in text


def test_shell_catalog_matches_checkout_and_git_overrides_break_chains(mac, mac_env):
    _, home, repo, _ = mac
    history(
        Workspace(repo, home),
        ["git st", "git d --cached", "git dc", "git s", "git d", "other"] * 6,
    )
    (home / ".gitconfig").write_text(
        (repo / "dot_config/git/aliases.gitconfig").read_text()
    )
    shutil.copytree(repo / "dot_config/zsh", home / ".config/zsh", dirs_exist_ok=True)
    script = """
        source ~/.config/zsh/aliases.zsh
        source ~/.config/zsh/git-aliases.zsh
        source ~/.config/zsh/git-functions.zsh
        _zbs_insights_shell
        print -r -- "$ZBS_INSIGHTS_SHELL"
        zbs insights --json
        git config --local alias.d log
        zbs insights --json
        for key in st dc s; do git config --local "alias.$key" log; done
        zbs insights --json
    """

    text = subprocess.check_output(
        ["zsh", "-dfc", script], cwd=repo, env=mac_env, text=True
    )

    capabilities, before, overridden, after = text.splitlines()
    flags = set(capabilities.split())
    assert {
        alias for op in workflow.OPERATIONS if not op.suggest for alias in op.aliases
    } <= flags
    assert {"git-" + name for name in workflow.GIT_ALIASES} <= flags
    assert set(insights.TOOL_TIPS) == {tool for tool, _ in workflow.TOOLS.values()}
    assert json.loads(before)["recognized"] == 30
    report = json.loads(overridden)
    assert report["recognized"] == 18
    assert all("git diff" not in row["steps"] for row in report["workflows"])
    assert {row["alias"] for row in report["shortcuts"]} == {"gs", "gds"}
    assert json.loads(after)["recognized"] == 0 and not json.loads(after)["workflows"]


@pytest.mark.skipif(sys.platform != "darwin", reason="Apple system Python")
def test_system_python_handles_wal_and_commented_config(local):
    path = history(local, ["git status"])
    config = local.home / ".config/atuin/config.toml"
    config.parent.mkdir()
    config.write_text(
        '# db_path = "~/unused.db"\nhistory_filter = [\n  "^private",\n]\n'
    )
    env = {"HOME": str(local.home), "PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"}

    def run_report(*args):
        return subprocess.run(
            ["/usr/bin/python3", "-B", "-m", "zbs", *args, "insights", "--json"],
            cwd=local.root / "src",
            env=env,
            text=True,
            capture_output=True,
            timeout=15,
        )

    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA journal_mode=wal")
        db.execute("INSERT INTO history SELECT * FROM history")
        db.commit()
        db.execute("INSERT INTO history SELECT * FROM history")
        active = run_report()
        db.rollback()
    closed = run_report()
    loop = local.home / "private-loop"
    loop.symlink_to(loop)
    invalid = run_report("--source", str(loop))

    for report in (active, closed):
        assert report.returncode == 0 and json.loads(report.stdout)["commands"] == 2
    # The macOS Python launcher can emit a warning before the CLI starts.
    assert invalid.returncode == 1 and invalid.stderr == closed.stderr
    assert "private-loop" not in invalid.stderr and "Traceback" not in invalid.stderr
    assert (
        json.loads(invalid.stdout)["code"] == "source"
        and "private" not in invalid.stdout
    )


def test_explicit_shell_capabilities_required_for_verified_output(
    local, monkeypatch, capsys
):
    history(local, ["git status", "uv run pytest"] * 6)
    monkeypatch.setenv("ZBS_INSIGHTS_SHELL", "v2 gs free-pyt")

    data = insights.analyze(local, 30)
    insights.show(data)

    text = capsys.readouterr().out
    assert "new Zsh tab" in text and "Verified shortcuts" not in text
    assert not data["shell_checked"] and not data["potential_characters_saved"]
    assert all(
        r["status"] == "unverified"
        for r in data["shortcuts"] + data["suggested_aliases"]
    )


def test_ideas_savings_separate_from_verified_total(local, capsys):
    history(local, ["uv run pytest"] * 6)

    data = insights.analyze(local, 30)
    insights.show(data)

    assert "60 characters" in capsys.readouterr().out
    assert data["suggested_aliases"][0]["characters_saved"] == 60
    assert data["potential_characters_saved"] == 0


@pytest.mark.parametrize(
    "key",
    [
        "ATUIN_HOME",
        "ATUIN_CONFIG_DIR",
        "ATUIN_DATA_DIR",
        "ATUIN_DB_PATH",
        "XDG_CONFIG_HOME",
        "XDG_DATA_HOME",
        "ZBS_ATUIN_DB",
    ],
)
def test_literal_tilde_profile_does_not_open_another_database(
    local, monkeypatch, capsys, key
):
    history(local, ["git status"])
    alternate = local.home / "alternate"
    create_history(
        alternate / "data/history.db",
        [(time.time_ns(), "s", "git status", 0, None, 1)] * 6,
    )
    (alternate / "config.toml").write_text('db_path = "data/history.db"')
    monkeypatch.setenv(key, "~/alternate")

    status = cli.main(["insights", "--json"])

    result = json.loads(capsys.readouterr().out)
    assert status == 1 and result["code"] == "location"


def test_global_aliases_and_shadowed_cd_block_verified_tips(mac, mac_env):
    _, home, repo, _ = mac
    history(
        Workspace(repo, home),
        ["git status", "git switch topic", "cd ..", "git diff"] * 6,
    )
    (home / ".gitconfig").write_text(
        (repo / "dot_config/git/aliases.gitconfig").read_text()
    )
    shutil.copytree(repo / "dot_config/zsh", home / ".config/zsh", dirs_exist_ok=True)
    script = """
        source ~/.config/zsh/aliases.zsh
        source ~/.config/zsh/git-aliases.zsh
        source ~/.config/zsh/git-functions.zsh
        zbs insights --json
        alias -g st='branch' gco='echo fake'
        alias cd='echo fake'
        zbs insights --json
    """

    output = subprocess.check_output(
        ["zsh", "-dfc", script], cwd=repo, env=mac_env, text=True
    )

    before, after = map(json.loads, output.splitlines())
    assert {r["alias"] for r in before["shortcuts"]} == {"gs", "..", "gco", "gd"}
    assert [r["alias"] for r in after["shortcuts"]] == ["gd"]


def test_disabled_aliases_are_not_a_conflict(mac, mac_env):
    _, home, repo, _ = mac
    history(Workspace(repo, home), ["uv run pytest"] * 6)
    script = """
        source ./dot_config/zsh/aliases.zsh
        unsetopt aliases
        zbs insights --json
    """

    output = subprocess.check_output(
        ["zsh", "-dfc", script], cwd=repo, env=mac_env, text=True
    )

    assert json.loads(output)["empty_reason"] == "unavailable"


def test_compare_is_explicit_and_never_links_periods(local, monkeypatch, capsys):
    now = 55 * atuin.DAY
    monkeypatch.setattr(insights.time, "time_ns", lambda: now)
    boundary = now - 7 * atuin.DAY
    path = local.home / ".atuin/data/history.db"
    create_history(
        path,
        [
            (boundary - 7 * atuin.DAY - 1, "s", "gs", 0, None, 1),
            *((boundary - 1, f"s{i}", "gs", 0, None, 1) for i in range(6)),
            *(
                (boundary, f"s{i}", "git diff private-file", 0, None, 1)
                for i in range(6)
            ),
            *((boundary + 1, "s", "git status", 0, None, 1) for _ in range(5)),
            (now, "s", "gs", 0, None, 1),
        ],
    )

    default = insights.analyze(local, 7)
    assert cli.main(["insights", "--days", "7", "--compare", "--json"]) == 0
    output = capsys.readouterr().out
    result = json.loads(output)
    comparison = result.pop("comparison")
    assert result == default
    assert result["commands"] == 12 and not result["workflows"]
    assert comparison["previous_commands"] == 6
    row = next(r for r in comparison["adoption"] if r["aliases"] == ["gs"])
    assert (row["previous_uses"], row["previous_total"]) == (6, 6)
    assert (row["uses"], row["total"], row["rare"]) == (1, 6, True)
    assert row["estimated_characters_saved"] == 8 and "private" not in output
    assert cli.main(["insights", "--days", "7", "--compare"]) == 0
    assert "6/6 → 1/6 · rarely used" in capsys.readouterr().out


def test_duration_and_active_days_outrank_a_single_burst(local, monkeypatch):
    now = 60 * atuin.DAY
    monkeypatch.setattr(insights.time, "time_ns", lambda: now)
    path = local.home / ".atuin/data/history.db"
    second = 10**9
    entries = []
    for day in range(1, 7):
        start = now - day * atuin.DAY
        entries.extend(
            [
                (start, "long", "pytest", 0, None, 1),
                (start + 1807 * second, "long", "git status", 0, None, 1),
            ]
        )
    entries.extend(
        (now - 100 + i, "burst", cmd, 0, None, 1)
        for i, cmd in enumerate(["git diff", "git add"] * 20)
    )
    create_history(path, entries)
    with closing(sqlite3.connect(path)) as db:
        db.execute("ALTER TABLE history ADD COLUMN duration INTEGER")
        db.execute(
            "UPDATE history SET duration=? WHERE command='pytest'", (1800 * second,)
        )
        db.commit()

    report = insights.analyze(local, 7)

    assert report["workflows"][0] == {"steps": ["pytest", "git status"], "count": 6}
    row = report["workflow_details"][0]
    assert row["median_gap_seconds"] == 7 and not row["estimated_gap"]
    assert row["active_days"] == 6 and row["confidence"] == 1 and row["lift"] > 1
    assert report["workflow_details"][1]["estimated_gap"]


def test_overlapping_commands_do_not_form_a_workflow():
    records = [(1, b"s", b"git diff", 20), (10, b"s", b"git status", 1)]
    assert not workflow.count_records(records, set()).sequences


def test_comparison_excludes_picker_and_option_forms(local, capsys):
    history(local, ["gco", "gco -c topic", "gcm", "gco topic"] * 6)

    result = insights.analyze(local, 7, compare=True)
    insights.show(result)

    (row,) = result["comparison"]["adoption"]
    assert row["aliases"] == ["gco"] and row["uses"] == row["total"] == 6
    assert "— → 6/6" in capsys.readouterr().out


@pytest.mark.parametrize(
    "steps,tip",
    [(["npm test", "npm run build"], True), (["git add", "git push"], False)],
)
def test_task_suggestions_require_repeatable_checks(local, steps, tip, capsys):
    now = time.time_ns()
    create_history(
        local.home / ".atuin/data/history.db",
        [
            (now - day * atuin.DAY + i, "session", command, 0, None, 1)
            for day in range(1, 7)
            for i, command in enumerate(steps)
        ],
    )

    insights.show(insights.analyze(local, 7))

    assert ("project task" in capsys.readouterr().out) is tip
