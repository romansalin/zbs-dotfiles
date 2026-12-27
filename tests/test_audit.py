"""Offline checks for CLI output and scanner result handling."""

import json
import subprocess
from unittest.mock import Mock

import pytest

from zbs import audit, cli
from zbs.workspace import Workspace


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setattr(Workspace, "require_repository", lambda _: None)
    monkeypatch.setattr(
        audit, "publication_paths", lambda name: audit.Result(name, "PASS", "OK")
    )
    return Workspace(tmp_path, tmp_path / "home")


def response(output="", code=0, stderr=""):
    return subprocess.CompletedProcess([], code, stdout=output, stderr=stderr)


def test_offline_audit_runs_only_redacted_scans(ws, monkeypatch, capsys):
    execute = Mock(
        side_effect=[response("[]"), response(), response("[]"), response("false")]
    )
    monkeypatch.setattr(audit, "execute", execute)

    status = audit.audit(ws, True, True)

    result = json.loads(capsys.readouterr().out)
    assert status == 0 and result["ok"] and result["scope"] == "secrets"
    assert result["counts"]["PASS"] == 3
    files, objects, history, shallow = execute.call_args_list
    assert "--missing=print" in objects.args
    assert all(call.kwargs["offline"] for call in execute.call_args_list)
    assert files.args[:2] == ("gitleaks", "dir")
    assert history.args[:2] == ("gitleaks", "git")
    assert "--log-opts=--all --full-history -m" in history.args
    assert all(
        "--redact" in call.args and "42" in call.args for call in [files, history]
    )
    assert shallow.args[0] == "git"


def test_audit_identifies_partial_history(ws, monkeypatch, capsys):
    execute = Mock(
        side_effect=[response("[]"), response(), response("[]"), response("true")]
    )
    monkeypatch.setattr(audit, "execute", execute)

    status = audit.audit(ws, True)

    assert status == 1
    assert "INCOMPLETE" in capsys.readouterr().out


def test_failed_source_resolution_still_returns_json(tmp_path, capsys):
    args = ["--source", str(tmp_path), "audit", "--json"]

    code = cli.main(args)

    assert code == 1
    assert json.loads(capsys.readouterr().out)["counts"]["ERROR"] == 1


def test_full_audit_continues_after_a_finding_and_timeout(ws, monkeypatch, capsys):
    finding = {
        "File": "a.txt",
        "StartLine": 7,
        "RuleID": "rule",
        "Secret": "must stay hidden",
    }
    execute = Mock(
        side_effect=[
            response(json.dumps([finding]), 42),
            response("failure", 1),
            subprocess.TimeoutExpired("brew", 180),
            response("package\n"),
        ]
    )
    monkeypatch.setattr(audit, "execute", execute)
    monkeypatch.setattr(audit, "selected", lambda _: ["shell"])
    monkeypatch.setattr(
        audit, "control", lambda name, *args: audit.Result(name, "PASS", "Enabled.")
    )

    status = audit.audit(ws, False, True)

    output = capsys.readouterr().out
    report = json.loads(output)
    assert status == 1 and not report["ok"]
    assert "must stay hidden" not in output and "a.txt:7" in output
    assert report["counts"] == {
        "PASS": 5,
        "FINDINGS": 1,
        "ERROR": 2,
        "SKIPPED": 1,
        "INFO": 1,
        "INCOMPLETE": 0,
    }
    assert "Timed out" in output
    assert execute.call_args.args == ("brew", "outdated", "--cask", "--greedy")


@pytest.mark.parametrize(
    "result, code, expected",
    [
        ("FileVault is On.", 0, "PASS"),
        ("FileVault is Off.", 0, "FINDINGS"),
        ("Unknown", 0, "INCOMPLETE"),
        ("FileVault is On.", 1, "ERROR"),
    ],
)
def test_control_needs_status_and_text(monkeypatch, result, code, expected):
    monkeypatch.setattr(audit, "execute", Mock(return_value=response(result, code)))
    monkeypatch.setattr(audit, "restricted_host", lambda: False)
    name, *spec = audit.CONTROLS[0]

    outcome = audit.attempt(name, audit.control, *spec)

    assert outcome.status == expected


@pytest.mark.parametrize(
    "fields,code,expected",
    [
        ({}, 0, "PASS"),
        (
            {"findings": [{"vulnerabilities": [], "patched": [{"id": "fixed"}]}]},
            0,
            "PASS",
        ),
        ({"complete": False}, 0, "INCOMPLETE"),
        ({"checked": 0}, 0, "INCOMPLETE"),
        ({"skipped_formulae": ["a"]}, 0, "INCOMPLETE"),
        ({"unscanned_formulae": {"b": "resolution_error"}}, 1, "INCOMPLETE"),
        ({"outdated_without_sbom": ["c"]}, 1, "INCOMPLETE"),
        ({"findings": None}, 0, "ERROR"),
        ({"complete": "true"}, 0, "ERROR"),
        ({}, 1, "ERROR"),
    ],
)
def test_homebrew_coverage(monkeypatch, fields, code, expected):
    data = dict(
        checked=3,
        complete=True,
        skipped_formulae=[],
        unscanned_formulae={},
        outdated_without_sbom=[],
        findings=[],
    )
    data.update(fields)
    execute = Mock(return_value=response(json.dumps(data), code))
    monkeypatch.setattr(audit, "execute", execute)

    result = audit.attempt("Homebrew", audit.formulae)

    assert isinstance(result, audit.Result)
    assert result.status == expected
    assert execute.call_args.args == ("brew", "vulns", "--json")


