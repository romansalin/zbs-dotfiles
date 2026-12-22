# zbs roadmap

The priorities below can change. See [releases](https://github.com/romansalin/zbs-dotfiles/releases)
for features you can use today.

## Implemented for v0.4.0

- **Command editing.** [Move by path segment](docs/guide.md#edit-a-command),
  cut a word or a line and edit long commands in your editor.
- **History and completion.** [Browse matching commands](docs/guide.md#browse-command-history)
  with the arrow keys and complete zbs commands, options and components with Tab.
- **Cheatsheet.** Find [terminal shortcuts](docs/keys.html), Finder commands
  and clipboard examples by task.

See the [release notes](docs/release.md) for upgrade instructions and limitations.

## Future

### Workflow insights

- [ ] Distinguish repeated workflows from commands that happen to run together.
      Rank sequences by support, confidence, lift and the number of active days.
- [ ] Measure gaps from the end of each command to the start of the next.
      Count independent occurrences and suppress overlapping or cyclic duplicates.
- [ ] Explain results in plain language with counts, active days and typical gaps.
      Test with synthetic histories that include unrelated tasks and one-off bursts.

Keep analysis local and deterministic. Use the Python standard library and
the existing command catalog. Keep arguments out of reports.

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

- [v0.3.0](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.3.0)
  added guided onboarding, development stacks, personal settings and update rollback.
- [v0.2.0](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.2.0)
  added local workflow insights, the main menu and optional container tools.
- [v0.1.0](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.1.0)
  introduced component selection, security checks, backups and recovery on macOS.
