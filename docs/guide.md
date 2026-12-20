# Use zbs

[README](../README.md) · [Installation](install.md) ·
[Settings](configuration.md)

## Open a project

1. For a personal project, enter `personal`. For a work project, enter `work`.
2. Enter `ll` to see the directories.
3. Enter `cd PROJECT` with the name of your project directory.
4. For VS Code, enter `code .`. For LazyVim, enter `nvim .`.

The `dev` command returns you to `~/Developer`.
To select a directory that you used before, enter `zi`.
For a known path, enter `z` and part of its name, for example `z zbs`.
Enter `cd -` to return to the previous directory.

## Find a shortcut

The cheatsheet lists all zbs shell aliases, public functions, Git aliases and
`zbs` commands. It also includes selected terminal and editor shortcuts.

1. Enter `zbs keys` to open the [cheatsheet](keys.html) offline.
2. Press **/** to select the search field.
3. Enter `branch` to find the branch commands.
4. Click the command or alias you want to copy.
5. If the browser only selects the text, press **⌘C**.
6. Press **Esc** to clear the filters.

Select **Git** to see the Git shortcuts by task. Each row groups commands
with the same effect. For example, `gs`, `git st` and `git s` show Git status.
Click `git st` to copy only that alias.
Replace sample file names, branch names and `COMMIT` before you run a command.

The cheatsheet does not execute commands.
You can also use the [online copy](https://romansalin.github.io/zbs-dotfiles/).

To print all commands, first clear the filters.
Press **⌘P**. Select **A4**. For a PDF file, select **Save as PDF**.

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
| `zbs` | [Change the selection](maintenance.md#change-the-selection) in Zsh. |
| `zbs plan` | [Preview changes](install.md#preview-only) and exit. |
| `zbs doctor --deep` | [Check dependencies and tools](install.md#check-installed-tools). |
| `zbs backups` | Show each backup ID, date, file count and reason. |
| `zbs backups --verify` | Check all local backups. |
| `zbs restore` | [Restore files](install.md#restore-a-backup) from a backup. |
| `zbs undo` | Undo the last completed file operation. |
| `zbs recover` | [Continue or reverse a restore](install.md#if-a-restore-stops). |
| `zbs update` | [Preview changes](maintenance.md) from the upstream branch. |

## Other tasks

- [Make a Git commit](git.md) or
  [correct a Git conflict](git.md#if-the-pull-stops).
- [Change settings for this Mac](configuration.md#local-settings).
- [Use Codex or Claude Code](configuration.md#coding-assistants).
- [Find an installation problem](install.md#installation-problems) with
  `zbs doctor`.
- [Do a security audit](security.md) with `zbs audit`.
  For JSON output, enter `zbs audit --json`.
