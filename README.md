# zbs [![zbs checks](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml/badge.svg)](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml) [![MIT](https://img.shields.io/badge/license-MIT-cba6f7)](LICENSE)

**macOS dotfiles for your terminal, editors and development tools.**

Start with Zsh, Starship and iTerm2. Pick your [development stack](docs/stacks.md),
preview file changes and keep personal settings on each Mac.

[**Quick start**](#quick-start) · [Commands](#keep-your-setup-working) · [Themes](#themes) · [Recovery](#undo-and-recovery) · [Cheatsheet](https://romansalin.github.io/zbs-dotfiles/)

![The lt shortcut shows a project tree beside a Git diff from gd](docs/images/terminal.png)

## Typical dotfiles vs. zbs-dotfiles

For this comparison, **typical dotfiles** use Git, symlinks and a package list.

| Out of the box | Typical | zbs |
| :--- | :---: | :---: |
| Track settings in Git | ✅ | ✅ |
| [Suggest a setup based on installed tools](docs/onboarding.md#start-on-a-configured-mac) | ❌ | ✅ |
| [Preview file changes before installing](docs/install.md#preview-only) | ❌ | ✅ |
| [Back up files before replacing them](#undo-and-recovery) | ❌ | ✅ |
| [Resume interrupted file changes](#undo-and-recovery) | ❌ | ✅ |
| [Scan for secrets and vulnerable packages](docs/security.md) | ❌ | ✅ |
| [Check installed tools and editor plugins](docs/install.md#check-installed-tools) | ❌ | ✅ |
| [Suggest shortcuts from local history](docs/insights.md) | ❌ | ✅ |
| [Measure Zsh startup time](docs/guide.md#measure-startup) | ❌ | ✅ |
| [Move selected dev caches to Trash](docs/guide.md#review-disk-usage) | ❌ | ✅ |
| [Sync one theme across five tools](#themes) | ❌ | ✅ |

## Quick start

You need [Apple Command Line Tools, Homebrew and Python 3.9+](docs/install.md#before-installation).
If you already use chezmoi, [try a separate checkout](docs/install.md#test-a-different-copy-of-zbs)
to keep your current source.

**1. See what’s already installed.** Clone into an empty directory and scan
for tools and SDKs. The scan skips shell history and changes no settings.

```sh
repo=romansalin/zbs-dotfiles
git clone \
  "https://github.com/$repo" \
  ~/.local/share/chezmoi &&
  cd ~/.local/share/chezmoi &&
  ./install.sh onboard --scan
```

**2. Preview without installing (optional).** In the same terminal, run the
command below. Toggle components with <kbd>Space</kbd> and press <kbd>Enter</kbd>.
The preview leaves your selection unsaved. For an exact file comparison,
install chezmoi first.

```sh
./install.sh --plan --select
```

**3. Install when ready.** Close VS Code and run `./install.sh`.
Choose [Discover my environment](docs/onboarding.md) to import selected preferences
with chezmoi, or [choose components manually](docs/install.md#choose-components).
If you see **At risk**, [save your SDK settings](docs/stacks.md#keep-existing-sdks-available)
first. Review the replacements. **Cancel** is the default.

**4. Check your setup.** In iTerm2, select **Profiles → Mocha**,
open a new tab and run `zbs doctor`. Use `zbs` for the menu and `zbs setup`
to change components.

## Keep your setup working

| What you want to do | Run |
| :--- | :--- |
| [Compare files on this Mac with your dotfiles](docs/configuration.md#review-changes) | `zbs diff` |
| [Save VS Code edits as personal settings](docs/configuration.md#save-an-edit-from-vs-code) | `zbs sync vscode` |
| [Measure Zsh startup and compare with the last run](docs/guide.md#measure-startup) | `zbs bench` |
| [Compare two weeks of shortcut use in local Atuin history](docs/insights.md#compare-shortcut-use) | `zbs insights --days 7 --compare` |
| [Check cache and old backup sizes without deleting files](docs/guide.md#review-disk-usage) | `zbs cleanup --scan` |
| [Scan the checkout and Git history for secrets offline](docs/security.md) | `zbs audit --secrets` |
| [Preview a configuration update](docs/maintenance.md#update-the-configuration) | `zbs update --check` |

## Themes

![Catppuccin palettes from dark to light, Mocha, Macchiato, Frappé and Latte](docs/images/palettes.svg)

Run [`zbs theme`](docs/guide.md#choose-colors) to choose a Catppuccin palette
for iTerm2, Starship, Neovim, VS Code and the zbs menu. Use <kbd>Space</kbd>
to exclude an app. Your choice stays on this Mac.

Close VS Code before applying a theme. Reopen the affected apps and terminal
tabs afterwards. The iTerm2 profile keeps the name **Mocha**.

Try the light palette without changing any files.

```sh
zbs theme latte --preview
```

## Undo and recovery

Run `zbs status` to see the last backup and any interrupted operation.

- **Undo the last completed zbs file operation** with `zbs undo` or [restore an older backup](docs/install.md#restore-a-backup).
- **Resume or roll back a pending file operation** with [`zbs recover`](docs/install.md#if-a-restore-stops).
- **Return to the previous revision and settings** with [`zbs update --rollback`](docs/maintenance.md#if-the-update-stops).

Restoring files leaves installed software in place.

## Everyday shortcuts

Open the [interactive cheatsheet](https://romansalin.github.io/zbs-dotfiles/)
or run `zbs keys` offline. Press <kbd>/</kbd>, search for `staged` and
click a command to copy it.

[![Search results for staged in the interactive zbs cheatsheet](docs/images/commands.png)](https://romansalin.github.io/zbs-dotfiles/)

<details>
<summary><strong>Five shortcuts to try in your terminal</strong></summary>

| Task | Shortcut |
| --- | --- |
| Complete a zbs command | Type `zbs ` and press <kbd>Tab</kbd> |
| Edit a long command in your editor | <kbd>Ctrl</kbd> + <kbd>X</kbd>, then <kbd>Ctrl</kbd> + <kbd>E</kbd> |
| Recall a matching command | Type `git ch` and press <kbd>↑</kbd> or <kbd>↓</kbd> |
| Search commit messages and preview patches | `glog` |
| Stage two files and review the diff | `gadd` → <kbd>Tab</kbd> on each file → <kbd>Enter</kbd> → `gds` |

[More editing shortcuts](docs/guide.md#edit-a-command) · [Git guide](docs/git.md)

</details>

<details>
<summary><strong>Use zbs with Codex or Claude Code</strong></summary>

Select the `ai` component to install the [shared skill](docs/configuration.md#coding-assistants).
Start a question with `$zbs-dotfiles` in Codex or `/zbs-dotfiles` in Claude Code.

> I fixed a bug and added debug logging in the same file. How do I stage just the fix?

The skill checks your aliases before suggesting `gap` to select changes
and `gds` to review them.

> Which shortcuts could have saved me the most typing over the last 30 days?

The [workflow report](docs/insights.md#ask-an-assistant) shares command patterns
and counts with the assistant. It omits arguments, paths and raw history.

</details>

---

**zbs** stands for **Zsh, Brew, Starship**. In Russian slang, **zbs** is short for *заебись* (*zayebis’*), meaning “very good.”

[User guide](docs/guide.md) · [Personal settings](docs/configuration.md#local-settings) · [Security](docs/security.md) · [Roadmap](ROADMAP.md) · [Contributing](docs/CONTRIBUTING.md) · [Release notes](docs/release.md) · [MIT License](LICENSE)
