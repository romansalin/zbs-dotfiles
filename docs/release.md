# zbs v0.3.0 (unreleased)

## Development stacks

Choose [Ruby, iOS, Android, JVM and Flutter](stacks.md) independently
in `zbs setup`. Preview a mobile setup with
`zbs plan --components ios,android,flutter`. Check which tools zbs can
reuse and which platform steps you need to complete manually.

- Keep the Ruby manager and project gems you already use.
- Check full Xcode, standalone Command Line Tools and iOS simulators.
- Reuse Android SDK tools and a single JDK for Android and JVM projects.
- Use Flutter's Dart and DevTools. Keep an existing SDK or FVM installation.
- Select VS Code or Neovim for the corresponding editor support.

## Upgrade from v0.2.0

The component catalog and Neovim target list changed. `zbs update` stops
before switching revisions. Review the diff and follow the
[manual update steps](maintenance.md#if-the-update-stops).
Keep your local edits. In the updated checkout, run `./install.sh --plan --select`
and review the selection. Use `./install.sh` to install the selected tools.

Existing saved selections keep their components. Without a selection, the
wizard still starts with shell, Git and security. Explicit `--components all`
now includes Android Studio and Flutter, which can require large downloads.
File recovery does not uninstall software.

[Installation](install.md) · [Recovery](install.md#restore-a-backup) ·
[Previous release](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.2.0)
