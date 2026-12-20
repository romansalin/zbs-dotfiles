"""CI checks for the public Python and Neovim pins. Run with Python 3.11+."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
NVIM = ROOT / "dot_config/nvim"


def read_pins(directory=NVIM):
    lock = json.loads((directory / "lazy-lock.json").read_text())
    pins = {name: item["commit"] for name, item in lock.items()}
    if any(not re.fullmatch("[0-9a-f]{40}", commit) for commit in pins.values()):
        raise ValueError("Invalid Neovim commit.")
    bootstrap = (directory / "init.lua").read_text()
    if f'local pinned = "{pins["lazy.nvim"]}"' not in bootstrap:
        raise ValueError("The lazy.nvim bootstrap and lock file disagree.")
    return pins


def plugins():
    pins = read_pins()
    data = json.dumps({"queries": [{"commit": sha} for sha in pins.values()]}).encode()
    request = Request(
        "https://api.osv.dev/v1/querybatch",
        data=data,
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=60) as response:
        results = json.load(response)["results"]
    if not isinstance(results, list) or len(results) != len(pins):
        raise ValueError("Incomplete OSV batch response.")
    issues = []
    for name, result in zip(pins, results):
        if not isinstance(result, dict) or set(result) - {"vulns", "next_page_token"}:
            raise ValueError("Unexpected OSV response.")
        if result.get("next_page_token"):
            raise ValueError(
                f"Incomplete OSV results for {name}. Check the remaining pages."
            )
        vulns = result.get("vulns", [])
        if not isinstance(vulns, list):
            raise ValueError("Invalid OSV vulnerability list.")
        issues.extend(f"{name} {pins[name]} {v['id']}" for v in vulns)
    print(f"Queried OSV for {len(pins)} Neovim commits.")
    return issues


def python_packages():
    import tomllib

    lock = ROOT / "uv.lock"
    packages = tomllib.loads(lock.read_text())["package"]
    expected = set()
    for pkg in packages:
        if pkg["source"] == {"editable": "."} and pkg["name"] == "zbs-dotfiles":
            continue
        if pkg["source"] != {"registry": "https://pypi.org/simple"}:
            raise ValueError("Unsupported dependency source in uv.lock.")
        expected.add((pkg["name"], pkg["version"]))

    scan = subprocess.run(
        [
            "osv-scanner",
            "scan",
            "source",
            "--no-resolve",
            "--format=json",
            "--all-packages",
            "--verbosity",
            "error",
            "-L",
            str(lock),
        ],
        text=True,
        capture_output=True,
        timeout=180,
        check=False,
    )
    if scan.stderr.strip() or scan.returncode not in (0, 1):
        raise ValueError(
            f"OSV-Scanner error (exit {scan.returncode}): {scan.stderr.strip()}"
        )
    checked, issues = set(), []
    for result in json.loads(scan.stdout)["results"]:
        for item in result["packages"]:
            pkg = item["package"]
            if pkg["ecosystem"] == "PyPI":
                checked.add((pkg["name"], pkg["version"]))
            for vuln in item.get("vulnerabilities", []):
                issues.append(f"{pkg['name']} {pkg['version']} {vuln['id']}")
    if not expected or not expected <= checked or (scan.returncode and not issues):
        raise ValueError(
            f"Incomplete uv.lock scan. Missing packages: {sorted(expected - checked)}"
        )
    print(f"Checked {len(expected)} Python package versions.")
    return issues


def main():
    checks = {"uv": python_packages, "nvim": plugins}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=checks)
    args = parser.parse_args()
    try:
        issues = checks[args.target]()
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        subprocess.SubprocessError,
    ) as exc:
        print(f"Dependency scan failed: {exc}", file=sys.stderr)
        return 1
    for issue in issues:
        print(f"Advisory: {issue}")
    return int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
