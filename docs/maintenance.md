# Update ZBS

[User guide](guide.md) · [Installation](install.md) ·
[Recovery](install.md#restore-a-backup)

## Update the configuration

The command `zbs update` uses the upstream branch of your ZBS source.
It keeps the component selection for this Mac.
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

The preview fetches remote references.
After confirmation, ZBS saves a backup before it advances the branch.
ZBS then applies the selected files with chezmoi.
The backup does not move the Git branch to its previous commit.

## If the update stops

- If there is no upstream branch, examine `git branch -vv` in the source.
  Use a remote that you trust.
- For changes in the source, examine `git status` and `git diff`.
  Save your work before you continue.
- For changes to a target, enter `chezmoi diff`.
  [Keep the necessary changes](configuration.md#shared-settings).
- If the branches diverge, examine the commits in the source.
  ZBS does not merge different histories or rebase local commits.
- If the target or component list changes, examine the new list first.
  After approval, enter this command in the source.

  ```sh
  git merge --ff-only --no-overwrite-ignore '@{upstream}'
  ```

  Then enter `./install.sh --plan` before a new installation.
- If the source advanced but the file changes stopped, inspect `chezmoi status`.
  Compare the files with the [backup](install.md#restore-a-backup).

## Change the selection

1. Close VS Code.
2. In Zsh with the ZBS settings, enter `zbs` to open the wizard.
   You can also enter `./install.sh` in the ZBS source.
3. Use **↑**, **↓** and **Space** to [select components](install.md#choose-components).
4. Press **Enter**. If you cleared a component, examine the available options.
5. Select **Keep** to keep the files or **Restore** to get the original files.
   Press **Esc** to cancel.
6. Examine the preview. To cancel, press **Enter**.
7. To install, press **→** to select **Install**. Press **Enter**.

ZBS uses the saved selection for subsequent installations and updates.
By default, ZBS keeps the files of a component that you clear.
Its settings can stay active. ZBS does not remove software or extensions.
If you keep VS Code, ZBS updates its shared settings for the selected languages.

The restore option requires a verified backup from the first selection of
that component. It applies only to files specific to that component.
If you select **Keep** and later select the component again, ZBS retains
the reference to that first backup.
ZBS asks for separate confirmation before it replaces later edits.
Without a verified original, ZBS keeps the files.

To preview a change from shell and Git to shell only, use this command.

```sh
zbs plan --components shell --restore-removed git
```

To make the change, replace `plan` with `apply` and examine the preview again.

## Update installed tools

| Item | Version control |
| --- | --- |
| Homebrew | The component catalog specifies names. ZBS uses `--no-upgrade`. |
| VS Code | The list specifies extension IDs. ZBS installs missing IDs. |
| Neovim | `lazy-lock.json` specifies plugin commits. |
| Mason | The installer specifies tool names. |
| Rust | The installer uses the `stable` channel. |
| GitHub Actions | The workflows specify commit IDs. |
| Development tools | `uv.lock` specifies pytest and Ruff dependencies. |

The lazy.nvim commit in `init.lua` must agree with `lazy-lock.json`.
Neovim checks the commit and local changes before it loads lazy.nvim.
During startup, ZBS prevents lazy.nvim from removing entries for plugins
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
