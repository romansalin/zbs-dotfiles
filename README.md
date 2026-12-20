# ZBS

[![ZBS checks](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml/badge.svg)](https://github.com/romansalin/zbs-dotfiles/actions/workflows/check.yml)
[![MIT](https://img.shields.io/badge/license-MIT-cba6f7)](LICENSE)

**A better way to work on macOS.**\
ZBS brings your terminal, Git and editors together into a consistent development environment. Less friction, fewer interruptions, more time to focus on your code.

[Interactive cheatsheet](https://romansalin.github.io/zbs-dotfiles/) · [Included tools](#included-tools) · [Installation](docs/install.md) · [User guide](docs/guide.md) · [Security](docs/security.md) · [Contributing](docs/CONTRIBUTING.md)

## Try it first

Try the shell and Git shortcuts while keeping your editor settings. Add VS Code or LazyVim when you're ready.

Run `./install.sh` to open the wizard. Start with the shell and choose from ten optional components. See the files, packages and missing VS Code extensions before you decide. **Cancel is the default.**

| What you want to do | How ZBS helps |
| --- | --- |
| Try the shortcuts with your current setup intact | [Test in a temporary home](docs/install.md#test-a-different-copy-of-zbs) with a scratch Git repository. Homebrew installs the test tools on your Mac. |
| Compare settings at your own pace | [Preview without an Install button](docs/install.md#preview-only). Add `--diff` to read the changes locally. |
| Get your old settings back | [Restore a backup](docs/install.md#restore-a-backup). ZBS checks the backup and saves your current files first, so you can undo the restore too. |
| Check what you're about to share | [Scan ZBS files and Git history offline](docs/security.md) with `zbs audit --secrets`. |

Want Go in VS Code without the Python or Rust extensions? Pick **VS Code** and **Go**. The [selection tests](tests/test_components.py) check the file, package and extension choices for all 1,024 combinations.

Just here for the shortcuts? Browse [80 commands](https://romansalin.github.io/zbs-dotfiles/) or open the [Git guide](docs/git.md).

## Included tools

Every setup starts with **Zsh, iTerm2 and Starship**. On the first run, the wizard also selects **Git** and **security checks**. You can turn either off and [pick your editors and languages](docs/install.md#choose-components) independently.

<!-- markdownlint-configure-file { "MD033": { "allowed_elements": ["details", "summary"] } } -->

<details>
<summary>Terminal, Git and security checks</summary>

| Component | Tools | What they do |
| --- | --- | --- |
| `shell` | chezmoi | Apply and compare dotfiles. |
| `shell` | iTerm2, JetBrains Mono Nerd Font | Run Zsh with the Mocha profile and file icons. |
| `shell` | Starship, zsh-autosuggestions, zsh-syntax-highlighting | Show Git status in the prompt, suggest commands and highlight syntax as you type. |
| `shell` | Atuin, fzf, zoxide | Search command history, pick files and jump to familiar directories. |
| `shell` | eza, bat | List files with icons and preview code with syntax highlighting. |
| `shell` | fd, ripgrep (`rg`) | Find files by name or search their contents. |
| `shell` | btop, fastfetch, dust | Monitor processes, see system details and find large directories. |
| `shell` | tealdeer (`tldr`) | Look up command examples. |
| `shell` | ShellCheck, actionlint | Check shell scripts and GitHub Actions workflows. |
| `git` | Git, GitHub CLI (`gh`) | Manage branches and pull requests from the terminal. |
| `git` | LazyGit, Delta (`git-delta`) | Stage changes interactively and read highlighted diffs. |
| `security` | Gitleaks, OSV-Scanner | Find exposed secrets and check dependencies for known vulnerabilities. |

</details>

<details>
<summary>Developer tools for web, Python, Go, Rust and C++</summary>

| Component | Tools | What they do |
| --- | --- | --- |
| `web` | Node.js | Run JavaScript and project build scripts. |
| `python` | Python, uv, Ruff | Run Python, manage environments and dependencies, and lint code. |
| `go` | Go, gopls, Delve | Build Go programs, navigate code and debug with breakpoints. |
| `rust` | rustup, stable Rust, Cargo, Clippy, rustfmt, rust-src, rust-analyzer | Build, lint and format Rust projects. Navigate into the standard library. |
| `cpp` | CMake, Ninja | Configure and build C++ projects with Apple Clang from Command Line Tools. |

</details>

<details>
<summary>VS Code and its 33 extensions</summary>

Select `vscode` for Visual Studio Code and 17 core extensions. Git and language choices add up to 16 more. Without `vscode`, ZBS skips all VS Code extensions.

| Selection | Extensions | What they do |
| --- | --- | --- |
| Core | Catppuccin, Material Icon Theme | Apply the Mocha theme and file icons. |
| Core | Project Manager, EditorConfig, Error Lens | Switch projects, follow repository style rules and see errors inline. |
| Core | Markdown All in One, markdownlint | Edit Markdown and check its structure. |
| Core | YAML, XML, Even Better TOML | Complete and validate configuration files. |
| Core | GitHub Actions, ShellCheck, Container Tools | Edit workflows, check scripts and manage containers. |
| Core | SQLTools and its MySQL, PostgreSQL and SQLite drivers | Connect to databases and run queries. |
| `git` | GitLens, GitHub Pull Requests | Explore file history and review pull requests. Inline blame stays off. |
| `web` | ESLint, Prettier, Tailwind CSS IntelliSense | Check code, format files and suggest Tailwind classes. |
| `python` | Python, Python Environments, Pylance, Python Debugger | Select interpreters, navigate Python code and debug it. |
| `python` | Ruff, Black Formatter | Check Python code with Ruff and format it with Black. |
| `go` | Go | Navigate, test and debug Go code. |
| `rust` | rust-analyzer | Get Rust completions and diagnostics. |
| `cpp` | C/C++, CMake Tools | Navigate C++ code and configure CMake builds. |
| `rust` or `cpp` | CodeLLDB | Debug either language with LLDB. |

Configure database connections locally. Install a container runtime separately if you need one.

</details>

<details>
<summary>Neovim, LazyVim plugins and Mason tools</summary>

Select `nvim` for Neovim with LazyVim, the Catppuccin Mocha theme and the Tree-sitter CLI.

| Tools | What they do |
| --- | --- |
| lazy.nvim, mason.nvim, mason-lspconfig.nvim | Restore pinned plugins and manage language servers and formatters. |
| StyLua, shfmt, Lua Language Server | Format Lua and shell scripts and provide Lua completions. |
| blink.cmp, friendly-snippets, nvim-lspconfig, lazydev.nvim | Complete code, insert snippets and connect language servers. |
| nvim-treesitter, nvim-treesitter-textobjects | Highlight syntax and select code by structure. |
| mini.ai, mini.pairs, nvim-ts-autotag, ts-comments.nvim | Edit text objects, close brackets and tags, and toggle comments. |
| snacks.nvim, flash.nvim, which-key.nvim | Find files, jump to text and discover key bindings. |
| gitsigns.nvim, grug-far.nvim, todo-comments.nvim | Review changes, replace text across files and find TODOs. |
| conform.nvim, nvim-lint, trouble.nvim | Format code, run linters and browse diagnostics. |
| bufferline.nvim, lualine.nvim, mini.icons, noice.nvim | Show open files, status, icons and messages. |
| persistence.nvim | Save and restore editing sessions. |
| Catppuccin, tokyonight.nvim | Provide the default Mocha theme and the Tokyo Night alternative. |
| nui.nvim, plenary.nvim | Provide interface components and utilities for other plugins. |

</details>

<details>
<summary>Codex and Claude Code</summary>

Select `ai` to share the [mac-dotfiles skill](dot_agents/skills/mac-dotfiles/SKILL.md) between both assistants. It helps them locate settings and compare local files with the repository. Install and sign in to each assistant separately.

</details>

ZBS uses a [curated catalog](scripts/components.json). Your personal Homebrew inventory stays out of the repository.

[Homebrew packages and apps](dot_config/private_mac-setup/Brewfile) · [VS Code extension IDs](dot_config/private_mac-setup/extensions.txt) · [Neovim plugin versions](dot_config/nvim/lazy-lock.json)

## Set up a new Mac

You'll need [Apple Command Line Tools, Homebrew and Python 3.9+](docs/install.md#before-installation). Close VS Code before you start.

CI tests ZBS on both Apple Silicon and Intel Macs. We've verified a full installation and restore on Apple Silicon. On Intel, [Homebrew no longer builds new binary packages](https://docs.brew.sh/Support-Tiers), so some tools may need to compile from source or fail to install.

Already using chezmoi? [Keep your current setup](docs/install.md#test-a-different-copy-of-zbs) and try ZBS in a separate directory.

```sh
git clone https://github.com/romansalin/zbs-dotfiles.git "$HOME/.local/share/chezmoi" &&
  cd "$HOME/.local/share/chezmoi" &&
  ./install.sh
```

1. **Choose your tools.** The wizard starts with the shell, Git and security checks. Use **↑ ↓** to move and **Space** to toggle [components](docs/install.md#choose-components). Press **M** for just the shell or **A** for everything.
2. **Preview the changes.** Press **Enter** to see the software and files that will change. If chezmoi is missing, the wizard asks separately before installing it for the full preview.
3. **Install or cancel.** The wizard selects **Cancel** by default. Press **Enter** to exit. To install, press **→** to select **Install**, then **Enter**.

After installation, select **Mocha** in iTerm2, open a new tab and run `zbs doctor`. For a closer look, `zbs doctor --deep` checks the selected Homebrew dependencies, font glyphs, Neovim commits, Mason tools and Rust toolchain.

Changed your mind? Run `zbs undo` to preview a reversal of the last file change, or `zbs restore` to pick an older backup. If the restore stops halfway through, `zbs recover` can finish it or put the previous files back. Restoring your first installation backup leaves ZBS inactive. Installed software and Git history stay in place.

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
| `zbs keys` | Search offline with `/`. Click a row to copy a command. |
| `zbs` | [Reopen the setup wizard](docs/maintenance.md#change-the-selection) in Zsh. |
| `zbs update` | [Preview an upstream update](docs/maintenance.md). Keep the selected components. |

[![Open the interactive ZBS cheat sheet](docs/images/commands.png)](https://romansalin.github.io/zbs-dotfiles/)

## Security checks

With `security` selected, run `zbs audit --secrets` from any directory to scan ZBS files and Git history locally. CI uses the same scan.

`zbs audit` also checks macOS settings, all installed Homebrew formulae, cask updates and installed Neovim plugins when selected. It separates findings from scanner failures and gaps in coverage. Add `--json` for automation. Online checks can send package metadata and plugin commit IDs to advisory services. [Coverage and privacy](docs/security.md).

### Software supply chain security

Neovim checks the pinned lazy.nvim commit before loading the plugin manager. The installer verifies each plugin against the original lock file before starting Mason. [CI](.github/workflows/check.yml) tests a first install with a nested plugin, checks Python versions in `uv.lock` and queries OSV for every locked Neovim commit. GitHub Pages waits for the macOS, secrets, dependency and VS Code formatter checks.

## Coding assistants

[Codex](AGENTS.md) and [Claude Code](CLAUDE.md) share one set of project rules. Select `ai` to use `$mac-dotfiles` in Codex or `/mac-dotfiles` in Claude Code. Both read [the same skill](docs/configuration.md#coding-assistants). Sign-in, SSH keys and Git identity stay local.

## Etymology

**ZBS** stands for **Zsh, Brew, Starship**. In Russian technical correspondence, ZBS is shorthand for “good.”

[Release notes](docs/release.md) · [MIT License](LICENSE)
