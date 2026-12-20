"""CI dependency checks use local substitutes for advisory services."""

import io
import json
import subprocess
from unittest.mock import Mock

import pytest
import tomllib

from check_locks import NVIM, ROOT, plugins, python_packages, read_pins


def test_bootstrap_matches_checked_in_lock(tmp_path):
    (tmp_path / "lazy-lock.json").write_bytes((NVIM / "lazy-lock.json").read_bytes())
    (tmp_path / "init.lua").write_text('local pinned = "' + "a" * 40 + '"')

    with pytest.raises(ValueError, match="disagree"):
        read_pins(tmp_path)

    assert "lazy.nvim" in read_pins()


def test_batch_query_contains_only_commits(monkeypatch):
    pins = read_pins()
    results = [{} for _ in pins]
    results[-1] = {"vulns": [{"id": "TEST"}]}
    fetch = Mock(return_value=io.BytesIO(json.dumps({"results": results}).encode()))
    monkeypatch.setattr("check_locks.urlopen", fetch)

    issues = plugins()

    assert issues == [f"{list(pins)[-1]} {list(pins.values())[-1]} TEST"]
    request = fetch.call_args.args[0]
    assert json.loads(request.data) == {
        "queries": [{"commit": sha} for sha in pins.values()]
    }
    assert fetch.call_args.kwargs["timeout"] > 0


@pytest.mark.parametrize(
    "results", [[], [{"next_page_token": "more"}], [{"error": "bad"}]]
)
def test_partial_plugin_response_fails(monkeypatch, results):
    monkeypatch.setattr("check_locks.read_pins", lambda: {"lazy.nvim": "a" * 40})
    fetch = Mock(return_value=io.BytesIO(json.dumps({"results": results}).encode()))
    monkeypatch.setattr("check_locks.urlopen", fetch)

    with pytest.raises(ValueError):
        plugins()

    assert fetch.call_count == 1


@pytest.mark.parametrize("fault", ["error", "partial", "advisory", "none"])
def test_require_all_registry_versions(monkeypatch, fault):
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    packages: list[dict[str, object]] = [
        {"package": {"name": p["name"], "version": p["version"], "ecosystem": "PyPI"}}
        for p in lock["package"]
        if "registry" in p["source"]
    ]
    if fault == "partial":
        packages.pop()
    if fault == "advisory":
        packages[0]["vulnerabilities"] = [{"id": "TEST"}]
    data = json.dumps({"results": [{"packages": packages}]})
    scan = Mock(
        return_value=subprocess.CompletedProcess(
            [],
            int(fault == "advisory"),
            stdout=data,
            stderr="database unavailable" if fault == "error" else "",
        )
    )
    monkeypatch.setattr("check_locks.subprocess.run", scan)

    if fault in ("partial", "error"):
        with pytest.raises(ValueError):
            python_packages()
    else:
        issues = python_packages()
        assert bool(issues) == (fault == "advisory")

    assert scan.call_args.args[0][-1] == str(ROOT / "uv.lock")
