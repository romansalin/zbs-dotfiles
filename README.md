# <img src="docs/images/zbs.svg" width="40" height="40" align="top" alt=""> zbs dotfiles

zbs sets up Zsh, Starship and iTerm2 on your Mac. Pick your editors and development tools,
then **review the file changes before you install**.

- **23 components.** Choose tools yourself or [let zbs suggest a setup](docs/onboarding.md).
- **Personal settings.** Keep your Git, shell and VS Code preferences [outside the repository](docs/configuration.md#local-settings).
- **Automatic backups.** [Restore files](#undo-and-recovery) if you change your mind or an installation stops.

[**Quick start**](#quick-start) · [Shortcuts](#everyday-shortcuts) · [Themes](#themes) · [Privacy](#privacy)

![The zbs main menu with Cheatsheet selected. The top right shows the equivalent command, zbs keys.](docs/images/main-menu.png)

After installation, type `zbs` to open the menu. Highlight an action to see its command.
For example, `zbs keys` opens the [cheatsheet](https://romansalin.github.io/zbs-dotfiles/) offline.

## Quick start

On an Apple silicon Mac with [Apple Command Line Tools and Homebrew](docs/install.md#before-installation),
install the launcher from [romansalin/tap](https://github.com/romansalin/homebrew-tap).
Homebrew installs Python and chezmoi. Your dotfiles stay unchanged until you approve the plan.

```sh
brew install romansalin/tap/zbs-dotfiles
```

If you already use chezmoi, [keep your existing source](docs/install.md#test-a-different-copy-of-zbs).
You can also [install with Git](docs/install.md#install-with-git).

### 1. Preview your setup

```sh
zbs plan --select
```

The shell is required. Git and security tools start selected on a new Mac.
Press <kbd>Space</kbd> to toggle an optional component and <kbd>Enter</kbd> to review the plan.

![All 23 components in the installer, with shell, Git and security selected](docs/images/choose-components.png)

The preview leaves your settings unchanged and discards your selection.

### 2. Install your tools

Close VS Code. If `~/.local/share/chezmoi` is empty or absent, run the following command.

```sh
zbs setup
```

On first use, this downloads the pinned release into `~/.local/share/chezmoi`.
Choose [Discover my environment](docs/onboarding.md) to review suggestions and import preferences,
or [choose components manually](docs/install.md#choose-components).

Review the proposed replacements. If you see **At risk**, [save your SDK settings](docs/stacks.md#keep-existing-sdks-available) first.
Choose **Install** to proceed. The default is **Cancel**.

### 3. Check your setup

In iTerm2, select **Profiles → Mocha** and open a new tab.
Run `zbs doctor` to check your tools and [finish any platform-specific steps](docs/stacks.md).
If you selected Git, [set your Git author](docs/install.md#set-the-git-author).

## Everyday shortcuts

[Search for `staged` in the Git cheatsheet](https://romansalin.github.io/zbs-dotfiles/?category=Git&q=staged).
Click `gds` to copy the shortcut for reviewing staged changes.

[![Git shortcuts for reviewing and committing staged changes](docs/images/cheatsheet-git.png)](https://romansalin.github.io/zbs-dotfiles/?category=Git&q=staged)

### Find shortcuts for commands you repeat

Run [`zbs insights`](docs/insights.md) in a project. It checks the last 30 days of local Atuin history
and verifies shortcuts in your current shell. Here's an example with sample data.

```text
  Verified shortcuts
    1  git add -p → gap
       83× · Shortcut 0× · Up to 581 characters
```

To stage part of a file, type `gap -- README.md` instead of `git add -p -- README.md`.
That saves seven characters each time you type the command by hand.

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

The skill checks your aliases before suggesting `gap` to select changes and `gds` to review them.
For questions about your command history, check [what the workflow report shares](#privacy).

</details>

## Themes

**Mocha** · [Macchiato](docs/themes/macchiato.md) · [Frappé](docs/themes/frappe.md) · [Latte](docs/themes/latte.md)

![Mocha terminal with a project tree on the left and a Git diff on the right](docs/images/terminal-mocha.png)

Preview Mocha with `zbs theme mocha --preview`.
Run [`zbs theme`](docs/guide.md#choose-colors) to choose a palette for iTerm2, Starship, Neovim, VS Code and the zbs menu.

## Keep your setup working

| Task | Command |
| --- | --- |
| [Change the selected components](docs/maintenance.md#change-the-selection) | `zbs setup` |
| [Compare local files with your dotfiles](docs/configuration.md#review-changes) | `zbs diff` |
| [Save VS Code edits as personal settings](docs/configuration.md#save-an-edit-from-vs-code) | `zbs sync vscode` |
| [Compare Zsh startup times](docs/guide.md#measure-startup) | `zbs bench` |
| [Compare two weeks of shortcut use](docs/insights.md#compare-shortcut-use) | `zbs insights --days 7 --compare` |
| [Check cache and backup sizes](docs/guide.md#review-disk-usage) | `zbs cleanup --scan` |
| [Scan zbs files and Git history for secrets offline](docs/security.md) | `zbs audit --secrets` |
| [Preview a configuration update](docs/maintenance.md#update-the-configuration) | `zbs update --check` |

`zbs update` updates your configuration. [Update installed tools](docs/maintenance.md#update-installed-tools)
separately. For example, use `brew upgrade starship` to update Starship.

## Undo and recovery

Run `zbs status` to see the last backup and any interrupted operation.

- **Undo a file change.** Run `zbs undo` for the last completed operation or [restore an older backup](docs/install.md#restore-a-backup).
- **Resume an interrupted operation.** Run [`zbs recover`](docs/install.md#if-a-restore-stops) to continue or roll back.
- **Revert an update.** Run [`zbs update --rollback`](docs/maintenance.md#if-the-update-stops) to restore the previous revision and settings.

Restoring files leaves installed software in place.

<details>
<summary><strong>What does zbs add to a Git repository with symlinks and a package list?</strong></summary>

| Task | With symlinks and a package list | With zbs |
| --- | --- | --- |
| Set up another Mac | Choose packages and check existing files manually | [Review suggestions](docs/onboarding.md) and preview replacements |
| Keep machine-specific settings | Maintain separate files and includes | [Save local overrides](docs/configuration.md#local-settings) alongside shared defaults |
| Recover from an interrupted setup | Restore files from your own backup | [Resume or roll back](#undo-and-recovery) the file operation |

</details>

## Privacy

Store [personal settings](docs/configuration.md#local-settings) in `~/.config/zbs/local/`.
[Backups](docs/install.md#restore-a-backup) can contain personal data. Keep them private.

- [**Setup scan**](docs/onboarding.md#privacy-limits). `./install.sh onboard --scan` checks installed tools and SDKs offline. It skips shell history and saves no report.
- [**Shell history**](docs/insights.md#data-and-limits). `zbs insights` reads history locally on request. The [Atuin configuration](dot_config/atuin/config.toml) disables automatic sync.
- [**AI assistants**](docs/insights.md#ask-an-assistant). If you request a workflow review, the assistant sees command patterns and counts. The report omits argument values, paths and raw history.
- [**Network access**](docs/security.md). Installation and updates can download files. The full audit can send package names, versions, sources and Git commit IDs to external services. Use `zbs audit --secrets` for an offline scan.

---

[User guide](docs/guide.md) · [Installation](docs/install.md) · [Security](docs/security.md) · [Roadmap](ROADMAP.md) · [Contributing](docs/CONTRIBUTING.md) · [Release notes](docs/release.md) · [MIT License](LICENSE)
