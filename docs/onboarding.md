# Bring your setup to zbs

[Installation](install.md) · [User guide](guide.md) · [Local settings](configuration.md#local-settings) · [Security](security.md)

Use discovery to see which tools zbs can reuse. The scan suggests components.
The wizard lets you choose which settings to keep.

- **Before installation**, run `./install.sh onboard --scan` in the checkout
  for suggestions. Run `./install.sh onboard` to review and import preferences.
- **After installation**, run `zbs onboard --scan` for suggestions or
  `zbs onboard` to open the wizard.

The scan runs offline and saves no report. See [what zbs reads](#privacy-limits).
For a [custom chezmoi source](#keep-an-existing-chezmoi-source), use the
checkout commands even after installation.

## Start on a new Mac

1. Check the [prerequisites](install.md#before-installation).
   If you already use chezmoi, [keep your existing source](#keep-an-existing-chezmoi-source).
   Otherwise, [clone zbs](install.md#preview-the-changes) into the empty default source directory.
2. Install chezmoi with `brew install chezmoi` if necessary. Discovery needs it
   for the file comparison. [Manual setup](install.md#choose-how-to-install) can install
   chezmoi separately if you prefer.
3. Close VS Code. Run `./install.sh` and select **Discover my environment**.
   Review the inventory, then select **Continue**.
4. On **Recommended components**, press **Space** to change a selection.
   Press **M** for the required shell or **A** for all components.
5. Press **Enter** to let zbs read selected configuration files and local overrides.
   Review [VS Code preferences](#select-vs-code-preferences) and
   [extra software](#save-extra-software) if offered.
6. Review the replacements and software changes.
   Select **Install** only if you accept them. The default is **Cancel**.
7. [Check the installation](install.md#after-installation) in a new terminal tab.

Use **↑** and **↓** or **j** and **k** to move. Press **←** or **h**
to go back from a selection or the plan. Press **Esc** or **q** to exit.
If a selection does not fit, enlarge the terminal. Set `NO_COLOR=1` to
turn off colors.

## Start on a configured Mac

Run the scan from a trusted checkout. It also works without an interactive
terminal. Read the reason next to each recommendation before you choose it.

For example, zbs can suggest `web` when it finds Node.js and npm on PATH.
If you want to keep your current Node.js setup, check the software list
in the preview before you approve any installation.

Check the **On PATH** list separately from the SDKs on disk. A launcher
can be a shim. An SDK outside PATH can be inactive. Discovery cannot
verify versions, licenses or the toolchain in use. After installation,
use [diagnostics](stacks.md) to check the selected tools.

| Signal | Effect |
| --- | --- |
| Existing Git configuration, VS Code or Neovim | Suggest the corresponding component. |
| Managed Python, or uv and a non-system Python | Suggest Python. |
| Node.js with npm, a requested Node formula or a managed Node installation | Suggest Web. |
| Installed Rust toolchain | Suggest Rust. A rustup launcher alone is insufficient. |
| Android Studio or Android SDK, standalone JDK, Flutter SDK, full Xcode | Suggest the corresponding stack. |
| .NET host without SDK files | Show a hint. |
| Docker CLI, Kubernetes tools or Terraform | Suggest Containers or DevOps as applicable. |
| System Python or Ruby, Apple command line stubs, a manager or an editor extension alone | Keep the stack optional. |

The [recommendation rules](../src/zbs/recommendations.py) use the
[component catalog](../scripts/components.json) and local evidence.
A component can add tools even when you already have its SDK.

To continue, close VS Code and run `./install.sh onboard` from the checkout
or `zbs onboard` after installation. Check [shell startup files](#move-from-oh-my-zsh)
and [Git settings](#keep-git-settings) before you approve replacements.

### Keep an existing chezmoi source

Do not clone over your source. [Test another checkout](install.md#test-a-different-copy-of-zbs).
Use `./install.sh onboard --scan` there. For a custom source path,
run the installer directly in that checkout. The shell shortcut for
onboarding uses the default source so it can skip chezmoi during discovery.
If the shortcut cannot identify that source, run `./install.sh onboard --scan`
in your trusted checkout. This also applies if you have a chezmoi configuration directory.
Installation requires the active source and a destination equal to HOME.

Check Stow, yadm and symbolic links before you continue. The wizard
stops for a known yadm repository or a link in a selected target path.
Keep the existing owner. Omit the affected component or resolve ownership
manually. For required shell files, cancel until the conflict is resolved.

### Move from Oh My Zsh

1. Check the replacement list for `~/.zshrc`, `~/.zprofile` and Zsh modules.
2. Cancel before installation if you need to keep startup commands.
   Copy only reviewed aliases and SDK initialization lines to
   `~/.config/zbs/local/shell.zsh`. Use `./install.sh local` to create
   the directory. Keep credentials outside shared files.
3. Check for duplicate prompts, completion systems and plugin managers.
   Review Powerlevel10k, Prezto and Zinit in the same way.
4. Start the wizard again. Test your shortcuts in a new terminal tab.

Discovery does not run your startup files. The wizard does not import them. It cannot infer
which plugins, environment variables or SDK paths you need.

### Keep Git settings

Leave identity, aliases, includes, conditional includes and authentication
settings in `~/.gitconfig`. Keep existing global exclusions. If a selected
Git file has different contents or permissions, the wizard stops before
replacement. Omit Git or move personal settings manually. Keep relative
include paths valid. Use `~/.config/zbs/local/git.config` for reviewed
personal options. Do not put credentials or identity in the source.

### Select VS Code preferences

**Skip migration** still allows zbs to replace the selected files.
Check which settings you want to keep before you skip this step.

Choose **Review**. Press **Space** for each setting to keep. The list
starts empty. Existing local values take priority. zbs compares individual
keys with the rendered settings for the selected components. It checks
language sections, quick suggestions and UI colors. It accepts common
JSONC comments and trailing commas. It saves selected differences as JSON
in `~/.config/zbs/local/vscode.json`.

The list permits specific display, formatting and type hint settings.
It excludes commands, terminal environments, trust options and arbitrary
extension settings. If parsing fails, cancel and move settings manually.
The backup contains the original file, including comments.

### Save extra software

Select individual extension IDs, formulae and casks. zbs excludes entries
from the selected components and your existing lists. It checks user
extension directories, the default profile index and the pending removal
list in `~/.vscode/extensions`. Portable installations
and other profiles can differ. Check the list for old versions.
zbs offers formulae with an explicit installation receipt and local casks.
Review the names before you save them. A tap can require manual setup.

zbs appends the selection to `extensions.txt` and `packages.txt` in
`~/.config/zbs/local/`. The plan counts installed items to save separately
from missing software. These lists stay on this Mac. See
[personal settings](configuration.md#local-settings) to use them again.

## Repeat or cancel

Use `zbs setup` for normal component changes. Enter `zbs onboard` to
repeat discovery. The wizard keeps your saved component choices.
Review each suggestion before you change them. Deselected software stays
installed. Use setup to restore original files for removed components.

Before **Install**, cancel to discard all choices. If an input changes,
start the wizard again. After installation, use `zbs backups --verify`
and `zbs undo` or [restore a backup](install.md#restore-a-backup).
If startup fails, use `./install.sh undo` in the checkout. For an
interrupted file operation, use `./install.sh recover`. Review the files
before you resume or roll back. If verification fails, preserve the
backup and check the original copies manually. Recovery covers files,
links, component choices and imported overrides. It cannot remove packages
or reverse changes to editor data.

## Privacy limits

Discovery uses Python locally. It checks known paths, launcher metadata,
SDK layouts, extension inventory metadata and Homebrew installation records.
It does not start the tools, scan projects, search the home directory
recursively or use the network. It does not read shell or editor history,
Atuin data, browser history, credentials, keys, kubeconfig, Keychain or
assistant sessions. It does not send results to an assistant.

The interactive wizard reads the saved component selection. After you
allow the preview, it reads selected files and local overrides. It renders
into a temporary directory. It shows names and counts. Keep your terminal
output and backups private. Installation can contact software providers
after approval. No background scan runs at startup or during updates.
