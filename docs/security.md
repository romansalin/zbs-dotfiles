# Security checks

[User guide](guide.md) · [Installation](install.md)

Select the [`security` component](install.md#choose-components) to install the audit tools.
Run `zbs audit --secrets` to check zbs files and Git history offline.

You can run the command from any directory. The `zbs` function uses
`chezmoi source-path` to find the zbs repository. The audit skips other
projects and VS Code extensions.

**Before a full audit**, check what you are willing to share. The online checks
can send package names, versions, source data and Git commit IDs to external services.
Neither audit installs updates or changes system settings.

| Command | Scope | Network |
| --- | --- | --- |
| `zbs audit --secrets` | zbs files and Git history | No |
| `zbs audit` | zbs, macOS, Homebrew and Neovim plugins | Yes |
| `zbs audit --json` | Full audit in JSON format | Yes |
| `zbs audit --secrets --json` | Offline audit in JSON format | No |

zbs checks the Git index and reachable history for paths in `.gitignore`.
This includes private backups, credentials, Atuin history and VS Code sessions.
Gitleaks scans the files and Git history locally, including merge commits.
It hides secret values in the output.
The scan does not download missing Git objects.
For shallow clones or missing objects, expect `INCOMPLETE`.
Use a complete clone to check the full history.

After the scan, check the [results](#audit-results) and
[follow up on any findings](#actions-after-an-audit).

## Onboarding privacy

[`zbs onboard --scan`](onboarding.md#privacy-limits) uses local metadata.
It does not launch clients, consult history, save a report or send data.
The full wizard needs your consent to read selected files and local
overrides for comparison. Check the replacement list. Unselected settings
in a replaced file remain in the private backup. Keep backup files and
the terminal output private. Only installation can download software
in this workflow.

## Audit results

| Status | Meaning |
| --- | --- |
| `PASS` | The check completed with no reported problem. |
| `FINDINGS` | Examine the reported problems. |
| `INCOMPLETE` | The check could not cover all requested items. |
| `ERROR` | A command failed, timed out or returned invalid data. |
| `SKIPPED` | The component is outside the selected scope. |
| `INFO` | The result is for information only. |

zbs continues with the other checks after a scanner error.
For automation, add `--json`. Standard output contains one JSON object.
The object includes `version`, `scope`, `ok`, `counts` and `checks`.
The counts refer to check results. One package can have several advisories.
Keep the report private. It can contain file paths and package versions.

### zbs

Gitleaks identifies possible secrets.
The output can include a file path and a commit ID.
zbs reports possible secrets separately from Gitleaks execution errors.

### macOS

The test shows `PASS` for each active control.
The controls are FileVault, Firewall, Gatekeeper and System Integrity
Protection.
In a detected Codex or macOS app sandbox, zbs reports `INCOMPLETE` for
these checks. System services can return incorrect values in a sandbox.
Repeat the checks in a regular terminal before you change a setting.

### Homebrew

[brew vulns](https://docs.brew.sh/Homebrew-Vulnerability-Management)
uses OSV data for installed formulae.
This includes formulae outside the Brewfile.
zbs reads the JSON report from `brew vulns --json`.
It lists open advisories separately from packages that Homebrew could not check.
If the report has both, examine `FINDINGS` and `INCOMPLETE`.
For a `Skipped` package, Homebrew could not match its source to an OSV
query. For example, a download URL can identify a release archive without
identifying its Git repository. The vulnerability status of that package
is unknown. Check the project's security advisories for the installed version.

If the OSV connection fails before Homebrew produces a report, zbs can
retry once within the original three-minute limit. A report with findings
or coverage gaps is kept even when Homebrew exits with status 1.
For an empty or invalid report, zbs describes the failure without printing
raw scanner output. Run `brew vulns --json` in a private terminal for details.

`brew outdated --cask --greedy` shows available updates for casks.
The list includes applications with automatic updates.
This test does not identify vulnerabilities.

### Neovim

If you omit the Neovim component, zbs skips the plugin test.

[OSV-Scanner](https://google.github.io/osv-scanner/usage/scan-source)
uses the Git commit ID of each plugin repository directly in
`${XDG_DATA_HOME:-$HOME/.local/share}/nvim/lazy/`.
The scan does not include symbolic links or local changes.

## Exit status

To see the exit status, enter `echo $?` immediately after the audit.
Available cask updates do not change the exit status.

| Exit status | Result |
| --- | --- |
| `0` | All tests completed without a reported problem. |
| `1` | A test found a problem or did not finish correctly. |
| `2` | The command options are incorrect. |

## Actions after an audit

- If you find an exposed key, revoke the key before you change the Git history.
- If a sandbox cannot show a macOS setting, do the audit again in iTerm2 on your
  Mac.
- For each formula that Homebrew skips, do a manual check.
- For each advisory, compare the specified version and configuration with the
  installation on your Mac.
- If OSV-Scanner is missing, enter `brew install osv-scanner`.
- If a check reports `ERROR`, read its message and fix the cause.
  Repeat the same audit and check its [exit status](#exit-status).

Homebrew and OSV-Scanner can only find vulnerabilities that have applicable
advisory data.

## Automatic tests

GitHub Actions executes `./scripts/audit.sh --secrets` for pushes, pull requests
and the scheduled test each Monday.
You can also start the workflow manually.
Each week, Dependabot looks for updates to GitHub Actions and Python tools.

The privacy check runs independently of the installation and dependency tests.
It uses the complete Git history.
The dependency job checks all registry versions in `uv.lock` with OSV-Scanner.
It sends the commit IDs in `lazy-lock.json` to the
[OSV batch API](https://google.github.io/osv.dev/post-v1-querybatch/).
An empty result means that OSV returned no advisory for that commit.
It does not prove that OSV tracks each plugin.

Both macOS jobs test lazy.nvim with a local Git repository.
The tests check the pinned commit and rejection of unexpected code.
GitHub Pages waits for both macOS jobs and the privacy, dependency and
VS Code checks. All must pass for the same commit on `main`.

## Report a vulnerability

Use a private channel to contact the repository maintainer.
Do not put sensitive details, tokens or unedited logs in a public issue.
