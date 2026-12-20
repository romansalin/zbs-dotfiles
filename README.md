# zbs

[![zbs checks](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml/badge.svg)](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml)
[![MIT](https://img.shields.io/badge/license-MIT-cba6f7)](LICENSE)

**A better way to work on macOS.**\
zbs brings your terminal, Git and editors together into a consistent development environment. Less friction, fewer interruptions, more time to focus on your code.

[Interactive cheatsheet](https://romansalin.github.io/zbs-dotfiles/) · [Installation](docs/install.md) · [User guide](docs/guide.md) · [Security](docs/security.md) · [Contributing](docs/CONTRIBUTING.md)

## Try it first

Try the shell and Git shortcuts while keeping your editor settings. Add VS Code or LazyVim when you're ready.

Run `./install.sh` to open the wizard. Start with the shell and choose from ten optional components. See the files, packages and missing VS Code extensions before you decide. **Cancel is the default.**

| What you want to do | How zbs helps |
| --- | --- |
| Try the shortcuts with your current setup intact | [Test in a temporary home](docs/install.md#test-a-different-copy-of-zbs) with a scratch Git repository. Homebrew installs the test tools on your Mac. |
| Compare settings at your own pace | [Preview without an Install button](docs/install.md#preview-only). Add `--diff` to read the changes locally. |
| Get your old settings back | [Restore a backup](docs/install.md#restore-a-backup). zbs checks the backup and saves your current files first, so you can undo the restore too. |
| Check what you're about to share | [Scan zbs files and Git history offline](docs/security.md) with `zbs audit --secrets`. |

Want Go in VS Code without the Python or Rust extensions? Pick **VS Code** and **Go**. The [selection tests](tests/test_components.py) check the file, package and extension choices for all 1,024 combinations.

Just here for the shortcuts? The [interactive cheatsheet](https://romansalin.github.io/zbs-dotfiles/) covers every zbs alias, public shell function and CLI command, plus a selection of editor shortcuts. For a walkthrough, open the [Git guide](docs/git.md).
You can also [ask Codex or Claude Code](#coding-assistants) which shortcut works on your Mac.

## Set up a new Mac

You'll need [Apple Command Line Tools, Homebrew and Python 3.9+](docs/install.md#before-installation). Close VS Code before you start.

CI tests zbs on both Apple Silicon and Intel Macs. We've verified a full installation and restore on Apple Silicon. On Intel, [Homebrew no longer builds new binary packages](https://docs.brew.sh/Support-Tiers), so some tools may need to compile from source or fail to install.

Already using chezmoi? [Keep your current setup](docs/install.md#test-a-different-copy-of-zbs) and try zbs in a separate directory.

```sh
git clone https://github.com/romansalin/zbs-dotfiles.git "$HOME/.local/share/chezmoi" &&
  cd "$HOME/.local/share/chezmoi" &&
  ./install.sh
```

1. **Choose your tools.** The wizard starts with the shell, Git and security checks. Use **↑ ↓** to move and **Space** to toggle [components](docs/install.md#choose-components). Press **M** for just the shell or **A** for everything.
2. **Preview the changes.** Press **Enter** to see the software and files that will change. If chezmoi is missing, the wizard asks separately before installing it for the full preview.
3. **Install or cancel.** The wizard selects **Cancel** by default. Press **Enter** to exit. To install, press **→** to select **Install**, then **Enter**.

After installation, select **Mocha** in iTerm2, open a new tab and run `zbs doctor`. For a closer look, `zbs doctor --deep` checks the selected Homebrew dependencies, font glyphs, Neovim commits, Mason tools and Rust toolchain.

zbs uses a [curated package list](scripts/components.json). The shell includes iTerm2 and JetBrains Mono Nerd Font. VS Code is optional. Your personal Homebrew inventory stays out of the repository.

Changed your mind? Run `zbs undo` to preview a reversal of the last file change, or `zbs restore` to pick an older backup. If the restore stops halfway through, `zbs recover` can finish it or put the previous files back. Restoring your first installation backup leaves zbs inactive. Installed software and Git history stay in place.

When you drop a component, you can keep its settings or [bring back the originals](docs/maintenance.md#change-the-selection) if a verified backup is available.

Want to see how the full setup behaves before trying it yourself? The [manual installation workflow](docs/CONTRIBUTING.md#test-installation-on-github) installs every component twice on GitHub-hosted Macs, restores the original files and checks that they match.

## Everyday shortcuts

![File tree and a diff preview rendered from a demo repository](docs/images/terminal.png)

Find a branch by typing part of its name. Stage two files without touching the rest. Open the same project in LazyVim or VS Code. These are the shortcuts I take to a new Mac.

| Try | Result |
| --- | --- |
| `zi` · `lt` | Jump to a familiar folder and see two levels of files. |
| `gco` · `glog` | Preview local branches or find a commit and read its patch. |
| `gadd` · `gds` | Tab to mark files, Enter to stage, then inspect the next commit. |
| `zshenv` · `zshlocal` | Edit shared variables or machine-only overrides. |
| `zbs keys` | Search offline with `/`. Click any command or alias to copy it. |
| `zbs` | [Reopen the setup wizard](docs/maintenance.md#change-the-selection) in Zsh. |
| `zbs update` | [Preview an upstream update](docs/maintenance.md). Keep the selected components. |

[![Open the interactive zbs cheatsheet](docs/images/commands.png)](https://romansalin.github.io/zbs-dotfiles/)

## Security checks

With `security` selected, run `zbs audit --secrets` from any directory to scan zbs files and Git history locally. CI uses the same scan.

`zbs audit` also checks macOS settings, all installed Homebrew formulae, cask updates and installed Neovim plugins when selected. It separates findings from scanner failures and gaps in coverage. Add `--json` for automation. Online checks can send package metadata and plugin commit IDs to advisory services. [Coverage and privacy](docs/security.md).

### Software supply chain security

Neovim checks the pinned lazy.nvim commit before loading the plugin manager. The installer verifies each plugin against the original lock file before starting Mason. [CI](.github/workflows/check.yml) tests a first install with a nested plugin, checks Python versions in `uv.lock` and queries OSV for every locked Neovim commit. GitHub Pages waits for the macOS, secrets, dependency and VS Code formatter checks.

## Coding assistants

Select `ai` during setup and you can ask Codex or Claude Code about your shortcuts from any local project. Both use [the same skill](docs/configuration.md#coding-assistants) to check the cheatsheet against your aliases, key bindings and installed tools.

> I fixed a bug and added debug logging in `app.py`. How do I stage just the fix?

With the Git shortcuts installed, try `gap -- app.py`. Press **y** for the fix and **n** for the logging. If Git groups them together, press **s** to split the hunk when available. Review the result with `gds`. Without the shortcuts, use `git add -p -- app.py` and `git diff --staged`.

Ask in your own words or start with `$zbs-dotfiles` in Codex or `/zbs-dotfiles` in Claude Code. You install and sign in to the assistant separately.

## Etymology

**zbs** stands for **Zsh, Brew, Starship**. In Russian slang, **zbs** is short for *заебись* (*zayebis’*), meaning “very good.”

[Release notes](docs/release.md) · [MIT License](LICENSE)
