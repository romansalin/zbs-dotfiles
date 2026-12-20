# zbs v0.1.0

## Release notes

zbs configures a macOS development environment with Zsh and Homebrew.
You can test the configuration in a temporary home directory.

- Select components for your editors, languages and terminal.
- Compare proposed changes with your files before installation.
- Search the offline cheatsheet for all zbs aliases, public shell functions and CLI commands.
- Ask Codex or Claude Code about your shortcuts with the optional [shared skill](configuration.md#coding-assistants).
- Use local backups to restore files and symbolic links.
- Undo a file change or continue an interrupted restore.
- Check installed tools, fonts and plugin commits with `zbs doctor --deep`.
- Check the lazy.nvim commit before Neovim loads the plugin manager.
- Update the selected configuration from a Git upstream.
- Scan zbs for secrets and examine the security settings on your Mac.

## Requirements and limits

zbs requires Apple Command Line Tools, Homebrew and Python 3.9 or later.
The installer supports the Homebrew paths for Apple silicon and Intel.
The test suite passed on Apple silicon and Intel runners with macOS 26.
The full installation and restore passed on Apple silicon.
Full installation on Intel remains unverified. See the
[Homebrew limitations](install.md#before-installation).

The backup excludes installed software and the source repository.
The full audit uses network services. The secrets scan works offline.

[Installation](install.md) · [Recovery](install.md#restore-a-backup) ·
[Audit coverage](security.md)
