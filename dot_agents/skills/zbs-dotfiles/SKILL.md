---
name: zbs-dotfiles
description: Help users find Mac shortcuts, review their terminal workflow with zbs insights, or manage chezmoi dotfiles. Use for questions about navigation, shell history, staging changes, repeated commands, or key bindings in zbs, Zsh, Git, iTerm2, VS Code and Neovim. Skip ordinary coding and Git operations unrelated to the user's setup.
---

# zbs dotfiles

Reply in the user's language. Preserve familiar shortcuts and keep the layout simple.
For questions about a setting, show the live path, how to open it and its effective value.
Inspect the configuration without changing it unless the user requests a change.

## Explain onboarding

For setup questions, read `docs/onboarding.md` in the trusted checkout.
Explain `./install.sh onboard --scan` or `zbs onboard`. For a custom source,
use the script in the trusted checkout. Never start discovery
or read personal configuration for onboarding without an explicit request.
Keep the inventory private. Do not ask for raw files or scan output.
Let the user choose imports and confirm the installation in the terminal.

## Answer everyday questions

For a how-to question, explain the steps. Leave the working tree, Git index
and settings alone. Use only the checks relevant to the question.

1. Search `"$(chezmoi source-path)/docs/keys.html"` as text for the task.
   For a Git workflow, check `docs/git.md` in the same source.
2. Check the relevant live definition below and its dependencies. Use
   `command -v` for tools such as `fzf` or `zoxide`. Check Git aliases in
   the user's project with `git config --show-origin --get alias.NAME`.
   An installed file alone does not mean the current shell loads it.
3. Prefer the active binding or alias over the cheatsheet. Check the relevant
   shortcut in interactive Zsh with `whence -v NAME` or `bindkey` for the
   specific key when available. A non-interactive shell can miss shortcuts.
4. Lead with the shortest verified shortcut and the keys to use. Give the
   standard equivalent when useful. If a shortcut is missing or unverified,
   say so and give a working alternative. Never invent a local alias.

| Task | With the relevant zbs tools | Alternative |
| --- | --- | --- |
| Stage whole files | `gadd`, **Tab** to mark files, **Enter** to stage, **Esc** to cancel | `git add -- FILE1 FILE2` |
| Stage part of a tracked file | `gap -- FILE`, **y** to stage a hunk, **n** to skip | `git add -p -- FILE` |
| Review staged changes | `gds` | `git diff --staged` |
| Find a visited directory | `zi` opens the zoxide picker | `cd -` returns only to the previous directory |
| Recall a command | **Ctrl+R** opens Atuin. **Tab** lets the user edit the selection. | Use the shell's configured history search. |

If "stage interactively" is ambiguous, offer both file and hunk selection.
For navigation and history, explain how to search without reading personal
history. Stop here unless the user needs setup help or requests a change.

## Review a workflow on request

Only run an analysis when the user explicitly asks to analyze their own
command usage. For general advice or a question about insights, explain
the feature without running it. Never inspect raw history, Atuin files,
`atuin stats`, or shell history exports. Never execute a report entry.

1. Explain that the aggregate counts reveal tool use and frequency.
   Use `zbs insights --days 30 --json` for a requested monthly review.
   Respect the requested period. Never widen it or change the database
   to get more matches. If the Zsh function is
   unavailable, use the trusted zbs checkout's `./install.sh insights`
   with the same options. If access fails, stop and explain the limitation.
2. Use only version 1 of the report format
   documented in `docs/insights-json.md`. Stop on invalid JSON, an unknown
   schema, a missing field, or an error. Do not request raw commands.
   Mention limited author filtering if reported.
3. Recommend up to three verified shortcuts by potential characters saved.
   Use only rows marked `verified` from a checked shell. Explain the counts
   and keep new alias ideas separate. If checks are missing, suggest a
   local review in the user's Zsh. Never automate commits, pushes or deletion.
4. For workflow reviews, skip the definition checks in the everyday section.
   Never print alias values, function bodies, Git configuration or its origin.
   Use only `whence -w NAME` with fixed catalog names for a type check.
   A type check alone cannot verify behavior. Never overwrite a
   binding. Show the exact proposed change and wait for approval.
5. For approved personal aliases, use `~/.config/zbs/local/shell.zsh`.
   Only edit shared aliases when explicitly requested. Do not save reports
   in the repository or include personal statistics in shared files.

## Locate the configuration

Run `chezmoi source-path`, `chezmoi managed -i files,symlinks` and `chezmoi status`.
If a checkout is open, compare it with the active source. Edit the requested copy.
Trust current files and effective values over this map.

