# Update zbs

[User guide](guide.md) · [Installation](install.md) ·
[Recovery](install.md#restore-a-backup)

## First update with personal settings

If your version has no `zbs local` command, update zbs **before** you
create `~/.config/zbs/local/vscode.json`. Then use `zbs local` and
[apply your preferences](configuration.md#local-settings).

An older installer cannot see a pre-existing `vscode.json` in its temporary
preview. Keep that file in place. Use the
[first transition procedure](#first-transition-to-the-new-updater) before
you apply the settings. The new installer reads the local file during the
preview and when it applies the configuration.

If the old installer already stopped with **Personal change detected** for
VS Code, check `chezmoi verify --include=files,symlinks` and review the saved
selection and current files. Only if they match what you want, use
`./install.sh --recover --dismiss` to keep the files and discard the pending
operation. The backup remains available. Otherwise follow the
[recovery procedure](install.md#if-a-restore-stops).

## First transition to the new updater

Run `zbs update --help`. If it lists `--rollback`, go to
[Update the configuration](#update-the-configuration).

Older commands can stop when the catalog or the list of target files
changes. They cannot run the new migrations or save a source rollback point.
Before the first transition, make a separate copy of the source revision,
the selection, the local settings directory and the managed files.

1. Check `git status` in the source and `chezmoi status`. Save any edits.
2. Fetch the trusted upstream with `git fetch --no-tags`. Use
   `git rev-parse '@{upstream}'` to get the full commit ID.
3. Replace COMMIT with that ID. Examine `git diff HEAD COMMIT`.
   Check the component names and paths. Select a revision that still
   accepts your current component names. Use the first revision with
   the new updater if later releases rename your components.
4. If you trust the changes, enter
   `git merge --ff-only --no-overwrite-ignore COMMIT`. This step advances
   the source only. Stop if Git reports a collision.
5. Enter `./install.sh status`. Review `./install.sh diff` and use
   `./install.sh sync` for the required files. Use `zbs setup` to save
   an explicit selection if you have no selection file.

Use the new command for subsequent updates. It can then follow the
migration steps that start at your installed revision.

## Update the configuration

Enter `zbs update --check` to fetch and compare revisions. For the full
source patch, enter `zbs update --check --diff`. The static preview reads
Git objects. It cannot calculate the result of new templates. No incoming
code runs during this check. Use a trusted Git transport, configuration
and credential helpers. Review the commit ID. A version tag alone does
not authenticate a publisher.

| Command | Source |
| --- | --- |
| `zbs update` | The saved channel or, by default, the configured upstream branch |
| `zbs update --channel stable` | The highest stable SemVer tag on the remote |
| `zbs update --channel main` | The main branch on the remote |
| `zbs update --diff` | The selected source with the full patch |

The channel uses the tracking remote or origin for an explicit channel.
A confirmed channel choice stays local. A check does not save it.
Stable accepts tags with or without a leading v. It skips prereleases
and ignores build metadata for sorting. If no stable tag exists, it stops.
A newer checkout stays in place. Divergent histories require manual review.

1. Close VS Code and other applications that can write the files.
2. Enter `zbs update --channel stable` for the latest stable release,
   or use one of the other commands above.
3. Check the source revision, changed files and catalog. Press **Enter**
   to cancel. To trust that specific commit for rendering, select **Update**.
   Incoming templates can run programs with your account permissions.
4. Examine the selected components, dependencies, changes and conflicts.
   New optional components stay off. Retired paths stay on disk and
   can still affect your tools.
5. Confirm the exact file plan. If inputs change, start the preview again.
6. Open a new terminal tab. Enter `zbs status` and `zbs doctor`.
7. Use `zbs plan` to check dependencies. Use `zbs apply` only if you
   want to install the listed software. The updater does not install
   packages, extensions or plugins. Review plugin changes before you
   open Neovim. Editors can install plugins at startup.

### Resolve a conflict

zbs compares the current files with the old and new rendered settings.
It checks the recorded fingerprints when available. It preserves local-only
edits and can combine independent text changes. Review the combined result.
When zbs cannot determine a safe result, select one of these actions.

- **Keep local** preserves the local version. You can still see the difference
  with `zbs diff`. Use `zbs sync` to save the change as a personal preference.
- **Use incoming** replaces the file with the new settings, including
  applicable personal preferences.
- **Review diff** shows the file comparison and returns to the choice.
  Use **Review full diff** only in a private terminal. It can show secrets.
- **Resolve manually** stops the update. Edit or save your settings and
  run the update again.
- **Cancel** leaves the source and the target files in place.

If the source has local edits, save them before the update. If the preview
reports an ignored file collision, move the personal file to a safe location
first. If new Git ignore rules would expose a local file, zbs stops before
it changes the index. Check the affected paths with `git status --ignored`
and move private files outside the source before you retry.

## If the update stops

Enter `zbs status`. For a pending update, enter `zbs recover` to finish
the approved file changes or `zbs update --rollback` to restore the previous
revision and settings. Use `./install.sh update --rollback` in the source
if the shell command is unavailable. If the source transition did not
finish, select rollback. Check the revision and paths before confirmation.

Rollback uses the verified backup for the most recent update. It restores
the branch revision, channel, selection, managed files and operation record.
It stops for a different branch, later edits or a damaged backup. Save later
work separately before retrying. A subsequent file operation can invalidate
the rollback point. Keep the backups and Git objects until verification.
If you move the source after a completed update, you can still use sync.
Return the source to its original location before you roll back that update.
Do not move the source while an update or recovery is pending.
If the checkout itself is damaged, preserve a copy before manual recovery.
The local settings directory stays in place. Installed packages, extensions
and plugins stay installed. Use their own tools to change them.

## Migration format

The [migration history](../scripts/migrations.json) uses format 1.
Append steps with consecutive integer versions. Keep published steps
unchanged. The new updater checks the existing prefix and applies the
remaining steps in order. A single update can cross several versions.

```json
{
  "format": 1,
  "steps": [
    {"version": 1, "rename": {"oldtools": "tools"}},
    {"version": 2, "move": {".oldrc": ".newrc"}, "remove": ["legacy"]},
    {"version": 3, "vscode": {"old.option": ["[python]", "new.option"]}}
  ]
}
```

Each map uses old names as keys and new names as values. Use the catalog
and managed list for additions. Update the corresponding source files and
templates for changes to file structure. Use **move** to associate a new
path with its old file. A move keeps the old path. Review edits at both
paths. Use **remove** to retire a name before you reuse it. The optional **vscode** map moves a literal
top-level key to a list of nested keys in memory. The personal file stays
unchanged during updates. The next personal sync saves the new structure.
If two keys conflict, review `vscode.json` manually before you continue.
A backup that contains retired paths can fail the current path check.
Use update rollback for the latest transition. Review older copies manually.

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
