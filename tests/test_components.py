"""The component selectors and the full installation must agree."""

from itertools import combinations, product

import pytest

from zbs.components import check_exports, extensions, packages, selected, targets
from zbs.snapshots import PROFILE
from zbs.workspace import Workspace

CATALOG = Workspace.locate().components


@pytest.fixture
def ws(tmp_path):
    return Workspace(Workspace.locate().root, tmp_path)


def test_full_profile_matches_manifests(ws):
    groups = selected(ws, "all")

    files = targets(ws, groups)
    ids = extensions(ws, groups)

    assert files == ws.paths
    assert ids == (ws.manifest / "extensions.txt").read_text().splitlines()


def component_cases(optional):
    # Cover each pair in all four states, with and without the VS Code gate.
    others = [name for name in optional if name != "vscode"]
    for size in (0, 1, 2, len(others) - 2, len(others) - 1, len(others)):
        for subset in combinations(others, size):
            yield set(subset)
            yield {*subset, "vscode"}


def test_component_coverage_is_quadratic(ws):
    optional = list(ws.components.keys() - {"shell"})

    cases = list(component_cases(optional))

    assert len(cases) <= 2 * len(optional) ** 2
    for a, b in combinations(optional, 2):
        assert {(a in case, b in case) for case in cases} == set(
            product((False, True), repeat=2)
        )


def test_component_combinations(ws):
    optional = [name for name in ws.components if name != "shell"]
    for case in component_cases(optional):
        wanted = ["shell", *(name for name in optional if name in case)]

        groups = selected(ws, ",".join(wanted))
        files = targets(ws, groups)
        tools = {name for _, name, _, _ in packages(ws, groups)}
        ids = set(extensions(ws, groups))

        assert groups == wanted
        assert ".zshrc" in files and {"chezmoi", "jq", "yq"} <= tools
        assert bool(ids) == ("vscode" in wanted)
        assert ("vadimcn.vscode-lldb" in ids) == (
            "vscode" in wanted and bool({"rust", "cpp"}.intersection(wanted))
        )
        for name in optional:
            spec = ws.components[name]
            for path in spec.get("paths", []):
                assert any(p == path or p.startswith(path + "/") for p in files) == (
                    name in wanted
                )
            for section in (spec, spec.get("conditional", {})):
                for package in [
                    *section.get("packages", []),
                    *section.get("casks", {}),
                ]:
                    assert (package in tools) == (name in wanted)
            for ext in spec.get("extensions", []):
                assert (ext in ids) == ("vscode" in wanted and name in wanted)


@pytest.mark.parametrize("name", [name for name in CATALOG if name != "shell"])
def test_shell_excludes_optional_components(ws, name):
    spec = ws.components[name]
    groups = selected(ws, "shell")

    files = targets(ws, groups)
    brews = {pkg for _, pkg, _, _ in packages(ws, groups)}

    assert not brews.intersection(spec.get("packages", []))
    assert not any(
        path.startswith(prefix) for prefix in spec.get("paths", []) for path in files
    )


@pytest.mark.parametrize(
    "name",
    [
        name
        for name, spec in CATALOG.items()
        if name != "vscode" and spec.get("extensions")
    ],
)
def test_extensions_follow_language_selection(ws, name):
    groups = selected(ws, f"vscode,{name}")

    ids = set(extensions(ws, groups))

    assert ids.issuperset(ws.components[name]["extensions"])
    assert ("vadimcn.vscode-lldb" in ids) == (name in ("rust", "cpp"))


def test_profile_persists_across_runs(ws):
    profile = ws.home / PROFILE
    profile.parent.mkdir(parents=True)
    profile.write_text("shell,vscode,go\n")

    result = selected(ws)

    assert result == ["shell", "vscode", "go"]


def test_invalid_component_fails_before_installation(ws):
    with pytest.raises(ValueError, match="Invalid components"):
        selected(ws, "shell,unknown")

    assert not (ws.home / PROFILE).exists()


def test_legacy_cli_cannot_install_conditional_packages(ws):
    # v0.2.0 reads only top-level packages and casks. Its full Brewfile
    # comparison runs before inventory and must reject this catalog.
    guarded = {
        "rbenv",
        "ruby-build",
        "swiftlint",
        "android-studio",
        "android-platform-tools",
        "openjdk@21",
        "flutter",
    }
    check_exports(ws)
    for spec in ws.components.values():
        spec.pop("conditional", None)

    visible = {name for _, name, *_ in packages(ws, ws.components)}
    assert not visible.intersection(guarded)
    with pytest.raises(ValueError, match="Brewfile differs"):
        check_exports(ws)
