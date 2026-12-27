# zbs v0.5.0

Choose a color palette across your apps, measure shell startup, compare
shortcut use and see how much space your development caches take up.

## Try the new commands

- [`zbs theme`](guide.md#choose-colors) previews Catppuccin Mocha, Macchiato,
  Frappé and Latte. Choose which apps to include. The selection stays on
  this Mac. Use `zbs theme latte --preview` to see the plan without writing files.
- [`zbs bench`](guide.md#measure-startup) times the first Zsh input and CLI
  startup, then compares medians with your last run. Each sample runs your
  shell startup files. Add `--no-save` to keep your previous baseline.
- [`zbs insights --days 7 --compare`](insights.md#compare-shortcut-use)
  compares two weeks of local Atuin history. Repeated workflows now show
  active days and typical gaps between commands.
- [`zbs cleanup --scan`](guide.md#review-disk-usage) estimates cache and
  old backup sizes without deleting anything. Run `zbs cleanup` to choose
  folders to move to Trash. Docker image removal is optional, separate
  and permanent.

## Recovery and privacy

zbs rechecks recovery plans after confirmation and stops if inputs changed.
After you undo a file operation, you can roll back the update when the
files and settings match the updated state again. The publication checks
also cover private local settings and additional shell history paths.
The [Homebrew audit](security.md#homebrew) explains missing or invalid
reports and retries transient OSV connection failures once.

## Upgrade from v0.4.0

1. Close VS Code. From your zbs checkout, run `zbs update --check --channel stable`.
2. Run `zbs update --channel stable`. Review the revision and file changes
   before confirming. The update keeps Mocha as the default palette.
3. Open a new terminal tab and run `zbs doctor`. For a different palette,
   open **Settings → Appearance**. The iTerm2 profile name stays **Mocha**.

For older installations, check the [upgrade guide](maintenance.md).
See [update recovery](maintenance.md#if-the-update-stops) to restore the
previous revision and settings.

[Previous release](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.4.0)
