# Update zbs

[User guide](guide.md) · [Installation](install.md) ·
[Recovery](install.md#restore-a-backup)

## First update with personal settings

If your version has no `zbs local` command, update zbs **before** you
create `~/.config/zbs/local/vscode.json`. Then use `zbs local` and
[apply your preferences](configuration.md#local-settings).

An older installer cannot see a pre-existing `vscode.json` in its temporary
preview. If you already have that file, keep it in place and do this once.

1. Close VS Code. In the zbs source, check `git status` and `chezmoi status`.
   Save any changes before you continue.
2. Enter `zbs update` to fetch the revision. Review it and **cancel** the
   installation. If you trust the revision, advance only the source with
   `git merge --ff-only --no-overwrite-ignore '@{upstream}'`.
3. Run `./install.sh plan` and `./install.sh apply` from the updated source.
   The new installer reads your local file for both operations.

If the old installer already stopped with **Personal change detected** for
VS Code, check `chezmoi verify --include=files,symlinks` and review the saved
selection and current files. Only if they match what you want, use
`./install.sh --recover --dismiss` to keep the files and discard the pending
operation. The backup remains available. Otherwise follow the
[recovery procedure](install.md#if-a-restore-stops).

## Update the configuration

The command `zbs update` uses the upstream branch of your zbs source.
It keeps the component selection and [personal settings](configuration.md#local-settings)
for this Mac. Apply pending edits to `vscode.json` with `zbs apply` first.
It does not install packages, extensions or plugins.

1. Close applications that can change the target files.
2. Enter `zbs update`.
3. Examine the commit list and the file summary.
4. To cancel, press **Return** at the confirmation prompt.
5. For a full diff, enter `zbs update --diff`.
6. If you trust the revision, select **Update** and press **Enter**.
7. Open a new terminal tab.
8. Enter `zbs doctor`.
9. Enter `zbs plan` to identify new dependencies.

The local status check disables the Git file system monitor. The preview
fetches remote references with your configured Git transport. Use a trusted
remote and Git configuration, including any credential helpers and hooks.
After confirmation, zbs saves a backup before it advances the branch.
zbs then applies the selected files with chezmoi.
The backup does not move the Git branch to its previous commit.

## If the update stops

- If there is no upstream branch, examine `git branch -vv` in the source.
  Use a remote that you trust.
- For changes in the source, examine `git status` and `git diff`.
  Save your work before you continue.
- For changes to a target, enter `chezmoi diff`.
  [Keep the necessary changes](configuration.md#shared-settings).
- If the branches diverge, examine the commits in the source.
  zbs does not merge different histories or rebase local commits.
- If the target or component list changes, examine the new list first.
  After approval, enter this command in the source.

  ```sh
  git merge --ff-only --no-overwrite-ignore '@{upstream}'
  ```

  [Move an old selection](#move-an-old-selection) if necessary.
  Then enter `./install.sh --plan` before a new installation.
- If the source advanced but the file changes stopped, inspect `chezmoi status`.
  Compare the files with the [backup](install.md#restore-a-backup).

## Move an old selection

If you have `~/.config/mac-setup/components`, move it to
`~/.config/zbs/components` after you update the source. Until you move
the file, zbs stops and chezmoi skips all targets. This protects the
previous selection, including the inactive state.

1. If both files exist, compare them first. zbs uses the new file.
2. If only the old file exists, enter these commands.

   ```sh
   mkdir -p -m 700 ~/.config/zbs
   mv -n ~/.config/mac-setup/components ~/.config/zbs/components
   ```

3. If you use coding assistants, [move the old skill](configuration.md#move-a-previous-installation-of-the-skill).
4. Enter `./install.sh --plan`. Check the selection before installation.

New backups go to `~/.local/state/zbs/backups/`. zbs does not move or
read backups from the previous location. The previous undo history and
original files for removed components are unavailable in this version.

## Change the selection

1. Close VS Code.
2. Enter `zbs setup` or select **Components** from the `zbs` menu.
   You can also enter `./install.sh` in the zbs source.
3. Use **↑**, **↓** and **Space** to [select components](install.md#choose-components).
4. Press **Enter**. If you cleared a component, examine the available options.
5. Select **Keep** to keep the files or **Restore** to get the original files.
   Press **Esc** to cancel.
6. Examine the preview. To cancel, press **Enter**.
7. To install, press **→** to select **Install**. Press **Enter**.

zbs uses the saved selection for subsequent installations and updates.
By default, zbs keeps the files of a component that you clear.
Its settings can stay active. zbs does not remove software or extensions.
If you keep VS Code, zbs updates its shared settings for the selected languages.

The restore option requires a verified backup from the first selection of
that component. It applies only to files specific to that component.
If you select **Keep** and later select the component again, zbs retains
the reference to that first backup.
zbs asks for separate confirmation before it replaces later edits.
Without a verified original, zbs keeps the files.

To preview a change from shell and Git to shell only, use this command.

```sh
zbs plan --components shell --restore-removed git
```

To make the change, replace `plan` with `apply` and examine the preview again.

## Update installed tools

| Item | Version control |
| --- | --- |
| Homebrew | The component catalog specifies names. zbs uses `--no-upgrade`. |
| VS Code | The list specifies extension IDs. zbs installs missing IDs. |
| Neovim | `lazy-lock.json` specifies plugin commits. |
| Mason | The installer specifies tool names. |
| Rust | The installer uses the `stable` channel. |
| GitHub Actions | The workflows specify commit IDs. |
| Development tools | `uv.lock` specifies pytest and Ruff dependencies. |

The lazy.nvim commit in `init.lua` must agree with `lazy-lock.json`.
Neovim checks the commit and local changes before it loads lazy.nvim.
During startup, zbs prevents lazy.nvim from removing entries for plugins
that it has yet to install. The installer checks the file and each plugin
commit before it starts Mason.
If the check fails, examine the two files and the plugin directory.
The default directory is `~/.local/share/nvim/lazy/lazy.nvim`.
Save any local changes. Move the directory to a separate backup location.
With matching pins, start Neovim again to download the specified commit.

- For Homebrew, enter `brew outdated`. To update one package, enter
  `brew upgrade NAME` with the package name.
- For Rust, enter `rustup update stable`.
- For VS Code, use the Extensions view. After a Catppuccin update,
  [examine the schema URLs](configuration.md#vs-code-settings).
- For Neovim, use `:Lazy update` to update plugins.
  Examine `chezmoi diff ~/.config/nvim/lazy-lock.json`.
  Review any lazy.nvim update separately. Keep both pins in agreement.
  Keep the new lockfile only after you test the changes.
- For Mason, use `:Mason` to examine tool versions.

Dependabot proposes updates for GitHub Actions and Python development tools.
To update the test tools, use `uv lock --upgrade` in a development copy.
Test the changes before you commit `uv.lock`.
