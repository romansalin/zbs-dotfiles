# zbs [![zbs checks](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml/badge.svg)](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml) [![MIT](https://img.shields.io/badge/license-MIT-cba6f7)](LICENSE)

**macOS dotfiles you can try before you commit.**\
Start with Zsh, Starship and iTerm2. Add Git shortcuts, VS Code, LazyVim or [Docker tools](docs/install.md#containers)
when you're ready. See what changes before you install.

[**Quick start**](#quick-start) · [**Interactive cheatsheet ↗**](https://romansalin.github.io/zbs-dotfiles/) · [User guide](docs/guide.md) · [Security](docs/security.md)

![Two terminal panes show the project tree with lt and a color-coded Git diff with gd](docs/images/terminal.png)

- 🧭 **[Bring your existing setup to zbs](docs/onboarding.md).** Discover installed tools, keep the preferences you choose and preview every change. Try `zbs onboard --scan` for local suggestions.
- 🛟 **[Update with a way back](docs/maintenance.md#update-the-configuration).** Preview a stable release or follow main. Keep your component choices, review conflicts and roll back with `zbs update --rollback`.
- 🔎 **See what changed.** Run `zbs status`, then [compare, save or undo your edits](docs/configuration.md#review-changes) with `zbs diff` and `zbs sync`. No chezmoi commands to remember.
- 🎛️ **Pick your tools.** Choose [VS Code and Go](docs/install.md#choose-components) and skip the other language extensions.
- 🏠 **Keep your [personal settings](docs/configuration.md#local-settings).** Customize Zsh, Git, VS Code, packages and extensions on each Mac. Pull updates without a fork.
- 🧰 **Choose a [development stack](docs/stacks.md).** Select Web, Python, Go, Rust, C++, Ruby, iOS, Android, JVM, Flutter, .NET, PHP, Elixir, Lua or Zig. Add DevOps and Docker tools separately.
- ⚡ **Type less.** [`zbs insights`](docs/insights.md) checks your current shortcuts against local Atuin history and highlights up to three ways to save typing.
- ↩️ **Undo a change.** Run `zbs undo` or [restore a backup](docs/install.md#restore-a-backup). Installed software stays in place.
- 🔍 **Check for secrets.** With the [security tools](docs/security.md), `zbs audit --secrets` scans zbs files and Git history offline.
- 💬 **Ask about a shortcut.** [Codex and Claude Code](#coding-assistants) can check your local aliases and tools.

## Quick start

You'll need [Apple Command Line Tools, Homebrew and Python 3.9+](docs/install.md#before-installation).
Close VS Code before setup. Already using chezmoi? [Try zbs in a separate directory](docs/install.md#test-a-different-copy-of-zbs).

```sh
git clone https://github.com/romansalin/zbs-dotfiles.git "$HOME/.local/share/chezmoi" &&
  cd "$HOME/.local/share/chezmoi" &&
  ./install.sh
```

Choose **Discover my environment** or **Choose components manually**.
Press **Space** to select tools. **Cancel is the default at installation.**
Discovery works before setup with `./install.sh onboard --scan`. For the full
guided preview, have chezmoi ready. Manual setup can install it with your approval.
If it flags tools **At risk**, [keep your SDK settings](docs/stacks.md#keep-existing-sdks-available)
before replacing shell files.
For a [preview only](docs/install.md#preview-only), run `./install.sh --plan --select` instead.

After installation, select **Mocha** in iTerm2 and open a new tab.
Run `zbs` for the [main menu](docs/guide.md#main-menu), `zbs doctor` to check the setup
or `zbs setup` to change components.

> CI runs on Apple Silicon and Intel. Full installation and restore are verified
> on Apple Silicon. [Some Homebrew packages](docs/install.md#before-installation)
> may build from source or fail to install on Intel.

## Everyday shortcuts

| I want to… | Try |
| --- | --- |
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
