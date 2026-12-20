---
name: mac-dotfiles
description: Find, explain, change and verify macOS dotfiles managed by chezmoi. Use for ZBS shell and Git shortcuts, iTerm2, VS Code, Neovim, restoring a Mac or preparing dotfiles for publication. Skip routine Git and software development tasks in other projects.
---

# macOS dotfiles

Reply in the user's language. Preserve familiar shortcuts and keep the layout simple.
For questions about a setting, show the live path, how to open it and its effective value.
Inspect the configuration without changing it unless the user requests a change.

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
| Installation | Compare `~/.config/mac-setup/Brewfile` and `extensions.txt` with `brew list` and `code --list-extensions`. Check apps, code, gh, Git and Homebrew startup separately. Keep personal extensions out of the shared list. |
| Local notes | Access personal notes only when the user requests it. Keep notes and `~/.config/mac-setup/backup/` local. |

## Work with ZBS

Read `README.md` and `docs/guide.md`. Use English throughout the repository,
including shared configuration, skills, messages and the command finder.
Run `zbs keys` to open `docs/keys.html` and `zbs doctor` in a new interactive Zsh
for offline diagnostics. The optional `zbs audit` scans secrets locally and sends
package metadata to OSV. It also checks installed Homebrew formulae outside ZBS.
Run `zbs audit --secrets` from any directory for an offline scan of the ZBS
working tree and Git history. Check `scripts/managed.txt` before changing managed paths.

## Change a setting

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
Edit this skill in `dot_agents/skills/mac-dotfiles/` in the chezmoi source.
Codex reads `~/.agents/skills/mac-dotfiles/` directly. Claude Code follows
`~/.claude/skills/mac-dotfiles` to the same directory. Keep the link relative
and avoid a duplicate installation in the legacy Codex skills directory.
Keep assistant account and session directories out of the source.

Run `./install.sh --check` from the source root. It renders to a temporary home
and tests the layout and shell behavior. Report separately whether dependency
installation was tested on a clean Mac. Publishing, pushing or changing repository
visibility requires explicit authorization.
