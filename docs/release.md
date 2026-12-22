# zbs v0.4.0

Type `git ch` and press **↑** to recall a matching command. Press **↓** for
a newer match. On an empty line, the arrows browse the full Zsh history.
**Ctrl R** still opens Atuin.

## Edit commands in Zsh

- In iTerm2 Mocha, use **⌥←** and **⌥→** to move by word or path segment.
  Use **⌘←** and **⌘→** to jump to the start or end of the line.
- **⌥Backspace** cuts the previous word. **⌘Backspace** cuts the entire
  line even when the cursor is in the middle. **Ctrl Y** pastes it back.
- Press **Ctrl X** then **Ctrl E** to edit a long command in your editor.
  Save and close the editor to return to the prompt.
- Type `zbs` followed by a space and press **Tab** to complete commands.
  Try it after `zbs sync` for components or `zbs update --` for options.
  **Shift Tab** cycles backward through the choices.

See the [Zsh guide](guide.md#edit-a-command) for keyboard alternatives.

## Find shortcuts

Open `zbs keys` and select **Terminal** for editing, history, processes and
navigation. Select **macOS** for Finder and clipboard commands. Copy shell
pipelines such as `git diff | pbcopy` with one click.

## Upgrade from v0.3.0

1. Run `zbs update --channel stable`. Review the revision and the file plan
   before approving the update. No new packages are required.
2. Review the new `~/.config/zsh/interactive.zsh` module and the matching
   `~/.zshrc` change together. Keep personal overrides in
   `~/.config/zbs/local/shell.zsh`.
3. Select the Mocha profile in iTerm2 and open a new tab. Run `zbs doctor`.

Mocha now defines its own keyboard map. It replaces the map inherited
from Default and sends these keystrokes to all terminal applications.
Review any custom bindings before updating.

For v0.1.0 or v0.2.0, follow the [first transition procedure](maintenance.md#first-transition-to-the-new-updater).

## For contributors

Automatic checks run a shorter test suite on Apple silicon and Intel.
Use **Actions → zbs checks → Run workflow** for the full suite.
See the [testing guide](CONTRIBUTING.md#test-the-repository).

[Previous release](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.3.0)
