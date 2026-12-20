# zbs v0.3.0

Use zbs on a Mac you already work on. Start with a local scan, choose the
tools to keep and review each replacement. After installation you can
separate personal edits from shared settings and preview the next update.

## Highlights

- Run `./install.sh onboard --scan` in a trusted checkout for suggestions
  without installing anything. Use `zbs onboard` for the guided setup.
- Choose from 23 components. Eleven new stacks cover mobile, server and
  infrastructure work.
- Use `zbs status`, `zbs diff`, `zbs sync` and `zbs edit` to review a change
  and decide where to save it.
- Check a stable release or the main branch before you trust its templates.
  Keep a rollback point for the latest update.

## New development stacks

The [stack guide](stacks.md) covers Ruby, iOS, Android, JVM, Flutter,
.NET, PHP, DevOps, Elixir, Lua and Zig. Select editors separately.
Check **Skip** and **At risk** in the plan. If a startup file provides
access to an SDK, preserve the required commands before you replace it.
Some stacks need separate tools, licenses or SDK setup.

## Onboarding and migration

[Discovery](onboarding.md) checks local tools, installation records and
configuration paths. You can change the suggestions. Select individual
VS Code preferences, extensions and Homebrew items to keep. Import starts
with an empty selection. Skipping import still permits file replacement.
Review the plan before you select **Install**.

Keep shell framework setup and Git identity under your control. The wizard
does not execute your startup files or migrate their contents. Resolve
conflicting file owners and links before you continue.

## Configuration management

Use `zbs local` to create the [personal settings directory](configuration.md#local-settings).
Keep shell commands in `shell.zsh`, Git options in `git.config`, VS Code
settings in `vscode.json` and software lists in `packages.txt` and
`extensions.txt`. These files stay outside the shared source.

Try `zbs sync vscode` after you change a setting in the editor. Review the
keys to save. If both copies changed the same key, use `zbs edit vscode`
to resolve the conflict. Check `zbs diff` afterwards.

## Updates and recovery

Use `zbs update --check --diff` to inspect the source. With the new updater,
choose `--channel stable` or `--channel main`. Confirm the source revision
before rendering and the file plan before applying it. New optional
components stay off. This release requires no component renames or file moves.

Use `zbs recover` after an interruption. Use `zbs update --rollback` to
reverse the last eligible update. A [file restore](install.md#restore-a-backup)
does not switch revisions. Neither operation removes installed software.

## Security and privacy

The discovery scan does not read command history. [Workflow insights](insights.md)
still uses local Atuin history only on request. The [shared assistant skill](configuration.md#coding-assistants)
can explain the report. Review counts and command patterns before sharing
them. Use a private terminal for detailed diffs.

## Improvements and fixes

- Reuse more SDKs managed by mise, asdf and FVM. Warn about startup files
  that can affect existing tools.
- Check the approved inputs again before applying changes. Keep local
  edits visible when you remove components.
- Preserve private directory permissions, Git exclusions and the rollback
  point across repeat operations. Keep relative Git includes in place.
- Find setup, stack and recovery commands in the [offline cheatsheet](keys.html).

## Upgrade from v0.1.0 or v0.2.0

The old updater stops when it detects the changed component catalog.

1. Close VS Code. Back up your source, selection, managed files and personal
   settings. Review local changes.
2. Follow the [first transition procedure](maintenance.md#first-transition-to-the-new-updater).
   Verify the revision and fast-forward the trusted checkout.
3. Review `./install.sh status` and `./install.sh diff`. Use `./install.sh sync`
   to apply the files you choose. The manual transition has no automatic
   source rollback.
4. Open a new tab. Run `zbs plan` and `zbs doctor`. Use `zbs apply` separately
   to install missing software.

## Compatibility and known limitations

- macOS with Python 3.9 or later. Use Apple silicon for a full installation.
  Some Homebrew packages on Intel require source builds or can fail.
  See [prerequisites](install.md#before-installation).
- Guided setup needs chezmoi. Use the manual installer to review its
  installation separately. Detection of custom editor profiles and SDK
  layouts is limited.

[Previous release](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.2.0)
