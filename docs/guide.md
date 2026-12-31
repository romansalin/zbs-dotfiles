# Use zbs

[README](../README.md) · [Installation](install.md) ·
[Settings](configuration.md)

## Main menu

Enter `zbs` in an interactive terminal. Use **↑** and **↓** or **j** and **k**
to move. Press **Enter** to open the selected item. Press **Esc** to go back
from a submenu or exit the main menu. The header shows the direct command.

The menu opens even if you have no saved component selection. It does not
start an installation. Select **Components** or enter `zbs setup` to open
the installation wizard. To preview changes only, enter `zbs plan --select`.

**Security** starts with the offline secrets scan selected. The full audit
uses the network. **Recovery** lets you verify backups, undo a change,
restore files or resume an interrupted operation.

Without an interactive terminal, `zbs` prints help.

## Choose colors

Open **Settings** → **Appearance** or enter `zbs theme`. Preview the four
[Catppuccin palettes](https://catppuccin.com/palette/). Mocha is the default.
Macchiato and Frappé are softer dark palettes. Latte is light.

![Catppuccin palettes from dark to light, Mocha, Macchiato, Frappé and Latte](images/palettes.svg)

1. Close VS Code. Choose a palette. Press **Space** to exclude any application.
   The list starts with eligible applications selected. Press **Enter** to review.
2. Review the affected files and confirm. zbs saves a backup first.
   Applications with missing files, unsaved differences or a personal VS Code
   theme are skipped. Use `zbs diff` to review any differences.
3. Reopen the affected apps and a terminal tab. The iTerm2 dynamic profile keeps
   its name **Mocha**, GUID, keyboard map and font. Select that profile in iTerm2.
   The next zbs command uses the new menu colors. `NO_COLOR` hides the swatches.
4. Run `zbs undo` to reverse the most recent change, including the previous
   selection in `~/.config/zbs/local/theme.json`. The choice stays on this Mac.

Try `zbs theme latte --preview` without changing files. To leave VS Code
alone, use `zbs theme frappe --exclude vscode`. Repeat `--exclude` for more
apps. Supported names are `iterm`, `starship`, `nvim`, `vscode` and `zbs`.
Other tools such as bat and btop keep their own themes.

### Git diffs in other palettes

Delta uses Catppuccin Mocha by default. `zbs theme` leaves that setting
unchanged. To match the [terminal previews](../README.md#themes), run one
of these commands in a repository with unstaged changes. The selection
applies only to that diff.

```sh
git diff | delta --dark --syntax-theme "Catppuccin Macchiato"
git diff | delta --dark --syntax-theme "Catppuccin Frappe"
git diff | delta --light --syntax-theme "Catppuccin Latte"
```

## Bring your existing tools

On first installation, select **Discover my environment** for suggestions
or **Choose components manually**. Use `zbs onboard --scan` for a local
inventory. Use [`zbs onboard`](onboarding.md) to review the suggestions
and select personal preferences. An existing setup keeps its selection.

## Manage settings

Select **Settings** in the main menu. Use **Status** for an overview and
**Diff** to compare the selected files. Select **Sync** to keep or replace
an edit. Select **Edit** to open a file in your editor.
See [Review changes](configuration.md#review-changes) for examples.

## Find shortcuts for your workflow

Enter `zbs insights` to find frequent commands and repeated sequences.
The [workflow report](insights.md) uses local Atuin history for the last 30 days.
For a shorter period, enter `zbs insights --days 7`.
Use `zbs insights --days 7 --compare` to compare this week with the previous
seven days. This reads 14 days of local history.

## Review disk usage

Enter `zbs cleanup --scan` for a read-only estimate. The default scan
looks at Homebrew downloads, npm, pip, uv, Cargo, Xcode DerivedData and
old verified zbs backups in standard locations. Custom cache paths are
outside this scan. Hard-linked files and symlink targets do not count.

- Add `--projects` to include node_modules in projects with package.json
  and a lockfile up to six levels below ~/Developer. Check for local edits
  and stop build tools before moving dependencies.
- Add `--docker` to query dangling images on the active local Unix socket.
  Images can share layers. Docker removal is permanent and needs separate
  confirmation. zbs never forces removal or prunes volumes.

Choose **Settings** then **Cleanup** or enter `zbs cleanup` in a terminal.
Nothing starts selected. Press **Space** to toggle an item and **Enter**
to review full paths. Cancel any confirmation to keep everything. Without
a terminal, zbs only lists candidates.

Close related apps. Selected directories move into a private zbs folder in
`~/.Trash` with their relative paths preserved. Review the printed location
before emptying Trash. To recover a folder, move it back to its original
location after checking for newer files. An error stops the operation.
Earlier moves remain in Trash.

Backups must be over 30 days old. The three most recent, undo and rollback
points and component originals stay protected. Resolve interrupted operations
before cleanup. Use `zbs backups --verify` to inspect backup issues.

## Open a project

1. For a personal project, enter `personal`. For a work project, enter `work`.
2. Enter `ll` to see the directories.
3. Enter `cd PROJECT` with the name of your project directory.
4. For VS Code, enter `code .`. For LazyVim, enter `nvim .`.

The `dev` command returns you to `~/Developer`.
To select a directory that you used before, enter `zi`.
For a known path, enter `z` and part of its name, for example `z zbs`.
Enter `cd -` to return to the previous directory.

## Set up a development stack

Choose a preview for your project. Each preview includes the shell.

| Project | Preview |
| --- | --- |
| Web app with a Python service | `zbs plan --components web,python,containers` |
| Go service | `zbs plan --components go,containers` |
| Rust and C++ | `zbs plan --components rust,cpp` |
| Ruby and JVM services | `zbs plan --components ruby,jvm` |
| Mobile app | `zbs plan --components ios,android,flutter` |
| C# service | `zbs plan --components dotnet,vscode` |
| PHP service | `zbs plan --components php` |
| Kubernetes and Terraform | `zbs plan --components devops` |
| Elixir service | `zbs plan --components elixir` |
| Lua scripts | `zbs plan --components lua,nvim` |
| Zig program | `zbs plan --components zig` |

Use `zbs setup` to select the tools you want to keep.
If the preview lists tools **At risk**, [preserve their shell settings](stacks.md#keep-existing-sdks-available).
Read the [stack instructions](stacks.md) for project versions, SDKs and
licenses. Run `zbs doctor --deep` to check the selected tools.

## Measure startup

Choose **Bench** in the menu or run `zbs bench`. This starts a login Zsh
in a private terminal in your home directory, then repeats five times.
Your startup files run each time, including local hooks and any side effects.
The timer stops at the first Zsh line editor initialization. It excludes
terminal window creation and background work after the prompt appears.
The CLI timer runs `install.sh --help` from the checkout.

Compare the first sample with the median of the repeats. System caches
are left intact. The current zbs `.zshrc` supplies phase markers. Completion
includes Docker completions and compinit. Zsh plugins includes autosuggestions
and syntax highlighting. These phases exclude login setup and prompt rendering,
so their medians need not add up to the full time.

Try `zbs bench --runs 3 --no-save` after changing one setting. A positive
delta means slower. By default only the latest median timings are saved
in `~/.local/state/zbs/bench.json`. Use the standard Zsh startup directory.
An interactive startup prompt or a custom ZLE hook can prevent measurement.

## Edit a command

Use the Mocha profile in iTerm2. In other terminals, try the Zsh keys.
Press Esc and then the letter as separate keystrokes.

| Action | iTerm2 Mocha | Zsh |
| --- | --- | --- |
| Move by word or path segment | ⌥← / ⌥→ | Esc B / Esc F |
| Jump to the start or end of the line | ⌘← / ⌘→ | Ctrl A / Ctrl E |
| Cut the previous word | ⌥Backspace | Ctrl W |
| Cut the whole line from any cursor position | ⌘Backspace | Ctrl U |

In `cd src/zbs/tests`, press **⌥←** twice to reach the start of `zbs`.
For a long command, press **Ctrl X** then **Ctrl E**. Save and close your
editor to return to the prompt. Zsh uses `$VISUAL` or falls back to `$EDITOR`.

To replace the end of a command, move the cursor to the first character
you want to remove and press **Ctrl K**. Use **Ctrl U** to cut the entire
line, **Ctrl W** to cut the previous word or **Esc** then **D** to cut the
next word. **Ctrl Y** pastes the cut text back. **Ctrl _** undoes an edit.
**Ctrl L** clears the screen and redraws the current command.

Mocha sends these keys to every terminal application. Its keyboard map
replaces the map inherited from the Default profile.

## Browse command history

Type `git ch` and press **↑** to recall the most recent Zsh history entry
that starts with `git ch`. Press **↑** again for older matches or **↓** for
newer ones. Zsh uses the text before the cursor as the prefix.

On an empty line, **↑** and **↓** browse history without filtering.
Press **Ctrl R** to search Atuin instead.

To reuse the last argument of the previous command, press **Esc** then
the period key. For example, after running `mkdir demo`, type `cd` and a
space, then press **Esc** followed by `.` to get `cd demo`.

## Switch tasks in the terminal

Halfway through typing a command, press **Esc** then **Q** to set it aside.
Run another command such as `git status`. Zsh restores your original line at
the next prompt. To swap two adjacent words, press **Esc** then **T**.

Press **Ctrl C** to cancel input or interrupt a foreground process.
To pause a running job, press **Ctrl Z**. Use `jobs` to list jobs in this
shell, `fg` to return to the current job or `bg` to resume it in the
background. For a specific job, use its number, as in `fg %2`.

## Use Finder and the macOS clipboard

Run `open .` to open the current folder in Finder or `open -R file.txt` to
reveal a file. Use `pwd | pbcopy` to copy the current path or
`git diff | pbcopy` to copy unstaged changes. Run `pbpaste` to print the
clipboard text. **`pbpaste > file.txt` overwrites the file if it exists.**

## Find a shortcut

For completion, type `zbs` followed by a space and press **Tab**.
Try `zbs sync ` for components, `zbs update --` for options and
`zbs update --channel ` for channel names. **Shift Tab** cycles backward
through completion choices.

The cheatsheet lists all zbs shell aliases, public functions, Git aliases and
`zbs` commands. It also includes selected terminal and editor shortcuts.

1. Enter `zbs keys` to open the [cheatsheet](keys.html) offline.
2. Press **/** to select the search field.
3. Enter `branch` to find the branch commands.
4. Click the command or alias you want to copy.
5. If the browser only selects the text, press **⌘C**.
6. Press **Esc** to clear the filters.

Select **Terminal** for editing, history, processes and navigation.
Select **macOS** for Finder and clipboard commands.

Select **Git** to see the Git shortcuts by task. Each row groups commands
with the same effect. For example, `gs`, `git st` and `git s` show Git status.
Click `git st` to copy only that alias.
Replace sample file names, branch names and `COMMIT` before you run a command.

The cheatsheet does not execute commands. You can try the
[online search for Git shortcuts matching `staged`](https://romansalin.github.io/zbs-dotfiles/?category=Git&q=staged)
before installation. Select **Setup guide** to open the setup steps on GitHub.

To print all commands, first clear the filters.
Press **⌘P**. Select **A4**. For a PDF file, select **Save as PDF**.

### Inspect configuration files

Use `jq '.scripts' package.json` to list scripts in a Node.js project.
Use `yq '.services | keys' compose.yaml` to list service names in a Compose file.
Both tools come with the shell. To check a local Docker engine, select
[containers](install.md#containers) and run `zbs doctor --deep`.

### Ask for a shortcut

If you selected [the assistant skill](configuration.md#coding-assistants),
ask a question in any local project. For example, ask “How do I find a
directory I visited last week?” With zoxide and fzf, enter `zi`, type part
of the directory name and press **Enter**.

To call the skill directly, start your question with `$zbs-dotfiles` in
Codex or `/zbs-dotfiles` in Claude Code.

## Use the terminal

| Shortcut | Function |
| --- | --- |
| **Ctrl+R** | Find a previous command in Atuin. |
| **Tab** in Atuin | Edit the selected command before you execute it. |
| **Ctrl+T** | Insert a file path with fzf. |
| **Option+C** | Select a directory with fzf. |
| **Option** while you drag | Select text in iTerm2. |
| `/bin/ls` | Use the standard macOS options for `ls`. |

If **Option+C** does not work, press **Esc**. Then press **c**.

## Find a file or text

In LazyVim, first press **Esc**. Then press the keys in sequence.

| Task | VS Code | LazyVim |
| --- | --- | --- |
| Find a file | **⌘P** | **Space f f** |
| Find text in the project | **⌘⇧F** | **Space s g** |
| Open the file explorer | **⌘⇧E** | **Space e** |

## Maintain this Mac

| Command | Function |
| --- | --- |
| `zbs` | Open the [main menu](#main-menu). |
| `zbs --version` | Show the CLI version. |
| `zbs insights` | [Find shortcuts and repeated workflows](insights.md). |
| `zbs insights --days 7 --compare` | [Compare shortcut use](insights.md#compare-shortcut-use) over two consecutive weeks. |
| `zbs bench` | [Measure Zsh and CLI startup](#measure-startup) and compare with the previous run. |
| `zbs cleanup --scan` | [Estimate disk usage](#review-disk-usage) without removing files. |
| `zbs theme` | [Preview colors](#choose-colors) and choose which apps to include. |
| `zbs status` | Show file changes, personal settings, missing software and recovery status. |
| `zbs diff shell` | Compare the shell files with the expected settings. |
| `zbs sync` | Select the files and the direction for each operation. |
| `zbs edit git` | Edit personal or shared Git settings. |
| `zbs local` | Create the [personal settings directory](configuration.md#local-settings) and print its path. |
| `zbs apply` | Review the saved selection and personal settings, then confirm installation. |
| `zbs extensions` | Review missing shared and personal VS Code extensions. |
| `zbs setup` | [Change the selection](maintenance.md#change-the-selection). |
| `zbs plan` | [Preview changes](install.md#preview-only) and exit. |
| `zbs doctor --deep` | [Check dependencies and tools](install.md#check-installed-tools). |
| `zbs backups` | Show each backup ID, date, file count and reason. |
| `zbs backups --verify` | Check all local backups. |
| `zbs restore` | [Restore files](install.md#restore-a-backup) from a backup. |
| `zbs undo` | Undo the last completed file operation. |
| `zbs recover` | [Continue or reverse an interrupted operation](install.md#if-a-restore-stops). |
| `zbs update --check` | Check the available revision without running new templates. |
| `zbs update` | [Review an update](maintenance.md#update-the-configuration) and resolve conflicts. |
| `zbs update --channel stable` | Select the latest stable release. |
| `zbs update --channel main` | Follow the main branch. |
| `zbs update --rollback` | [Reverse an update](maintenance.md#if-the-update-stops) with its source revision. |

## Other tasks

- [Make a Git commit](git.md) or
  [correct a Git conflict](git.md#if-the-pull-stops).
- [Change settings for this Mac](configuration.md#local-settings).
- [Use Codex or Claude Code](configuration.md#coding-assistants).
- [Find an installation problem](install.md#installation-problems) with
  `zbs doctor`.
- [Do a security audit](security.md) with `zbs audit`.
  For JSON output, enter `zbs audit --json`.
