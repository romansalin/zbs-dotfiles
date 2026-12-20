# ZBS

This checkout is a chezmoi source. Start with the relevant part of README.md and
docs/guide.md. Inspect local changes before editing. Keep changes scoped to
the requested files and preserve the user's overrides.

- Edit source files here. For changes made on a live Mac first, inspect
  `chezmoi diff FILE` and use targeted `chezmoi re-add FILE`. Test repository edits
  with `./install.sh --check`, which uses a disposable home. Applying to the
  real home or publishing needs an explicit request.
- Keep shell entry points small. Environment and aliases live in
  `dot_config/zsh/`. Keep gl for history, gst for stash, gcm for commits and grb for recent branches.
  Test Git operations in temporary repositories.
- A new managed path belongs in `scripts/managed.txt` after review.
  Never include shell history, machine-local overrides, Git identity, SSH keys,
  VS Code sessions, assistant credentials or model caches. Check both the
  working tree and the Git history before publication.
- Use English throughout the repository. Keep the README, guide and offline
  command finder in sync. Check shell scripts with ShellCheck and workflows
  with actionlint.