def test_homebrew_reports_both_open_advisories_and_gaps(monkeypatch):
    data = dict(
        checked=2,
        complete=False,
        skipped_formulae=["other"],
        unscanned_formulae={},
        outdated_without_sbom=[],
        findings=[
            {
                "formula": "sample",
                "version": "1",
                "vulnerabilities": [{"id": "OSV-test", "fixed_versions": ["2"]}],
            }
        ],
    )
    monkeypatch.setattr(
        audit, "execute", Mock(return_value=response(json.dumps(data), 1))
    )

    result = audit.formulae("Homebrew")

    assert isinstance(result, list)
    issues, gaps = result
    assert issues.status == "FINDINGS" and "OSV-test" in issues.details[0]
    assert gaps.status == "INCOMPLETE" and "other" in gaps.details[0]


@pytest.mark.parametrize("stderr,expected", [("", "PASS"), ("OSV error", "INCOMPLETE")])
def test_only_direct_plugin_repositories(ws, monkeypatch, stderr, expected):
    base = ws.home / ".local/share/nvim/lazy"
    (base / "direct/.git").mkdir(parents=True)
    (base / "other/nested/.git").mkdir(parents=True)
    (base / "linked").symlink_to(base / "direct")
    data = {
        "results": [
            {
                "source": {"path": str((base / "direct/.git").resolve())},
                "packages": [{"package": {"commit": "a" * 40}}],
            }
        ]
    }
    execute = Mock(return_value=response(json.dumps(data), stderr=stderr))
    monkeypatch.setattr(audit, "execute", execute)
    monkeypatch.setattr(audit, "selected", lambda _: ["nvim"])
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)

    result = audit.plugins("Neovim", ws)

    assert isinstance(result, audit.Result)
    assert result.status == expected
    assert [p for p in execute.call_args.args if not isinstance(p, str)] == [
        (base / "direct").resolve()
    ]


@pytest.mark.parametrize("data", ["", "null", "{}", "[{}]"])
def test_require_valid_gitleaks_report(monkeypatch, data):
    monkeypatch.setattr(audit, "execute", Mock(return_value=response(data)))

    result = audit.attempt("zbs", audit.secrets, "dir")

    assert isinstance(result, audit.Result)
    assert result.status == "ERROR"


def test_merge_only_secret_and_session_paths(mac):
    cmd, _, repo, _ = mac
    private = [
        "copied/.local/share/atuin/history.db",
        "copied/.local/state/zbs/backups/abc",
        "copied/.config/zbs/local/shell.zsh",
        "copied/.config/zbs/components",
        "copied/Library/Application Support/Code/User/History/id/entry",
        ".gitconfig",
        ".zsh_history",
        ".ssh/id_ed25519",
        ".config/gh/hosts.yml",
        ".codex/auth.json",
        ".claude/projects/local/transcript.jsonl",
        ".aws/credentials",
        ".cache/huggingface/hub/model.bin",
        "private_dot_cache/private_huggingface/hub/model.bin",
        "dot_local/share/atuin/history.db",
        ".local/share/atuin/history.db",
        ".atuin/data/history.db",
        "dot_atuin/data/history.db",
        "private_dot_atuin/private_data/private_history.db-wal",
        "private_dot_local/private_share/private_atuin/private_history.db-wal",
        "private_Library/Application Support/private_Code/User/workspaceStorage/id/state.vscdb",
        "Library/Application Support/Code/private_User/private_globalStorage/storage.json",
        "private_Library/Application Support/private_Code/User/History/id/entry",
    ]
    cmd("git", "switch", "-qc", "side")
    cmd("git", "commit", "-qm", "side", "--allow-empty")
    cmd("git", "switch", "-q", "main")
    cmd("git", "merge", "--no-ff", "--no-commit", "side")
    for name in private:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture")
    (repo / ".gitleaks.toml").write_text(
        '[[rules]]\nid = "sample"\ndescription = "test"\nregex = "ZBS_FIXTURE_[0-9]{8}"\n'
    )
    token = "ZBS_FIXTURE_" + "12345678"
    (repo / "merge.txt").write_text(token + "\n")
    cmd("git", "add", ".")
    staged = cmd("git", "diff", "--cached", "--name-only")
    cmd("git", "add", "-f", *private)
    cmd("git", "commit", "-qm", "merge")
    cmd("git", "rm", "-q", "merge.txt", *private)
    cmd("git", "commit", "-qm", "removed")

    report = cmd("./install.sh", "--audit", "--secrets", "--json", success=False)

    assert all(name not in staged and name in report for name in private)
    assert json.loads(report)["counts"]["FINDINGS"] == 2
    assert "merge.txt:1" in report and token not in report


def test_offline_audit_never_fetches_missing_blobs(mac):
    cmd, home, _, upstream = mac
    old = upstream / "old.txt"
    old.write_text("historical content")
    cmd("git", "add", old.name, cwd=upstream)
    cmd("git", "commit", "-qm", "old", cwd=upstream)
    old.unlink()
    cmd("git", "commit", "-qam", "remove", cwd=upstream)
    cmd("git", "config", "uploadpack.allowFilter", "true", cwd=upstream)
    partial = home / "partial"
    cmd("git", "clone", "-q", "--filter=blob:none", upstream.as_uri(), partial)
    objects = ("git", "rev-list", "--all", "--objects", "--missing=print")
    before = cmd(*objects, cwd=partial)
    assert "\n?" in before

    report = cmd(
        "./install.sh", "--audit", "--secrets", "--json", cwd=partial, success=False
    )

    assert json.loads(report)["counts"]["INCOMPLETE"] == 1
    assert cmd(*objects, cwd=partial) == before
