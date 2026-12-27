# zbs roadmap

The priorities below can change. See [releases](https://github.com/romansalin/zbs-dotfiles/releases)
for features you can use today.

## Implemented for v0.5.0

- [Appearance](docs/guide.md#choose-colors) with four Catppuccin palettes and per-app selection.
- [Startup benchmarks](docs/guide.md#measure-startup) with local timing comparisons.
- [Workflow insights](docs/insights.md) with period comparisons and repeated command sequences.
- [Selective cleanup](docs/guide.md#review-disk-usage) with a read-only scan.
- [Update recovery](docs/maintenance.md#if-the-update-stops) after a verified undo.

See the [release notes](docs/release.md) for upgrade instructions.

## Future

### Ubuntu support

Keep the current release focused on macOS. Start Ubuntu work after the
installation and recovery tests pass on a clean Mac.

- [ ] Select the first Ubuntu LTS release and a desktop test environment.
- [ ] Specify which platforms support each CLI command, including recovery,
      updates, diagnostics and both audit modes.
- [ ] Reuse the component selection, verified backups, target list, Git
      functions and cheatsheet.
- [ ] Map packages and applications to Ubuntu installation methods.
- [ ] Check editor paths, extensions, terminal profiles and font resolution.
- [ ] Check Rust toolchain selection and Neovim data paths.
- [ ] Define platform-specific security checks and diagnostic messages.
- [ ] Test installation, cancellation, updates and recovery in a disposable
      Ubuntu desktop session.

Wait for tested requirements on both systems before adding a shared platform
abstraction.

## Released

- [v0.4.0](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.4.0)
  added Zsh command editing, history navigation and completion.
- [v0.3.0](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.3.0)
  added guided onboarding, development stacks, personal settings and update rollback.
- [v0.2.0](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.2.0)
  added local workflow insights, the main menu and optional container tools.
- [v0.1.0](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.1.0)
  introduced component selection, security checks, backups and recovery on macOS.