| Area | Live files and checks |
| --- | --- |
| Shell startup | `~/.zprofile` adds Homebrew for login shells. `~/.zshrc` loads iTerm2 integration, Docker additions, modules, tools and plugins. |
| Environment | `zshenv` opens `~/.config/zsh/env.zsh` for interactive shells. The global `~/.zshenv` has a wider scope. |
| Shell shortcuts | `~/.config/zsh/aliases.zsh` defines navigation, eza, lg, mkcd, zbs and editing shortcuts. `zshconfig` opens the directory. Optional `local.zsh` is machine-specific and excluded via `.chezmoiignore`. |
| Git | `gitconfig` opens `~/.config/git/`. See `config` for shared settings and Delta, `aliases.gitconfig` for aliases and `ignore` for exclusions. Identity lives in the local `~/.gitconfig`. Run `git config --show-origin --get KEY` in the relevant checkout. |
| Git shortcuts | See `~/.config/zsh/git-aliases.zsh` and `git-functions.zsh`. Keep gl for history, gs for status, gst for stash, gcm for commit and grb for recent branches. Running gco without arguments opens fzf. |
| Appearance and search | See `~/.config/starship.toml`, `~/.config/atuin/config.toml`, `~/.config/bat/config` and `~/.config/btop/themes/Mocha.theme`. Select the btop theme in `~/.config/btop/btop.conf`. Ctrl+R opens Atuin. Ctrl+T and Option+C open fzf. Zsh handles the arrow keys. |
| iTerm2, VS Code, LazyGit | Under `~/Library/Application Support/`, see `iTerm2/DynamicProfiles/Mocha.json`, `Code/User/settings.json` and `lazygit/config.yml`. Check the active profile. For missing icons, verify that CoreText resolves JetBrainsMonoNF-Regular and Bold without falling back to Helvetica. |
| Neovim | See `~/.config/nvim/init.lua`, `lua/config/options.lua`, `lua/plugins/theme.lua` and `lazy-lock.json`. Run `nvim` for LazyVim. Mason packages and VS Code extensions install independently. |
| Installation | Compare `~/.config/zbs/Brewfile` and `extensions.txt` with `brew list` and `code --list-extensions`. Check apps, code, gh, Git and Homebrew startup separately. Keep personal extensions out of the shared list. |
| Local notes | Access personal notes only when the user requests it. Keep notes and `~/.local/state/zbs/backups/` local. |

## Work with zbs

Read `README.md` and `docs/guide.md`. Use English throughout the repository,
including shared configuration, skills, messages and the cheatsheet.
Open the cheatsheet with `zbs keys` only on request. Use `zbs doctor` in
interactive Zsh for setup diagnostics. The optional `zbs audit` scans secrets locally and sends
package metadata to OSV. It also checks installed Homebrew formulae outside zbs.
Run `zbs audit --secrets` from any directory for an offline scan of the zbs
working tree and Git history. Check `scripts/managed.txt` before changing managed paths.

## Manage settings with zbs

Use `zbs status --json` for configuration and `zbs doctor` for tool checks.
Inspect `zbs diff COMPONENT` before changes. Keep private output out of chat.
For an authorized change, use `zbs sync` to apply selected files or save
personal edits. Use `zbs edit vscode` for ambiguous changes. Never copy a
rendered template into the source. Review each portable change before
selecting **Update shared dotfiles**. Keep identity and machine data local.

For an update request, check `docs/maintenance.md` and use `zbs update --check`
for a static preview. Explain the selected channel and commit before trust.
Get explicit approval for incoming code and the file plan. Preserve local edits.
Never install software as part of an update. Use `zbs update --rollback`
for the source and settings together. Use `zbs recover` to resume an
approved operation. Never discard later work to force a rollback.

## Personal settings first

For an individual preference, suggest a local override by default. Only change
the shared source for an explicitly requested change to the public defaults.
Read `docs/configuration.md` for the examples. `zbs local` creates the directory
if needed and prints its path. Do not run it for a read-only question.

Use these files in `~/.config/zbs/local/` and preserve all other preferences.

- `vscode.json` merges objects and language sections after shared settings.
  Arrays replace lists. Remove a key to inherit the default. Never re-add
  generated settings.json or put personal values in the template.
- `git.config` follows shared defaults. Keep identity, conditional includes
  and personal exclusions intact. Check precedence in the relevant repository.
- `shell.zsh` runs last in interactive Zsh. Keep the previous
  `~/.config/zsh/local.zsh` unless the user requests migration.
- `packages.txt` accepts brew or cask and a name. `extensions.txt` accepts one
  ID per line with VS Code selected. Removing entries keeps software installed.

Never add these files to Git or chezmoi. Keep values, diffs and IDs private.
Use `zbs plan` for a preview. Only apply, install or start a shell that runs
personal code when authorized. Use `zbs doctor` for checks after installation.

## Change a shared setting

1. Inspect the target diff first. Preserve existing changes. For a plain file
   edited on the live Mac, verify it and run `chezmoi re-add "$file"` for that
   path only. Use `chezmoi add "$file"` for a new portable file. Edit templates
   in the source.
2. Review `chezmoi diff "$file"` for source edits. When authorized, run
   `chezmoi apply "$file"` for the reviewed path and `chezmoi verify "$file"`.
   Use a disposable destination for testing a publication checkout.
3. Check each changed Zsh file with `zsh -n`. Test a new shell with
   `zsh -lic 'whence -v gl gco ls; bindkey "^R"'`. Exercise Git shortcuts only
   in a temporary repository.
4. Report changes, checks and activation steps. A new tab or `reload` picks up
   Zsh changes.

## Prepare for publication

Inspect `git status --short --untracked-files=all`, candidate files, history and
remotes. Include untracked files in the review. Report only paths and categories
for suspected leaks. Commit only selected files. Commit authors and email addresses
remain visible even when the personal Git configuration is excluded.

Keep credentials, keys, shell history, logs, backups, application sessions,
Git identity and local overrides private. Include only reviewed skill files.
Edit this skill in `dot_agents/skills/zbs-dotfiles/` in the chezmoi source.
Codex reads `~/.agents/skills/zbs-dotfiles/` directly. Claude Code follows
`~/.claude/skills/zbs-dotfiles` to the same directory. Keep the link relative
and avoid a duplicate installation in the legacy Codex skills directory.
Keep assistant account and session directories out of the source.

Run `./install.sh --check` from the source root. It renders to a temporary home
and tests the layout and shell behavior. Report separately whether dependency
installation was tested on a clean Mac. Publishing, pushing or changing repository
visibility requires explicit authorization.
