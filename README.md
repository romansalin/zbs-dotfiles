# zbs [![zbs checks](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml/badge.svg)](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml) [![MIT](https://img.shields.io/badge/license-MIT-cba6f7)](LICENSE)

**macOS dotfiles for a new Mac or one you already use.**
Start with Zsh, Starship and iTerm2. Add only the tools you need. zbs can
find existing SDKs, keep your personal settings outside Git and show you
which files it would replace.

[**Quick start**](#quick-start) · [**Interactive cheatsheet ↗**](https://romansalin.github.io/zbs-dotfiles/) · [User guide](docs/guide.md) · [Security](docs/security.md)

![The lt shortcut shows a project tree beside a Git diff from gd](docs/images/terminal.png)

## Quick start

You need [Apple Command Line Tools, Homebrew and Python 3.9+](docs/install.md#before-installation).
Already using chezmoi? [Try a separate checkout](docs/install.md#test-a-different-copy-of-zbs)
and keep your current source.

For a new setup, clone into an empty source directory. Start with a local scan.
It reads tool and installation metadata, skips shell history and makes no changes.

```sh
git clone https://github.com/romansalin/zbs-dotfiles.git "$HOME/.local/share/chezmoi" &&
  cd "$HOME/.local/share/chezmoi" &&
  ./install.sh onboard --scan
```

- **Preview only.** Run `./install.sh --plan --select`. Press **Space** to toggle a component and **Enter** to see the plan. For an exact file comparison you need chezmoi.
- **Keep existing settings.** Close VS Code. Run `./install.sh` and choose [**Discover my environment**](docs/onboarding.md). This path requires chezmoi. Choose which preferences to import. If you see **At risk**, [save your SDK startup commands](docs/stacks.md#keep-existing-sdks-available) first.
- **Choose components manually.** Run `./install.sh` and select the manual option. If needed, approve a separate installation of chezmoi. Try [VS Code and Go](docs/install.md#choose-components) or [pick another stack](docs/stacks.md).

**Cancel is the default on the installation screen.** Review replacements
before you select **Install**. Afterwards, select **Mocha** in iTerm2,
open a new tab and run `zbs doctor`. Use `zbs` for the menu and `zbs setup`
to change components.

## Keep your setup working

- 🔎 **Review an edit.** Run `zbs status` and `zbs diff`. Use [`zbs sync`](docs/configuration.md#review-changes) to keep a change on this Mac or share a portable edit.
- **Measure startup.** [`zbs bench`](docs/guide.md#measure-startup) compares login shell and CLI timings with the last run.
- 🏠 **Keep different settings on each Mac.** Use [personal overrides](docs/configuration.md#local-settings) for Zsh, Git, VS Code, Homebrew packages and extensions. No fork required.
- 🛟 **Review an update.** [Check stable or main](docs/maintenance.md#update-the-configuration) with `zbs update --check`. Use `zbs update --rollback` for the latest update or [restore a file backup](docs/install.md#restore-a-backup). Installed software stays in place.
- **Review disk usage.** [`zbs cleanup --scan`](docs/guide.md#review-disk-usage) estimates cache and old backup sizes without removing files.
- **Check for secrets.** Select the security tools and use `zbs audit --secrets` to scan zbs files and Git history offline.
- **Find useful shortcuts.** [`zbs insights`](docs/insights.md) checks local Atuin history on request and suggests up to three verified shortcuts. Add `--compare` to compare shortcut use with the preceding period. The [shared Codex and Claude Code skill](#coding-assistants) can help you use them.

Use [`zbs theme`](docs/guide.md#choose-colors) to preview matching colors for
iTerm2, Starship, Neovim, VS Code and the zbs menu on this Mac.

## Everyday shortcuts

| I want to… | Try |
| --- | --- |
| Complete a zbs command | Type `zbs ` and press **Tab**. Use **Shift+Tab** to cycle back |
| Edit a long command | **Ctrl+X** then **Ctrl+E** to open your editor |
| [Move the cursor in iTerm2 Mocha](docs/guide.md#edit-a-command) | **⌥← / ⌥→** by word or path segment, **⌘← / ⌘→** to either end |
| Cut text in iTerm2 Mocha | **⌥Backspace** for the previous word, **⌘Backspace** for the whole line, **Ctrl+Y** to paste it back |
| Recall a command by its first few letters | Type `git ch`, then press **↑** or **↓** to browse matching commands |
| Run another command without losing what I typed | Press **Esc** then **Q** to set the line aside until the next prompt |
| Copy the current directory path on macOS | `pwd \| pbcopy` |
| Reopen a project | `zi` to find the directory, then `code .` or `nvim .` |
| Find a commit by message | `glog` to search and preview patches |
| Stage two files and check the diff | `gadd` → **Tab** to mark each file → **Enter** → `gds` |
| Keep a setting on this Mac | `zbs local` to create your settings directory and print its path |

[Open the cheatsheet](https://romansalin.github.io/zbs-dotfiles/) or run
`zbs keys` offline. Press **/**, type a word like `staged` and click a command to copy it.

[![Search results for staged in the interactive zbs cheatsheet](docs/images/commands.png)](https://romansalin.github.io/zbs-dotfiles/)

## Coding assistants

Select `ai` to install a [shared skill](docs/configuration.md#coding-assistants) for your local projects.
Start a question with `$zbs-dotfiles` in Codex or `/zbs-dotfiles` in Claude Code.

> I fixed a bug and added debug logging in the same file. How do I stage just the fix?

The skill checks your Git aliases before suggesting `gap` to pick changes and `gds` to review them.

> Which shortcuts could have saved me the most typing over the last 30 days?

The [workflow report](docs/insights.md#ask-an-assistant) gives the assistant counts and known command patterns. It leaves out arguments, paths and raw history.

> I changed a VS Code setting. Why is my dotfiles repo still clean?

Use `zbs sync vscode` to save changed keys on this Mac. The assistant can help you review the result with `zbs diff vscode`.

## Etymology

**zbs** stands for **Zsh, Brew, Starship**. In Russian slang, **zbs** is short for *заебись* (*zayebis’*), meaning “very good.”

---

[Installation](docs/install.md) · [Git guide](docs/git.md) · [Updates](docs/maintenance.md) · [Roadmap](ROADMAP.md) · [Contributing](docs/CONTRIBUTING.md) · [Release notes](docs/release.md) · [MIT License](LICENSE)
