# Configure zbs

[User guide](guide.md) · [Git](git.md) · [Coding assistants](#coding-assistants)

Use [the component list](install.md#choose-components) to select your tools.
For software updates, refer to [maintenance](maintenance.md).

## Local settings

1. Enter `zshlocal` to open `~/.config/zsh/local.zsh`.
2. Add the settings for this Mac.
3. Save the file.
4. Open a new terminal tab.

Zsh reads `local.zsh` after the shared settings.
zbs does not manage `local.zsh` or the Git author data in `~/.gitconfig`.
The shortcuts use VS Code if the `code` command is available.
Otherwise they open files in `$EDITOR` and change directories with `cd`.

## Shared settings

The [installer](install.md) uses chezmoi to copy files from the source to
your home directory. Each file that chezmoi manages is a target.

| Command | File or directory | Contents |
| --- | --- | --- |
| `zshenv` | `~/.config/zsh/env.zsh` | Shell variables |
| `zshaliases` | `~/.config/zsh/aliases.zsh` | Shell shortcuts |
| `gitconfig` | `~/.config/git/` | Git settings |
| `dotfiles` | Output of `chezmoi source-path` | zbs source |

To find the file that sets the Git pager, enter
`git config --show-origin --get core.pager`.

### Copy a target to the source

Use this procedure for a file that you changed on the Mac.
The example uses the file that `zshaliases` opens.

1. Enter `chezmoi status`.
2. Enter `chezmoi diff ~/.config/zsh/aliases.zsh`.
3. Make sure that the target contains no personal data.
4. Enter `chezmoi re-add ~/.config/zsh/aliases.zsh`.
5. In the source, enter `git diff -- dot_config/zsh/aliases.zsh`.
6. Before a commit, examine the staged changes with `gds`.

### Copy a source file to the target

Use this procedure after a change to `dot_config/zsh/aliases.zsh` in the source.

1. Enter `chezmoi diff ~/.config/zsh/aliases.zsh`.
2. To keep local changes in the target, first save a copy in a different
   directory.
3. Enter `chezmoi apply ~/.config/zsh/aliases.zsh`.
4. Enter `chezmoi verify ~/.config/zsh/aliases.zsh`.
5. Open a new terminal tab. You can also use `reload` in the active tab.

## Editor and tools

In LazyVim, enter `:Mason` to see the language tools.
Mason supplies shfmt. For Lua Language Server and StyLua, zbs reuses
commands on PATH. Keep custom PATH entries in `~/.config/zsh/local.zsh`
even if you select only Neovim. After plugin restore, zbs asks Mason
to install only tools that are still missing.
VS Code extensions do not install language servers for Neovim.
To find a key mapping in LazyVim, press **Space s k** in normal mode.

In VS Code, press **⌘⇧P** to open the command palette.
To format the document, press **⇧⌥F**.
The project settings control automatic formatting when you save a file.

### Project tools

| Project | Tools |
| --- | --- |
| [Web](stacks.md#web) | Node.js, ESLint, Prettier, Tailwind CSS |
| [Python](stacks.md#python) | uv, Pylance, Black, Ruff, Python Debugger |
| [Go](stacks.md#go) | Go, gopls, Delve |
| [C++](stacks.md#c-with-cmake) | Apple Clang, CMake Tools, Ninja |
| [Rust](stacks.md#rust) | Rust stable, rust-analyzer, Clippy, rustfmt, CodeLLDB |
| [Ruby](stacks.md#ruby) | Ruby LSP, project Bundler and RuboCop |
| [iOS](stacks.md#ios) | Swift, SwiftFormat, xcbeautify and SwiftLint with Xcode |
| [Android](stacks.md#android) | Android Studio, SDK Platform Tools and project Kotlin |
| [JVM](stacks.md#jvm) | Java, Kotlin builds and Extension Pack for Java |
| [Flutter](stacks.md#flutter) | Flutter and Dart extensions, SDK DevTools |
| [.NET](stacks.md#net) | .NET SDK, NuGet and Microsoft C# |
| [PHP](stacks.md#php) | PHP, Composer and Intelephense |
| [DevOps](stacks.md#devops) | Microsoft Kubernetes and HashiCorp Terraform extensions |
| [Elixir](stacks.md#elixir) | Erlang/OTP, Mix and ElixirLS |
| [Lua](stacks.md#lua) | LuaRocks, StyLua and LuaLS |
| [Zig](stacks.md#zig) | Zig Language and ZLS |
| SQL | SQLTools and drivers for SQLite, MySQL and PostgreSQL |
| [Containers](stacks.md#containers) | Docker CLI, Compose and Container Tools with VS Code |
| Infrastructure | GitHub Actions, ShellCheck, YAML |

- For a web project, install the dependencies from the project lockfile.
- For a uv project, enter `uv sync`. Select the Python interpreter in VS Code.
- For Go, enter `go test ./...` in the root directory of the module.
- For C++, select the compiler. Then configure the CMake project.
- For Rust, enter `cargo check` in the crate directory.
- For SQL, configure each connection locally.
  zbs supplies no database servers or passwords.
- If you use containers, install a container runtime.

With `nvim`, `~/.config/nvim/init.lua` reads your saved component selection.
Start Neovim from the project environment. For the selected stacks,
LazyVim uses Ruby LSP, SourceKit-LSP (Swift files), Dart, OmniSharp,
Intelephense, Terraform LS, Helm LS, ElixirLS and ZLS if their commands
are on PATH. Neovim can also use servers that you installed with Mason.
zbs reuses ElixirLS and ZLS in the Mason directory.
LazyVim also supports Lua for its own configuration.

### VS Code settings

zbs uses a template for VS Code. The template selects formatters for
the active languages. Edit the template in the source.
Do not replace it with the generated file from your Mac.

zbs puts the
[shared settings](../private_Library/Application%20Support/private_Code/User/settings.json.tmpl)
in `~/Library/Application Support/Code/User/settings.json`.
Workspace settings can override the shared settings.

| Directory | In Explorer | In standard search results |
| --- | --- | --- |
| `.ruff_cache`, `__pycache__`, `.vite` | No | No |
| `target/debug/incremental`, `target/release/incremental` | No | No |
| `.venv`, `node_modules`, `dist`, `target/debug` | Yes | No |

To include these directories in a search, deselect
**Use Exclude Settings and Ignore Files** in Search.
The file watcher ignores changes in some cache directories.
These settings do not change the files on disk or the Git index.

The shared settings disable inline Git blame and GitLens author annotations.
To find the author of a line, use the GitLens history view or enter
`git blame -- PATH`.

The shared settings add two trusted URLs for the JSON schemas in Catppuccin
3.19.0.
Before you add a trusted URL, compare the URL with the schema reference in the
installed extension manifest.

## Coding assistants

Codex reads the repository instructions in [AGENTS.md](../AGENTS.md).
Claude Code imports the same instructions through [CLAUDE.md](../CLAUDE.md).
zbs does not install the assistants or supply account data.

1. Select `ai` in the [installation wizard](install.md#choose-components) to
   install the [shared skill](../dot_agents/skills/zbs-dotfiles/SKILL.md).
2. Install the applicable assistant.
3. Sign in to your account.
4. Start a new session.
5. Ask about your shortcuts. To select the skill explicitly, enter the
   command for your assistant before your question.

| Assistant | Command | Skill directory |
| --- | --- | --- |
| Codex | `$zbs-dotfiles` | `~/.agents/skills/zbs-dotfiles/` |
| Claude Code | `/zbs-dotfiles` | `~/.claude/skills/zbs-dotfiles` |

The skill is available across local projects for your user account.
It directs the assistant to compare the [cheatsheet](keys.html) with the
active configuration and check the tools for your task. For example, ask
“How do I edit a command from history before I run it?” With the zbs
Atuin bindings, press **Ctrl+R**, select the command and press **Tab**.

The skill also helps you find settings and compare the targets with the source.
Claude Code uses a relative symbolic link to the directory that Codex reads.
Both assistants use the same `SKILL.md` file.
The file `agents/openai.yaml` contains interface data for Codex.

### Move a previous installation of the skill

The previous name was `mac-dotfiles`. Check `~/.agents/skills/`,
`~/.codex/skills/` and `~/.claude/skills/` for that name.

1. Compare each previous copy with `dot_agents/skills/zbs-dotfiles/` in
   the source. Save your local changes outside the skill directories.
2. If `~/.claude/skills/mac-dotfiles` is a symbolic link to the old skill,
   remove only the link. Move any old skill directories outside the search paths.
3. Select `ai` during installation. Start a new assistant session.

To change the shared skill, edit `dot_agents/skills/zbs-dotfiles/SKILL.md` in
the source.
