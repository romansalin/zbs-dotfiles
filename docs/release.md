# zbs v0.2.0

## Workflow insights

Run `zbs insights` in a project to see which shortcuts could save you the
most typing. The report checks the current Zsh and Git definitions. It ranks
up to three verified shortcuts and shows how often you used each one.
It also lists repeated command sequences and new alias ideas.

- Use `zbs insights --days 7` for a week of local Atuin history.
- Use `zbs insights --json` for the [versioned report](insights-json.md).
- Ask [Codex or Claude Code](insights.md#ask-an-assistant) to explain the report.
  The assistant can see usage counts and known command patterns.
  The report excludes raw history, paths and argument values.

The analysis runs on request. It does not change your aliases or upload history.
See [Workflow insights](insights.md) for examples and limits.

## Other changes

- Enter `zbs` to open the [main menu](guide.md#main-menu).
  Use `zbs setup` to change the component selection.
- The shell includes jq for JSON and yq for YAML.
- Select [containers](install.md#containers) for Docker CLI and Compose.
  Select VS Code as well to install Container Tools.
  Supply your own engine. Use `zbs doctor --deep` to check a local one.
- The [cheatsheet](keys.html) includes the new commands and examples.

## Upgrade from v0.1.0

The component list changed. `zbs update` stops before it changes the checkout.

1. Close VS Code. Run `zbs update --diff` and review the changes.
2. If the only stop reason is the new component list, follow the
   [manual update procedure](maintenance.md#if-the-update-stops).
   Resolve any local file changes before you continue.
3. In the updated checkout, run `./install.sh`. Check the selected components
   and the software preview. Confirm the installation to update the files
   and install missing packages.
4. Open a new Zsh tab to load the shortcut checks. Run `zbs doctor`.

The installer backs up managed files. Restoring a backup does not remove
installed software or change the Git revision.

## Dependency advisories

- [yq through 4.55.1](https://www.tenable.com/cve/CVE-2026-155915) can generate
  unsafe Lua from untrusted input. Do not execute Lua generated from untrusted
  files. The examples in this release read YAML without generating Lua.
- [Gitleaks through 8.30.1](https://osv.dev/vulnerability/CVE-2026-124039) can
  create report files with overly broad permissions. The zbs scan requests
  redaction and reads the report from standard output.

Homebrew versions vary by machine. Review the [audit coverage](security.md)
and run `zbs audit` to check installed formulae.

[Installation](install.md) · [Recovery](install.md#restore-a-backup) ·
[Previous release](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.1.0)
