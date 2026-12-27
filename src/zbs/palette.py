"""Catppuccin colors from https://catppuccin.com/palette/ in a fixed role order."""

import json
import re

NAMES = {
    "mocha": "Mocha",
    "macchiato": "Macchiato",
    "frappe": "Frappé",
    "latte": "Latte",
}
ROLES = "rosewater pink mauve red peach yellow green teal blue text subtext1 subtext0 surface2 surface1 surface0 base".split()
COLORS = {
    "mocha": "f5e0dc f5c2e7 cba6f7 f38ba8 fab387 f9e2af a6e3a1 94e2d5 89b4fa cdd6f4 bac2de a6adc8 585b70 45475a 313244 1e1e2e",
    "macchiato": "f4dbd6 f5bde6 c6a0f6 ed8796 f5a97f eed49f a6da95 8bd5ca 8aadf4 cad3f5 b8c0e0 a5adcb 5b6078 494d64 363a4f 24273a",
    "frappe": "f2d5cf f4b8e4 ca9ee6 e78284 ef9f76 e5c890 a6d189 81c8be 8caaee c6d0f5 b5bfe2 a5adce 626880 51576d 414559 303446",
    "latte": "dc8a78 ea76cb 8839ef d20f39 fe640b df8e1d 40a02b 179299 1e66f5 4c4f69 5c5f77 6c6f85 acb0be bcc0cc ccd0da eff1f5",
}
TARGETS = {
    "iterm": "Library/Application Support/iTerm2/DynamicProfiles/Mocha.json",
    "starship": ".config/starship.toml",
    "nvim": ".config/nvim/lua/plugins/theme.lua",
    "vscode": "Library/Application Support/Code/User/settings.json",
    "zbs": None,
}
SOURCES = {
    TARGETS[app]: f"scripts/themes/{name}"
    for app, name in (
        ("iterm", "Mocha.json"),
        ("starship", "starship.toml"),
        ("nvim", "theme.lua"),
    )
}


def colors(flavour):
    return dict(zip(ROLES, COLORS[flavour].split()))


def rgb(value):
    return ";".join(map(str, bytes.fromhex(value)))


def validate(choices):
    if not isinstance(choices, dict) or any(
        app not in TARGETS or not isinstance(name, str) or name not in NAMES
        for app, name in choices.items()
    ):
        raise ValueError("Check application and palette names in theme.json.")
    return choices


def render(app, flavour, shared):
    if flavour == "mocha":
        return shared
    if app == "vscode":
        return shared.replace(
            '"workbench.colorTheme": "Catppuccin Mocha"',
            f'"workbench.colorTheme": "Catppuccin {NAMES[flavour]}"',
        )
    if app == "nvim":
        return shared.replace('flavour = "mocha"', f'flavour = "{flavour}"')
    target = colors(flavour)
    mapping = {value: target[role] for role, value in colors("mocha").items()}
    if app == "starship":
        return re.sub(r"(?<=#)[0-9a-f]{6}\b", lambda m: mapping.get(m[0], m[0]), shared)
    if app != "iterm":
        raise ValueError("Unknown theme target.")
    data = json.loads(shared)
    profile = data["Profiles"][0]
    channels = ("Red Component", "Green Component", "Blue Component")
    for key, color in profile.items():
        if key.endswith(" Color"):
            original = bytes(round(color[ch] * 255) for ch in channels).hex()
            if original in mapping:
                for ch, value in zip(channels, bytes.fromhex(mapping[original])):
                    color[ch] = value / 255
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
