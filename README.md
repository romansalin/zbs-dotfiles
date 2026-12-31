# <img src="docs/images/zbs.svg" width="40" height="40" align="top" alt=""> zbs dotfiles

**Set up your Mac for development. See what changes before you install.**

Start with Zsh, Starship and iTerm2. Pick your [development tools](docs/stacks.md),
review changes to your files and keep personal settings on each Mac.

[**Preview your setup**](#quick-start) · [Themes](#themes) · [Explore shortcuts](https://romansalin.github.io/zbs-dotfiles/) · [Undo changes](#undo-and-recovery) · [Privacy](#privacy)

![The installer shows the required shell and optional tools. Git, security checks and VS Code are selected.](docs/images/installer.png)

## Quick start

For a full installation, use an Apple silicon Mac with
[Apple Command Line Tools, Homebrew and Python 3.9+](docs/install.md#before-installation).
Already using chezmoi? [Try zbs in a separate checkout](docs/install.md#test-a-different-copy-of-zbs)
to keep your current source.

**1. Preview your setup.** If `~/.local/share/chezmoi` is empty or doesn't exist,
clone the project and open the component picker.

```sh
git clone https://github.com/romansalin/zbs-dotfiles.git ~/.local/share/chezmoi &&
  cd ~/.local/share/chezmoi &&
  ./install.sh --plan --select
```

Press <kbd>Space</kbd> to toggle a component and <kbd>Enter</kbd> to review the plan.
The preview installs nothing, leaves your settings unchanged and discards the selection.
Without chezmoi, the [file preview](docs/install.md#preview-only) only shows which targets exist.

**2. See what zbs recommends (optional).** In the same terminal, run
`./install.sh onboard --scan`. It checks for tools and SDKs locally and skips shell history.

**3. Install when ready.** Close VS Code and run `./install.sh` from the same directory.
Choose [Discover my environment](docs/onboarding.md) to review suggestions and import
selected preferences, or [choose components manually](docs/install.md#choose-components).
If you see **At risk**, [save your SDK settings](docs/stacks.md#keep-existing-sdks-available)
first. Review the replacements. **Cancel** is the default.

**4. Check your setup.** In iTerm2, select **Profiles → Mocha**,
open a new tab and run `zbs doctor`. Use `zbs` for the menu and `zbs setup`
to change components.

## Everyday shortcuts

[Find Git shortcuts for `staged`](https://romansalin.github.io/zbs-dotfiles/?category=Git&q=staged)
in the interactive cheatsheet. Click `gds` to copy the shortcut for reviewing staged changes.
Press <kbd>Esc</kbd> to clear the search and <kbd>/</kbd> to start another.
After installation, run `zbs keys` to open the same reference offline.

[![The cheatsheet groups Git shortcuts for reviewing and committing staged changes.](docs/images/cheatsheet-git.png)](https://romansalin.github.io/zbs-dotfiles/?category=Git&q=staged)

### Find shortcuts for commands you repeat

[`zbs insights`](docs/insights.md) uses local Atuin history to suggest shortcuts
and checks them in your shell. Here's an example with sample data.

```text
  Verified shortcuts
    1  git add -p → gap
       83× · Shortcut 0× · Up to 581 characters
```

Type `gap -- README.md` instead of `git add -p -- README.md` to stage selected
changes. That's seven fewer characters each time you type the command by hand.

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

Before you ask, check [what the workflow report shares](#privacy).

</details>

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

Here's the same project in **Mocha** and **Latte**. On the left, `lt` shows
the file tree. On the right, `gd` shows an unstaged change.

![Mocha dark terminal with the project tree and a Git diff adding jitter to the retry settings](docs/images/terminal-mocha.png)

![Latte light terminal with the same project tree and Git diff](docs/images/terminal-latte.png)

Run [`zbs theme`](docs/guide.md#choose-colors) to choose Mocha, Macchiato, Frappé
or Latte for iTerm2, Starship, Neovim, VS Code and the zbs menu.
The light example also uses [Latte in Delta](docs/guide.md#git-diffs-in-latte).

Preview either palette without changing files.

```sh
zbs theme mocha --preview
zbs theme latte --preview
```

Close VS Code before applying a theme. Press <kbd>Space</kbd> to exclude an app.
Reopen the affected apps and terminal tabs afterwards. The iTerm2 profile
keeps the name **Mocha**. Your selection stays on this Mac.

## Undo and recovery

Run `zbs status` to see the last backup and any interrupted operation.

- **Undo the last completed zbs file operation** with `zbs undo` or [restore an older backup](docs/install.md#restore-a-backup).
- **Resume or roll back a pending file operation** with [`zbs recover`](docs/install.md#if-a-restore-stops).
- **Return to the previous revision and settings** with [`zbs update --rollback`](docs/maintenance.md#if-the-update-stops).

Restoring files leaves installed software in place.

## Privacy

Keep [personal settings](docs/configuration.md#local-settings) in `~/.config/zbs/local/`, outside the repository.
[Backups](docs/install.md#restore-a-backup) can contain personal data. Keep them private.

- **Setup.** [`zbs onboard --scan`](docs/onboarding.md#privacy-limits) checks installed tools and SDKs offline.
  It skips shell history and saves no report.
- **Shell history.** The [Atuin configuration](dot_config/atuin/config.toml) disables automatic sync.
  [`zbs insights`](docs/insights.md#data-and-limits) reads history locally on request.
- **AI assistants.** If you [ask an assistant to review your workflow](docs/insights.md#ask-an-assistant),
  it sees command patterns and counts. The report omits argument values, paths and raw history.
- **Network access.** Installation and updates can download software.
  The [full audit](docs/security.md) can send package names, versions, sources and Git commit IDs to external services.
  Use `zbs audit --secrets` for an offline scan.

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

---

[User guide](docs/guide.md) · [Personal settings](docs/configuration.md#local-settings) · [Security](docs/security.md) · [Roadmap](ROADMAP.md) · [Contributing](docs/CONTRIBUTING.md) · [Release notes](docs/release.md) · [MIT License](LICENSE)

[![zbs checks](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml/badge.svg)](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml) [![MIT](https://img.shields.io/badge/license-MIT-cba6f7)](LICENSE)
