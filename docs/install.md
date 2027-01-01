# Install zbs on macOS

[User guide](guide.md) · [Updates](maintenance.md) ·
[Preview only](#preview-only) · [Restore a backup](#restore-a-backup)

Start with the path that fits your Mac.

| Your setup | Where to start |
| --- | --- |
| New Mac | Check the [prerequisites](#before-installation), then [preview the setup](#first-installation). |
| Existing tools or settings | [Scan this Mac](onboarding.md#start-on-a-configured-mac) for suggestions before you choose components. |
| Existing chezmoi repository | [Test a separate copy](#test-a-different-copy-of-zbs). Keep your current source. |
| zbs already installed | [Change components](maintenance.md#change-the-selection) or [update zbs](maintenance.md#update-the-configuration). |

Your chezmoi **source** holds the shared configuration. A **target** is a file
or symbolic link that chezmoi manages in your home directory.

## Before installation

Use an Apple silicon Mac for a full installation.
For Intel Macs, check the [Homebrew support tiers](https://docs.brew.sh/Support-Tiers#tier-3).

1. If Apple Command Line Tools are missing, enter `xcode-select --install`.
2. Install [Homebrew](https://brew.sh/) if necessary.
3. Use the shell instructions that Homebrew shows after installation.
4. For a Git installation, check that `python3 --version` shows Python 3.9 or later.
5. Read the [installer](../src/zbs/installer.py), the
   [package list](../dot_config/private_zbs/Brewfile)
   and the [extension list](../dot_config/private_zbs/extensions.txt).

The installer uses only the Python standard library.
zbs expects the standard `~/.config` directory and Zsh startup files in `~`.
The shell and chezmoi must use the same `umask`.
zbs requires the default chezmoi mode (`file`).
If you use a custom `NVIM_APPNAME`, omit Neovim or unset the variable first.
Before you select Git, check `~/.config/git/config` and
`~/.config/git/aliases.gitconfig` for personal settings.
Move your identity, custom exclusion path and private includes to `~/.gitconfig`.
Use absolute paths for includes if the base directory changes.

## First installation

If you have a previous copy of the `mac-dotfiles` skill,
[move that copy](configuration.md#move-a-previous-installation-of-the-skill) first.

### Install with Homebrew

For a new setup, use the [Homebrew tap](https://github.com/romansalin/homebrew-tap).
If you have a custom chezmoi configuration or another source, [keep that source](#test-a-different-copy-of-zbs).

```sh
brew install romansalin/tap/zbs-dotfiles
zbs plan --select
```

Homebrew installs the launcher, Python and chezmoi. The optional preview uses
the packaged release. It does not clone a repository or save a selection.

Close VS Code and run `zbs setup` in an interactive terminal. First setup needs
an internet connection. It checks the release commit and creates a Git branch
in the empty or absent `~/.local/share/chezmoi`. It selects the stable update
channel unless you already saved a channel. If you cancel the wizard, the
checkout stays in place. Run `zbs setup` again to continue.

[Choose how to install](#choose-how-to-install) in the wizard.
See [Homebrew updates and removal](maintenance.md#homebrew-launcher).

### Install with Git

#### Preview the changes

If zbs is already in your chezmoi source, run `./install.sh --plan --select` there.
Otherwise, use these commands only if `~/.local/share/chezmoi` is empty or absent.

```sh
git clone https://github.com/romansalin/zbs-dotfiles.git ~/.local/share/chezmoi &&
  cd ~/.local/share/chezmoi &&
  ./install.sh --plan --select
```

[Choose components](#choose-components) and press **Enter** to review the plan.
This preview installs nothing and discards your selection.
Without chezmoi, the [file preview](#preview-only) only shows which targets exist.

### Choose how to install

If you used Git, close VS Code and run `./install.sh` in the same directory.
With Homebrew, `zbs setup` opens the same wizard.

- **Discover my environment** suggests components and lets you import preferences.
  This option requires chezmoi. Follow the [guided setup](onboarding.md#start-on-a-new-mac).
- **Choose components manually** opens the picker below.
  If chezmoi is missing, the wizard selects this option by default.

For manual setup, follow these steps.

1. Use **↑** and **↓** to move and **Space** to change your selection.
2. Press **Enter** to preview the changes. If chezmoi is missing,
   approve its separate Homebrew installation to see the full comparison.
3. Check the software list and file changes. If you see **At risk**,
   [preserve your SDK settings](stacks.md#keep-existing-sdks-available) before continuing.
4. At the confirmation prompt, choose one action.
   - To install, press **→** to select **Install**, then press **Enter**.
   - To cancel, leave **Cancel** selected and press **Enter**.
5. If prompted, select **Replace** only after you verify that you saved your SDK settings.
   The default is **Cancel**.

zbs backs up your files before installing packages. Homebrew uses `--no-upgrade`.
zbs then applies the changes and verifies the targets. It creates project
directories in `~/Developer` unless `Developer` is a symbolic link.
Continue with the [checks after installation](#after-installation).

## Choose components

Every installation includes `shell`. The other 22 components are optional.
On a new Mac, manual setup selects `shell`, `git` and `security`.
After installation, the wizard starts with your saved selection.

![All 23 components with shell, Git and security selected by default](images/choose-components.png)

| Key | Function |
| --- | --- |
| **↑** or **↓** | Move the cursor. |
| **Space** | Select or clear an optional component. |
| **M** | Keep only the shell. |
| **A** | Select all components. |
| **Enter** | Show the preview. |
| **Esc** | Cancel the selection. |

| Name | Contents |
| --- | --- |
| `shell` | Zsh, Starship, iTerm2, font and terminal tools including jq and yq |
| `git` | Git, GitHub CLI, Delta, LazyGit and shortcuts |
| `security` | Gitleaks and OSV-Scanner |
| `vscode` | VS Code, settings and a base set of extensions |
| `nvim` | Neovim, LazyVim and Mason |
| `containers` | [Docker CLI and Compose](stacks.md#containers) |
| `web` | [Node.js and web tools](stacks.md#web) |
| `python` | [Python, uv and Ruff](stacks.md#python) |
| `go` | [Go, gopls and Delve](stacks.md#go) |
| `rust` | [Rust stable and components](stacks.md#rust) |
| `cpp` | [CMake and Ninja](stacks.md#c-with-cmake) |
| `ruby` | [rbenv and ruby-build](stacks.md#ruby) or your current manager |
| `ios` | [Swift tools and Xcode checks](stacks.md#ios) |
| `android` | [Android Studio and Platform Tools](stacks.md#android) |
| `jvm` | [JDK discovery and OpenJDK fallback](stacks.md#jvm) for Java and Kotlin |
| `flutter` | [Flutter SDK with Dart and DevTools](stacks.md#flutter) |
| `dotnet` | [.NET SDK for C# and NuGet](stacks.md#net) |
| `php` | [PHP and Composer](stacks.md#php) |
| `devops` | [kubectl, Helm, K9s, kubectx, kubens and Terraform](stacks.md#devops) |
| `elixir` | [Elixir, Erlang/OTP, Mix and ElixirLS](stacks.md#elixir) |
| `lua` | [Lua, LuaRocks, StyLua and Lua Language Server](stacks.md#lua) |
| `zig` | [Zig and ZLS](stacks.md#zig) |
| `ai` | Shared skill for Codex and Claude Code |

The `devops` component can install Terraform from the official
[HashiCorp tap](https://github.com/hashicorp/homebrew-tap). Check the
source in the preview. Confirmation lets Homebrew trust this formula.
Select `containers` separately for Docker tools.

If you select VS Code, the installer includes extensions for the selected
components. See the [full extension list](../dot_config/private_zbs/extensions.txt).
Check the shared extension IDs in the preview. Review any
[personal packages and extensions](configuration.md#local-settings) in
`~/.config/zbs/local/` before you confirm. The preview shows their counts.
zbs creates initial Git exclusions only if `~/.config/git/ignore` is absent.
Existing exclusions stay local.

During installation, zbs saves the selection in `~/.config/zbs/components`.
You can [change the selection](maintenance.md#change-the-selection) later.

## After installation

1. In iTerm2, select **Profiles → Mocha**.
2. Open a new terminal tab.
3. In the options for `btop`, select **Mocha**.
4. If you selected Git, [set the Git author](#set-the-git-author).
5. Enter `zbs doctor`.
6. Complete the [manual platform steps](stacks.md) for the selected tools.
7. Repeat `zbs doctor`. Check for `All checks passed.` and read any **INFO** rows.

Enter `zbs status` to check the selected configuration. Use
[`zbs sync`](configuration.md#review-changes) to apply individual files
without installing software.

## Check installed tools

Open a new iTerm2 tab. Enter `zbs doctor --deep`.
zbs uses `brew bundle check` for the selected Homebrew packages.
It excludes tools that you manage separately. For DevOps, it checks
only the local command paths. It does not run the clients or load the
HashiCorp tap.
It tests both font weights and three terminal symbols with CoreText.
For Neovim, it compares each plugin commit with the lock file.
It starts each required Mason tool with `--version`.
For Rust, it compares the commands on `PATH` with the active rustup toolchain.

A restricted process can get incorrect results from system services.
If the report shows `INCOMPLETE`, repeat the check in a regular terminal.
The command does not install missing tools or start an editor window.

## Containers

Select `containers` to install Docker CLI and Compose. Select `vscode` as
well to add Container Tools. Keep your existing Docker runtime or install
one separately. zbs does not install Docker Desktop or start an engine.
If you have no saved selection, `zbs doctor` skips the container checks.

1. Enter `docker context show` to check the active context.
2. Enter `zbs doctor --deep`. Check the **Compose** and **Docker engine** rows.
3. Use the Compose command shown in the report. If only `docker-compose`
   works, see the [Homebrew instructions](https://formulae.brew.sh/formula/docker-compose)
   to enable `docker compose`. zbs leaves your Docker configuration unchanged.

The engine check requests the server version through the local Unix socket.
If the engine does not respond, check your runtime and the active context.
For a remote endpoint, the check returns `INCOMPLETE` without contacting it.

## Set the Git author

Other users can see your name and email address in published commits.

Keep your existing author settings if they are correct.
For a new installation, set the author in the private file `~/.gitconfig`.
Git can write `--global` changes to the shared file if `~/.gitconfig` is absent.

1. Replace `YOUR_NAME` and `YOUR_ADDRESS` with your Git author data.
2. Enter these commands.

   ```sh
   git config --file "$HOME/.gitconfig" user.name "YOUR_NAME"
   git config --file "$HOME/.gitconfig" user.email "YOUR_ADDRESS"
   ```

3. If you use GitHub CLI, enter `gh auth login`.

## Test a different copy of zbs

If you use chezmoi, run `chezmoi source-path` to find your source. From a directory
outside it, clone a separate copy into an unused `zbs-test` directory.

```sh
git clone https://github.com/romansalin/zbs-dotfiles.git zbs-test &&
  cd zbs-test
```

- **Compare with this Mac.** Run [`./install.sh --plan --select`](#preview-only)
  in `zbs-test`. The preview leaves your managed files unchanged.
- **Test the repository.** The following commands install test tools on
  your Mac through Homebrew. The test itself uses a temporary home
  directory and a temporary Git repository.

  ```sh
  brew install chezmoi fzf atuin starship git-delta &&
    ./install.sh --check
  ```

To keep your source, copy only the necessary settings into it.
Do not start an installation from the test directory.

## Preview only

In the zbs directory, enter `./install.sh --plan --select`.
Select the components. Press **Enter** to compare files with your home directory.
The wizard stops after the preview. It does not show the **Install** button.
It does not install software, change targets or save the selection.

If chezmoi is missing, zbs can only show which targets exist.
For a full comparison, first install chezmoi with `brew install chezmoi`.

To see file contents, enter `./install.sh --plan --select --diff`.
The output can show personal data. Keep it private.

## Specify components on the command line

Separate names with commas. Use `all` for every component.
The shell is always included. An explicit list describes the **whole selection**.
Include any components you want to keep.

| Goal | Command |
| --- | --- |
| Preview the shell and Git | `./install.sh --plan --components shell,git` |
| Review and install that selection | `./install.sh --apply --components shell,git` |
| Choose interactively | `./install.sh --plan --select` |

You can use `--apply` without a separate preview. zbs still shows the changes
and asks for confirmation before installation.

Without `--components` or `--select`, both commands use the saved selection.
This also applies to `zbs plan` in Zsh. With **no saved selection**, the defaults differ.

- The interactive picker starts with `shell`, `git` and `security`.
- The commands without selection flags use the v0.2.0 component set.
  Select `ruby`, `ios`, `android`, `jvm`, `flutter`, `dotnet`, `php`, `devops`,
  `elixir`, `lua` and `zig` explicitly or use `all`.

## Installation problems

- If an older standalone Python CLI reports `Brewfile differs from scripts/components.json`
  or `Invalid Homebrew package name`,
  run `./install.sh --check` in the updated checkout. If it passes, use
  `./install.sh --plan --select` and `./install.sh` from that checkout.
  Older CLIs cannot interpret conditional packages. Keep the full Brewfile intact.
- If a download stops, connect the Mac to the network again.
  In the source, repeat the command with the same components.
- If you see boxes for icons, open Font Book.
  Make sure that JetBrainsMono Nerd Font has the Regular and Bold fonts.
  After font installation, open the applications again.
- If the shell cannot find `code`, press **⌘⇧P** in VS Code.
  Select **Shell Command: Install 'code' command in PATH**.
  Open a new terminal tab.
- If VS Code extensions are missing, enter `./install.sh --extensions`
  in the source. Without a saved selection, add `--select`.
  Examine the missing IDs. Confirm only the extensions you want.
  zbs keeps your other extensions.
- If `zbs doctor` shows a difference between files, enter `chezmoi status`.
  [Compare the files](configuration.md#shared-settings) before you change them.

## Restore a backup

Run `zbs status` first. Choose the action that matches your situation.

| Situation | Action |
| --- | --- |
| The last file operation completed | Use `zbs undo` to reverse it. |
| You need an older version of a file | Review a backup with `zbs restore`. |
| A file operation stopped partway through | Follow [file recovery](#if-a-restore-stops). |
| You need to reverse a configuration update | Follow [update recovery](maintenance.md#if-the-update-stops). |

zbs keeps local copies of files, symbolic links and the component selection
in `~/.local/state/zbs/backups/`. Backups can contain personal data.
Do not publish them. A restore leaves installed software and Git history
in place. If a target did not exist at the time of the backup, the
preview shows `remove`.

### Restore an older backup

1. Close applications that can change the targets.
2. Enter `zbs backups --verify`. Find the ID, date, file count and reason.
3. Enter `zbs restore` to select a backup with fzf.
4. If fzf is missing, enter the backup ID at the prompt.
5. Examine each path in the preview. Check any files marked `remove`.
6. At the confirmation prompt, choose one action.
   - To restore, press **→** to select **Restore**, then press **Enter**.
   - To cancel, leave **Cancel** selected and press **Enter**.
7. After a restore, open a new terminal tab.

In a private terminal, run `zbs restore ID --diff` with the backup ID to see file contents.
If the shell has no `zbs` command, use `./install.sh --restore` in the source.

Before a restore, zbs saves the current files in a new backup.

### Undo the last file operation

Run `zbs undo` to reverse the last completed file operation.
An installation with no file or selection changes keeps the previous undo point.
The command uses the backup from immediately before that operation.
If you changed a file later, zbs asks before it replaces that change.
If the shell has no `zbs` command, enter `./install.sh --undo` in the source.

### Check the restore plan

zbs checks the manifest, file contents, modes and link destinations.
zbs cannot verify older backups without integrity data.
For a backup without `snapshot.json`, inspect the files and copy them manually.
zbs does not apply unverified backups.

If a saved selection uses a component name that the current version
cannot read, `zbs undo` and `zbs restore` stop before changing files.
To reverse the last migration, use [`zbs update --rollback`](maintenance.md#if-the-update-stops)
to restore the source and selection together.

Restore does not remove directories, packages, extensions or plugins.
It does not change the Git history or the source.
If the first installation had no previous selection, its restore sets
`~/.config/zbs/components` to `inactive`.
Keep this file. In this state, `chezmoi apply` has no zbs targets.
To activate zbs again, enter `./install.sh` and select components.
For other backups, examine `chezmoi diff` before you use `chezmoi apply`.

## If a restore stops

For an interrupted update, follow [update recovery](maintenance.md#if-the-update-stops).
Use `zbs update --rollback` to restore the revision and the settings together.
The dismiss option applies to ordinary file recovery only.

A restore or installation can stop after zbs changes some files.
zbs keeps the backup and a local copy of the proposed files.
Do not use `chezmoi apply` during recovery.

1. Close applications that can change the files.
2. Enter `zbs recover` or `./install.sh --recover` in the zbs source.
3. Choose a recovery action.
   - **Roll back interrupted recovery** restores the files from before the operation.
   - **Resume recovery** finishes applying the changes.
   - **Cancel** leaves recovery pending.
4. Examine the preview. Select **Apply** and press **Enter** to confirm.

If a file or the recovery plan changes during confirmation, review the
new state with `zbs recover` before trying again.
If zbs detects a later edit, save a separate copy of your work.
To keep the current files and discard the pending operation,
enter `./install.sh --recover --dismiss`. Confirm the action.
The backups stay available.

If a software installer fails, use the backup ID in the failure message.
Enter `./install.sh --restore ID` to examine the proposed file changes.
The last completed operation for `undo` can be different from the failed
operation. A file restore does not remove software or move the Git branch.
