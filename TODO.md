# zbs roadmap

## Workflow insights (deferred)

- [ ] Distinguish repeated workflows from commands that happen to run together.
      Rank sequences by support, confidence, lift and the number of active days.
- [ ] Measure gaps from the end of each command to the start of the next.
      Count independent occurrences and suppress overlapping or cyclic duplicates.
- [ ] Explain results in plain language with counts, active days and typical gaps.
      Test with synthetic histories that include unrelated tasks and one-off bursts.

Keep analysis local and deterministic. Use the Python standard library and
the existing command catalog. Keep arguments out of reports.

## Mobile development (deferred)

- [ ] Add an optional iOS component for Swift, Xcode and simulator checks.
- [ ] Add an optional Android component for Kotlin, Android Studio and SDK checks.

## Ubuntu support (deferred)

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
