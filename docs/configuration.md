# Configure zbs

[User guide](guide.md) · [Git](git.md) · [Coding assistants](#coding-assistants)

Start with `zbs diff` to see what differs on this Mac. Before you sync,
decide where you want the change to live.

| Goal | What to do |
| --- | --- |
| Keep a preference on this Mac | [Edit a local file](#local-settings) or [save a VS Code edit](#save-an-edit-from-vs-code). |
| Share a change with other Macs | [Review the change](#share-an-edit) and commit only the portable settings. |
| Replace a local edit with the shared defaults | [Apply the shared settings](#restore-the-shared-settings). Local overrides still apply. |
| Add software | [Choose components](install.md#choose-components) or [add personal packages](#personal-homebrew-packages). |
| Configure an editor or assistant | [Editor and tools](#editor-and-tools) · [Coding assistants](#coding-assistants) |

For software updates, see [maintenance](maintenance.md).

## Review changes

Run `zbs status` to check the saved selection. Use `zbs status --json` for scripts.
The report includes file names, counts, the checkout version and revision,
the last backup ID and pending operations. Personal settings count separately.
The software check reads local Homebrew directories and the default VS Code
extension index. Custom profiles can give different results. Use `zbs doctor`
to check that tools work.

Enter `zbs diff` to compare the expected files with this Mac. Use
`zbs diff shell`, `zbs diff git` or `zbs diff vscode` to limit the list.
The comparison includes personal settings and file permissions. The standard
output hides most values. In a private terminal, use `zbs diff --private`
to see all lines. This can show secrets.

The action you choose in `zbs sync` determines which files change.

| Menu action | Destination |
| --- | --- |
| **Save changes as personal overrides** | Supported settings in `~/.config/zbs/local/` |
| **Update shared dotfiles** | Files in your chezmoi source, ready for review in Git |
| **Apply shared configuration to this Mac** | Managed files in your home directory |

### Save an edit from VS Code

1. Save your settings in VS Code and close it.
2. Enter `zbs sync vscode`. Select **Save changes as personal overrides**.
3. Check the destination and confirm. zbs adds the changed keys to
   `vscode.json`. It keeps other personal keys.
4. If zbs offers to apply the result, review the file and confirm.
   For comments, removed keys or ambiguous edits, use `zbs edit vscode`.
   Select **Personal settings** and edit the required keys.

If you also edited `vscode.json`, sync keeps pending preferences that do
not conflict with the editor changes. If you changed the same key in both
places, or zbs cannot verify the previous settings, sync stops before it
writes the personal file. Use `zbs edit vscode` to review the key manually.

### Share an edit

1. Enter `zbs sync shell`. If there are several files, press **Space** to
   select files. Press **Enter**.
2. Select **Update shared dotfiles**. Review the destination and changes.
3. Confirm only portable settings. Examine `git diff` in the source.
   zbs leaves the changes uncommitted.

Automatic import accepts a small set of appended shell aliases, Neovim
options and Boolean changes in Git, Starship and Neovim. For other changes,
use `zbs edit` and select **Shared configuration**. Copy only the portable
part. Keep identity, credentials and machine paths out of shared files.
Edit the VS Code template directly. Never copy the rendered file over it.

### Keep shell and Git edits private

For personal shell and Git settings, sync can extract appended shell lines
and complete Git sections. Move identity, includes and global exclusion
settings manually. Relative includes can point to different files after
a move. Check the result before you remove duplicate
lines from the managed files. Use `zbs edit shell` or `zbs edit git` for
other changes. The editor order is VISUAL, EDITOR, Neovim, Vim, vi and nano.
Use a command such as `code --wait` so zbs waits until you finish editing.

### Edit a software list

Use `zbs edit packages` or `zbs edit extensions` to edit a personal list or
the shared catalog. After a shared edit, review the changes to the exported
lists. Confirm **Refresh** to save the lists. Select **Review** to examine
the installation plan. Installation requires separate confirmation.

### Restore the shared settings

Enter `zbs sync`. Select the files and **Apply shared configuration to this Mac**.
Review the preview and confirm. This operation saves a backup and keeps
personal settings. Remove unwanted personal keys with `zbs edit` first.
Use `zbs undo` for the last managed file change. Back up personal and
source files separately. Press **Esc** before confirmation to cancel.

## Local settings

Keep preferences for this Mac in `~/.config/zbs/local/`. All six files are optional.
You can use the public repository without a fork. If your version has no
`zbs local` command, [update first](maintenance.md#first-update-with-personal-settings).

Before installation, run `./install.sh local` in the checkout. After installation,
run `zbs local`. Both commands create the directory and print its path.
Create only the files you need.

| File | When your changes take effect |
| --- | --- |
| [vscode.json](#personal-vs-code-settings) | When you apply the VS Code component |
| [git.config](#personal-git-settings) | On the next Git command with the zbs Git configuration |
| [shell.zsh](#personal-shell-settings) | In the next interactive Zsh session |
| [packages.txt](#personal-homebrew-packages) | After you confirm installation with any selection |
| [extensions.txt](#personal-vs-code-extensions) | After you confirm installation with VS Code selected |
| [theme.json](guide.md#choose-colors) | After you confirm a theme change or render the selected applications |

### Apply local changes

For a first installation, run [`./install.sh`](install.md#choose-how-to-install)
from the checkout. For an existing installation, follow these steps.

1. Edit the local file. For example, run `cd "$(zbs local)"` and open
   [vscode.json](#personal-vs-code-settings) to change VS Code settings.
2. Save the file and close VS Code. Run `zbs plan` to preview the saved selection.
3. Run `zbs apply` for the saved selection or `zbs setup` to change components.
   Review the changes before you confirm. If you edit a local file during
   the preview, start again.
4. Open a new tab and run `zbs doctor`. Use `zbs doctor --deep` for
   additional checks of the selected tools.

### Personal VS Code settings

Put only the keys you want to change in `vscode.json`. This example keeps
the Python formatter and disables two kinds of hints if you use
[ty](https://github.com/astral-sh/ty-vscode/blob/main/package.json).

```json
{
  "ty.inlayHints.variableTypes": false,
  "ty.inlayHints.callArgumentNames": false,
  "[python]": {
    "editor.formatOnSave": true
  },
  "files.exclude": {
    "**/.ruff_cache": false
  }
}
```

The [shared template](../scripts/vscode.json.tmpl) selects formatters first.
The [chezmoi target](../private_Library/Application%20Support/private_Code/User/settings.json.tmpl)
then merges matching objects recursively, including language sections.
Dots in a key are literal. Personal values replace other values, including
arrays. An empty array clears a list. `null` is a value. To return to a
shared value, remove the key or file and apply again. VS Code workspace
settings can still take precedence.

Use a UTF-8 JSON object with unique keys. Omit comments and trailing commas.
Invalid JSON stops rendering and leaves the working settings file in place.
To migrate changes from the VS Code settings editor, copy the keys you need
to `vscode.json` before you apply. Never copy the generated file to the source.

### Personal Git settings

Add standard Git sections to `git.config`.

```gitconfig
[alias]
    shortlog-me = shortlog -sn
[core]
    editor = code --wait
[fetch]
    prune = false
```

The shared `~/.config/git/config` loads the shared aliases and defaults,
then includes your file. Git reads `~/.gitconfig` later. Keep your identity
and existing `includeIf` rules there. Repository settings can take precedence.
Git applies its usual rules for options with multiple values. The installer
preserves an existing `~/.config/git/ignore`. To undo an override, remove it
and run Git again.

### Personal shell settings

Add your environment, shortcuts and version manager setup to `shell.zsh`.

```zsh
export EDITOR=vi
path=("$HOME/bin" $path)
alias pyt='uv run pytest'
project_root() { git rev-parse --show-toplevel; }
if (( $+commands[mise] )); then
  eval "$(mise activate zsh)"
fi
```

Zsh reads the shared environment and aliases, then `~/.config/zsh/local.zsh`
if present. It initializes interactive tools and reads `shell.zsh` last.
To remove a setting, delete its definition and start a fresh session.

You can continue to use `zshlocal` for the previous file. To migrate, save
a private copy of that file, move the definitions you need to `shell.zsh`
and comment out the originals. Check a new tab before you remove anything.
Run each manager setup only once. zbs leaves both files in place.

### Personal Homebrew packages

Use `packages.txt` for additional formulae and casks.

```text
# Local databases
brew postgresql@17
brew redis

cask raycast
```

Use one `brew NAME` or `cask NAME` per line. Start the name with a lowercase
ASCII letter or digit. You can also use `@`, `+`, `_`, `.` and `-` after
the first character. Omit quotes, tap paths, options and Ruby expressions.
zbs skips duplicates, installed packages and entries that the selected
catalog already covers. The catalog retains its SDK checks.

### Personal VS Code extensions

Use one `publisher.extension` ID per line in `extensions.txt`.

```text
# Python tools
astral-sh.ty
editorconfig.editorconfig
```

Both lists accept blank lines and comments. Use `#` at the start of a line
or after a space.
Extension IDs are case-insensitive. zbs skips installed IDs and duplicates
in the selected components. Enter `zbs extensions` to install only missing
extensions. Select VS Code first. Removing a line from either list leaves
the software installed.

### Privacy, updates and recovery

- Use readable regular UTF-8 files. zbs rejects symbolic links in the local
  path and checks all six files before installation. It checks shell syntax
  without sourcing the file and Git syntax without following includes.
  Git itself follows includes and links. Only use settings and code you trust.
- The standard preview and both doctor commands use counts for personal
  software. Onboarding shows the names of items you can import.
  Review the lists privately before you confirm. `--diff` and
  `chezmoi diff` can show personal values. Keep secrets out of settings.
- The shared [catalog](../scripts/components.json) and exported lists stay
  unchanged. Never add the local directory to chezmoi or Git. Back it up
  separately. zbs backups can contain the generated VS Code settings.
- To check applied files and links, enter `chezmoi verify --include=files,symlinks`.
  A full `chezmoi diff` can also report pre-existing directory permissions.
  zbs preserves the permissions of existing directories.
- Review pending changes before [an update](maintenance.md#update-the-configuration). The update keeps your local
  files and renders the selected settings with the new defaults. Use
  `zbs apply` for new software. Changing the selection keeps local files too.
- A theme backup includes the previous local palette selection and changed files.
- Restore and undo recover the saved targets and selection. For an
  [onboarding import](onboarding.md#repeat-or-cancel), they also recover
  the local files that the import changed. These can include `vscode.json`,
  `packages.txt` and `extensions.txt`. If the import created a file, restore
  removes it after confirmation and a new backup. Other overrides stay in
  place. Review `zbs plan` before you apply again. If zbs is inactive, use
  `zbs setup`.

## Shared settings

The [installer](install.md) uses chezmoi to copy files from the source to
your home directory. Each file that chezmoi manages is a target.

Use these shortcuts to find the shared files.

- `zshenv` opens `~/.config/zsh/env.zsh` for shell variables.
- `zshaliases` opens `~/.config/zsh/aliases.zsh` for shell shortcuts.
- `gitconfig` opens `~/.config/git/` for Git settings.
- `dotfiles` opens the zbs source. Run `chezmoi source-path` to see its path.

These shortcuts use VS Code when `code` is available. Otherwise, they open
files with `$EDITOR` and change the working directory for directory shortcuts.

To find the file that sets the Git pager, enter
`git config --show-origin --get core.pager`.

### Copy a target to the source

Use this procedure for a file that you changed on the Mac.
The example uses the file that `zshaliases` opens. To keep a shortcut on
this Mac only, add it to [shell.zsh](#personal-shell-settings) instead.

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
the active languages. Use [vscode.json](#personal-vs-code-settings) for this Mac.
Do not replace it with the generated file from your Mac.

zbs puts the
[merged settings](../private_Library/Application%20Support/private_Code/User/settings.json.tmpl)
in `~/Library/Application Support/Code/User/settings.json`.
Workspace settings can override these user settings.

The shared configuration hides some directories in VS Code.

- **Hidden in Explorer and search** — `.venv`, `node_modules`, `.ruff_cache`,
  `__pycache__`, `.vite`, `target/debug/incremental` and `target/release/incremental`.
- **Visible in Explorer and hidden in search** — `dist` and `target/debug`.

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

- **Codex** uses `$zbs-dotfiles`. The skill lives in `~/.agents/skills/zbs-dotfiles/`.
- **Claude Code** uses `/zbs-dotfiles`. Its link is `~/.claude/skills/zbs-dotfiles`.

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
