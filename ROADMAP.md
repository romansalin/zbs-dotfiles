# zbs roadmap

The priorities below can change. See [releases](https://github.com/romansalin/zbs-dotfiles/releases)
for features you can use today.

## Implemented for v0.3.0

- **Onboarding and migration.** [Discover local tools](docs/onboarding.md),
  review component suggestions and import selected preferences with
  `zbs onboard`. Use `zbs onboard --scan` for suggestions only.
- **Development stacks.** Select [SDKs and developer tools](docs/stacks.md)
  and check existing installations before setup.
- **Personal settings.** Keep [personal preferences](docs/configuration.md#local-settings),
  packages and extensions outside the shared repository.
- **Configuration management.** Use `zbs status`, `zbs diff`, `zbs sync` and
  `zbs edit` to review and manage [settings](docs/configuration.md#review-changes).
- **Updates and migrations.** [Preview an update](docs/maintenance.md#update-the-configuration),
  resolve conflicts and restore the last revision and settings.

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

- [v0.2.0](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.2.0)
  added local workflow insights, the main menu and optional container tools.
- [v0.1.0](https://github.com/romansalin/zbs-dotfiles/releases/tag/v0.1.0)
  introduced component selection, security checks, backups and recovery on macOS.
