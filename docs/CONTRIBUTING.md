# Contribute to zbs

[README](../README.md) · [User guide](guide.md) · [Security checks](security.md)

## Prepare a change

1. Clone zbs into a directory that is different from your chezmoi source.
2. In that copy, create a branch for the change.
3. Change the files in the repository.
4. If you add a target, add its path to the
   [target list](../scripts/managed.txt).
5. Update the applicable instructions and the [cheatsheet](keys.html).

Add one copyable example per alias, public Zsh function and CLI command.
Use the form `command|description` in `docs/keys.html`.
Group equivalent commands on one line, for example `gs|git st|git s|Show Git status`.
The [coverage tests](../tests/test_cheatsheet.py) compare the examples with
the Zsh definitions, Git configuration and CLI command list.

Use English for all repository files. Use
[ASD-STE100 Issue 9](https://www.asd-ste100.org/about_STE.html)
for the user procedures. Use a conversational style for the README.

## Change a component

Edit [components.json](../scripts/components.json) for package names, casks,
commands, paths, formatter IDs and extension selection.
The installer uses this file to build the installation plan.
Put packages that require SDK discovery under the component's `conditional`
key. Keep platform checks in [stacks.py](../src/zbs/stacks.py).
For a formula with several commands or a runtime dependency, update
[toolchains.py](../src/zbs/toolchains.py). List each runtime before the
formulae that require it.
Older CLIs ignore this key and stop at the full Brewfile comparison before
they can install additional SDKs.
Keep the full Brewfile and extension list in agreement with the catalog.
Use `./install.sh --check` to verify both lists.
Do not export the installed software inventory from a personal Mac.

## Maintain the migration history

The [migration history](../scripts/migrations.json) uses format 1.
Append steps with consecutive integer versions. Keep published steps
unchanged. The new updater checks the existing prefix and applies the
remaining steps in order. A single update can cross several versions.

```json
{
  "format": 1,
  "steps": [
    {"version": 1, "rename": {"oldtools": "tools"}},
    {"version": 2, "move": {".oldrc": ".newrc"}, "remove": ["legacy"]},
    {"version": 3, "vscode": {"old.option": ["[python]", "new.option"]}}
  ]
}
```

Each map uses old names as keys and new names as values. Use the catalog
and managed list for additions. Update the corresponding source files and
templates for changes to file structure. Use **move** to associate a new
path with its old file. A move keeps the old path. Review edits at both
paths. Use **remove** to retire a name before you reuse it. The optional **vscode** map moves a literal
top-level key to a list of nested keys in memory. The personal file stays
unchanged during updates. The next personal sync saves the new structure.
If two keys conflict, review `vscode.json` manually before you continue.
A backup that contains retired paths can fail the current path check.
Use update rollback for the latest transition. Review older copies manually.

## Test the repository

The [zbs checks workflow](../.github/workflows/check.yml) tests two architectures.
One uses Apple silicon (`arm64`). The other uses Intel (`x86_64`).
Each job verifies the architecture and runs the same tests.
If one job fails, the other job continues.

Pushes, pull requests and the weekly schedule run quick tests on both
architectures. These cover the CLI, the cheatsheet, checkout checks and
backup snapshots, offline audit behavior and interrupted Git transitions.
Both jobs also test Neovim startup, lint the checkout,
exercise a disposable home and build and test the installed CLI.

To run the full test suite, select **Actions → zbs checks → Run workflow**
and choose a branch. Manual runs allow 45 minutes per architecture for the
full suite, including installation, updates and recovery. A manual run on
`main` also [publishes the cheatsheet](#publish-the-cheatsheet) after all
checks pass.

The Apple silicon job uses Homebrew. The Intel job uses
[upstream archives](../scripts/intel-tools.txt) for the test tools.
[The setup script](../scripts/ci-intel.sh) checks each SHA-256 digest
before extraction. Review the release and digest together for each update.
The Intel job tests zbs on Intel. Use the separate installation workflow
to check Homebrew package availability.

Use the root directory of the zbs repository for these tests.

1. Install the test tools with the command below.

   ```sh
   brew install chezmoi fzf atuin starship git-delta \
     shellcheck actionlint gitleaks uv neovim osv-scanner
   ```

2. Enter `./install.sh --check`. The test uses a temporary home directory.
   To check only the rendered configuration, enter `./install.sh --check --render`.
   This option skips the documentation checks and the interactive shell test.
3. Enter `shellcheck install.sh scripts/*.sh` to examine the shell scripts.
4. Enter `actionlint` to examine the workflows.
5. Enter `./scripts/audit.sh --secrets` to scan this repository and its Git
   history.

The checkout and the installed CLI use [the same checks](../src/zbs/check.py).
The [Zsh script](../scripts/test-git.zsh) tests key bindings and Git commands
in a temporary repository. The real installation test runs separately.

## Test the Python tools

Use Python 3.11 or later for development. The installer requires Python 3.9
or later. To select a development interpreter, enter `export UV_PYTHON=3.13`.

1. Enter `uv run --locked pytest -q`.
2. Enter `uv run --locked ruff check src scripts tests`.
3. Enter `uv run --locked ruff format --check src scripts tests`.

The tests use temporary homes and a local Git remote.
The installer tests use substitutes for package and editor commands.
The component tests read the [catalog](../scripts/components.json) and check
each component pair in all four selection states. They repeat the cases
with and without VS Code. The number of cases grows quadratically.
Add a separate test for each interaction that requires more components.
These tests do not install software.
The terminal tests check the extension preview, cancellation and confirmation.
The failure tests interrupt installation, updates and recovery in temporary
homes. They check the backup ID and the files after recovery.
Use a [clean Mac](#test-on-a-clean-mac) for a full installation test.
For the portable recovery tests, enter
`uv run --locked pytest -q tests/test_snapshots.py`.

Use the Arrange, Act, Assert pattern.
Prepare the test data in a fixture or in the first block.
Do one operation in the second block.
Compare the result with the expected state in the last block.

## Test the dependency checks

These tests use the network. Run them on a disposable Mac.

1. Enter `uv run --locked python scripts/check_locks.py uv`.
2. Enter `uv run --locked python scripts/check_locks.py nvim`.
3. Enter `uv run --locked pytest -q tests/online_scanners.py`.

The first two commands check the dependency files against OSV.
The last command checks the Homebrew and OSV-Scanner interfaces.
It downloads the specified lazy.nvim commit in a temporary home.
The test uses local repositories to check a plugin that LazyVim adds
after the first installation pass. It verifies which version Neovim loads.
The startup code temporarily disables `lazy.manage.lock.update`.
Check this internal function when you change the lazy.nvim pin.
If you change that commit, review the upstream changes first.
Update the pin in `init.lua` and the entry in `lazy-lock.json` together.

## Test VS Code formatters

The **VS Code formatters** job runs on a GitHub-hosted macOS runner.
It uses a new profile, a separate extension directory and sample files.
It keeps the runner's normal home directory.
The job checks the selected formatter ID and starts each extension.
It runs **Format Document** on TypeScript, Python, Go and Rust files.
The test compares the saved text with the expected output.
The offline test suite does not run the editor.

## Build the CLI

Use `./install.sh` from the checkout as the primary entry point.
The [Python package](../src/zbs/cli.py) also provides a standalone CLI.
The CLI reads the dotfiles and component list from a zbs checkout.
The package has no runtime dependencies outside the Python standard library.
The [project file](../pyproject.toml) specifies the development tools.

1. Enter `uv sync --locked`.
2. Enter `uv run --locked zbs --help`.
3. Enter `uv build` to make a source archive and a wheel in `dist/`.
4. Install the wheel in an empty virtual environment.
5. Enter `zbs --source PATH check` with the absolute path of the checkout.

The installed CLI uses the active chezmoi source by default.
Use `--source` only for a checkout that you trust.
The shell function normally uses the active source. For discovery, see
[custom sources](onboarding.md#keep-an-existing-chezmoi-source).

## Test installation on GitHub

The [installation workflow](../.github/workflows/installation.yml) runs
only on request. It uses separate GitHub-hosted Macs for Apple silicon
and Intel. The runner images contain development tools.

1. Open **Actions → zbs installation → Run workflow**.
2. Select a trusted branch or tag and select **Run workflow**.
3. Open both jobs. Check the architecture, macOS version and commit.
4. Examine the audit results and the final file comparison.

Each job installs chezmoi for the preview. It adds missing test files for
Zsh, VS Code, Git exclusions, personal settings and a relative skill link.
It supplies a fallback Git author without editing `~/.gitconfig`.
It checks cancellation, installs all components twice and checks that
Git, Zsh and VS Code use the expected preferences. It compares the files
and confirms that the first undo point is available.
It runs `zbs doctor`, `zbs doctor --deep` and both audits.
For the deep check, the job sets the Docker endpoint to a missing local socket.
Compose must pass. The unavailable engine must be the only item for review.
The offline scan and scanner errors can stop the test.
Online findings and incomplete coverage produce a warning.
The audit includes the runner's security settings and preinstalled packages.

The job verifies the backups and restores the first one.
It checks file contents, permissions, links and previously absent targets.
It also checks that zbs is inactive and chezmoi manages no targets.
The workflow does not deploy Pages.
Use a [clean Mac](#test-on-a-clean-mac) for the visual checks.

## Test on a clean Mac

Use a disposable macOS machine with no personal accounts, files or keys.
The full installation downloads software and changes the test machine.

1. Complete [Before installation](install.md#before-installation).
2. Copy the release checkout to `~/.local/share/chezmoi` on the test Mac.
3. In the source, enter `./install.sh --plan --components all`.
4. Enter `./install.sh`. Select **Choose components manually**.
   Press **A** to select all components.
5. Press **Enter** for the preview. If necessary, approve the chezmoi installation.
6. Make sure that **Cancel** is selected. Press **Enter**.
7. Make sure that zbs did not change the targets or save the selection.
8. Repeat step 4. Press **Enter** to see the preview.
9. Press **→** to select **Install**. Press **Enter**. Record the backup ID.
10. Complete [After installation](install.md#after-installation).
11. Open VS Code, Neovim and iTerm2. Examine the icons and formatters.
12. Enter `zbs keys`. Make sure that the cheatsheet opens.
13. Enter `zbs audit --secrets`.
14. Enter `zbs audit --json`. Examine the status of each check.
15. Enter `zbs backups --verify`. Enter `zbs restore ID` with the backup ID.
16. Confirm the restore. Compare the targets with the initial files.
17. Make sure that `chezmoi managed` shows no targets.
18. Record the architecture, macOS version, commit ID and test results.

## Before a pull request

1. Enter `git status --short --untracked-files=all`.
2. Examine the new files and the changes to tracked files.
3. Stage only the files for this change.
4. Enter `git diff --cached`.
5. Make sure that the changes contain no credentials, personal data or local
   settings.
6. Enter `git diff --cached --check`.

## Prepare a release

Use the [release notes](release.md) for the release description. In the
GitHub Release body, replace relative links with full URLs to the files
in the tagged revision. Check each link after you create the tag.
Use these GitHub topics where applicable.

```text
dotfiles macos chezmoi zsh homebrew starship iterm2 neovim lazyvim
vscode git fzf developer-tools gitleaks
```

Before publication, confirm the repository URLs in the README.
Enable private vulnerability reporting on GitHub when available.

## Publish the cheatsheet

This procedure is for the repository maintainer.

The [workflow](../.github/workflows/pages.yml) copies only
[keys.html](keys.html) to the site as `index.html`.
For a fork, first change the GitHub Pages URLs in the README and the
[user guide](guide.md).

1. On GitHub, open **Settings → Pages** for the repository.
2. Under **Build and deployment**, select **GitHub Actions** as the source.
3. On the **Actions** tab, select **zbs checks**.
4. Select **Run workflow**.
5. Select the `main` branch.
6. Select **Run workflow** to start the deployment.
7. Open the site URL from the deployment.
8. Make sure that the cheatsheet opens.

A push to `main` also starts the checks.
Deployment requires both macOS jobs, the privacy check, the dependency check
and the VS Code test. A failed or cancelled check prevents deployment.
