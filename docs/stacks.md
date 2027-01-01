# Development stacks on macOS

[Installation](install.md#choose-components) · [Editors](configuration.md#editor-and-tools) · [Updates](maintenance.md)

Choose the components for your project. Each stack includes the base shell.
Select `vscode` or `nvim` separately if you want an editor.

| Project | Components |
| --- | --- |
| Web and backend | [Web](#web) · [Python](#python) · [Go](#go) · [Ruby](#ruby) · [PHP](#php) · [Elixir](#elixir) |
| Mobile | [iOS](#ios) · [Android](#android) · [Flutter](#flutter) |
| Java, Kotlin and C# | [JVM](#jvm) · [.NET](#net) |
| Systems and scripting | [Rust](#rust) · [C++](#c-with-cmake) · [Lua](#lua) · [Zig](#zig) |
| Infrastructure | [Containers](#containers) · [DevOps](#devops) |

## Preview a stack

1. Run `zbs plan --select` to see which tools zbs can reuse and which it would install.
   Before installation, run `./install.sh --plan --select` in the checkout.
   See [example selections](guide.md#set-up-a-development-stack) for common projects.
2. Check the **Skip** and **At risk** rows. If an SDK is at risk,
   [preserve its startup settings](#keep-existing-sdks-available) before installation.
3. The preview discards your choices. Run `zbs setup` to select the components
   again and review the installation plan. For a first installation, use
   [`./install.sh`](install.md#choose-how-to-install).

The full Brewfile is a catalog. Running it directly bypasses the SDK checks
and can install a second SDK.

When you already have PHP, Erlang, Elixir, Lua or Zig, check the **Skip**
rows for tools that depend on the installed runtime. Homebrew can upgrade
a runtime when it installs a new formula, even with `--no-upgrade`.
To keep your version, zbs leaves these additions to you. Use your existing
manager to add a compatible version of each missing tool.

## Check your tools

After setup, open a new terminal tab and run `zbs doctor`. Use
`zbs doctor --deep` for additional checks. An **INFO** row describes an
optional tool or manual step. **REVIEW** and **INCOMPLETE** affect the exit
status. The checks find local tools. They cannot verify that a project's
dependencies, target platform or licenses are ready.

Run project commands in a trusted checkout. Installing dependencies,
building and testing can download packages and execute project code.
For other components, see the [shell guide](guide.md#use-the-terminal),
[Git](git.md), [security tools](security.md) and the
[assistant skill](configuration.md#coding-assistants).
The [base VS Code extensions](configuration.md#project-tools) include
SQLTools and drivers for SQLite, MySQL and PostgreSQL. Configure your
connections locally.

## Keep existing SDKs available

The preview uses the current shell. A new tab can lose access to an SDK
if its only PATH entry or manager setup was in a file that zbs replaces.
When **At risk** appears, check the listed startup files before you confirm.

1. Cancel setup. Copy the relevant PATH entries, SDK variables and manager
   initialization into [shell.zsh](configuration.md#personal-shell-settings). Create
   `~/.config/zbs/local/shell.zsh` if needed. Preserve any existing local settings.
   For example, for an SDK in `~/tools/flutter`, add this line.

   ```zsh
   path=("$HOME/tools/flutter/bin" $path)
   ```

2. Repeat setup. Confirm the separate **Replace** prompt only when the
   listed files no longer contain the only copy of the settings you need.
   The installer does not run your old shell files or edit `shell.zsh`.
3. Open a new terminal tab. Check `command -v flutter` for this example.
   Run `zbs doctor` and `zbs plan` to check the active tools and selection.

## Containers

Select `containers` for Docker CLI and Compose. Add `vscode` for Container
Tools. Supply your own container runtime. zbs does not install Docker Desktop
or start an engine.

1. Run `docker context show` to check the active context.
2. Run `zbs doctor --deep` to check Compose and the local engine.
   The check skips connections to remote engines. See
   [container diagnostics](install.md#containers) for the result codes.
3. In a project with a Compose file, run `docker compose config --services`
   to list services without starting them. If the report shows the standalone
   command, use `docker-compose config --services`.

## Web

Select `web` for Node.js. With `vscode`, zbs adds ESLint, Prettier and
Tailwind CSS IntelliSense. Prettier is the default formatter for JavaScript,
TypeScript, JSX, TSX, HTML, CSS and SCSS.

1. Check `node --version` against the project's requirements. The Homebrew
   package does not select a version from `.nvmrc` or `.node-version`.
2. Check the package manager in `package.json` and the project lockfile.
   Use that package manager to install the project dependencies.
3. For an npm project, run `npm run` to list scripts. Use `npm test` if the
   project defines a test script.

## Python

Select `python` for Homebrew Python, uv and Ruff. With `vscode`, zbs adds
Python environment selection, Pylance, debugging, Ruff and Black. Black is
the default formatter.

1. Check `python3 --version` and the Python requirements in `pyproject.toml`.
   Use the project's environment manager.
2. In a uv project with a committed `uv.lock`, run
   [`uv sync --locked`](https://docs.astral.sh/uv/concepts/projects/sync/)
   to prepare the environment. If the lockfile is stale, check the project
   instructions before updating it.
3. Select the project interpreter in VS Code. For a project that specifies
   Ruff, run `uv run --locked ruff check .` in the synced uv environment.

## Go

Select `go` for Go, the gopls language server and the Delve debugger
(`dlv`). Add `vscode` for the Go extension and its formatter.

1. Run `go version`. Check the `go` and `toolchain` directives in `go.mod`
   and any active `go.work` file.
2. From the module directory, run
   [`go test ./...`](https://go.dev/doc/tutorial/add-a-test) to test its packages.
3. If the editor cannot find a tool, check `gopls version` and `dlv version`
   in the terminal you use to open the project.

## Rust

Select `rust` for rustup and the stable toolchain. The installer requests
the default profile with Clippy and rustfmt, plus `rust-src` and
`rust-analyzer`. It sets stable as the default only if `rustup default` fails.
With `vscode`, zbs adds rust-analyzer and CodeLLDB.

1. In the project directory, run `rustup show active-toolchain`. Check any
   [toolchain override](https://rust-lang.github.io/rustup/overrides.html)
   in `rust-toolchain.toml` or `rust-toolchain`.
2. Run [`cargo check`](https://doc.rust-lang.org/cargo/commands/cargo-check.html)
   in the directory with `Cargo.toml`. Follow the project's instructions for
   features and targets.
3. If `zbs doctor --deep` reports a toolchain mismatch, use
   `command -v rustc` and `command -v cargo` to check PATH. The shared
   shell settings append the Homebrew rustup directory to your existing PATH.

## C++ with CMake

Select `cpp` for CMake and Ninja. Apple Command Line Tools or Xcode
supply Clang. With `vscode`, zbs adds C/C++, CMake Tools and CodeLLDB.
The Rust and C++ components share one CodeLLDB installation.

1. Check `clang++ --version`, `cmake --version` and `ninja --version`.
2. If the project supplies `CMakePresets.json`, run `cmake --list-presets`
   and follow the project's configure and build instructions.
3. For a project with a top-level `CMakeLists.txt` and no required preset,
   choose an unused build directory. For example, configure and build with
   [CMake](https://cmake.org/cmake/help/latest/manual/cmake.1.html) and Ninja.

   ```sh
   cmake -S . -B build -G Ninja
   cmake --build build
   ```

## Ruby

Select `ruby` for [rbenv](https://github.com/rbenv/rbenv) and
[ruby-build](https://formulae.brew.sh/formula/ruby-build).
zbs keeps an existing Ruby manager or non-system Ruby. If it finds rbenv,
it checks separately for the [ruby-build plugin](https://github.com/rbenv/ruby-build)
that supplies `rbenv install`. It looks for `rbenv-install` on PATH and in
the plugins directory under `RBENV_ROOT` (default `~/.rbenv`). If the command
is missing, review the ruby-build entry in the preview. For other managers
such as RVM, chruby, asdf or mise, check that Ruby is available in the
project. zbs leaves the global Ruby version unchanged.

Check `.ruby-version`, `Gemfile` and `Gemfile.lock` in a trusted project.
Use your existing manager to select the required Ruby and Bundler versions.
If you use rbenv, follow these steps.

1. Run `rbenv version` to see which Ruby the project selects.
2. If the version is missing, run `rbenv install VERSION`
   with the version from the project. Use `rbenv exec` to run commands without
   editing your shell startup files.
3. Run `rbenv which ruby` and `rbenv which bundle`. Stop if either resolves
   to the system installation. Select the managed Ruby and the project's
   Bundler version before you continue.
4. Run `rbenv exec bundle check`. If dependencies are missing, review the
   Gemfile before you run `rbenv exec bundle install`. For a project with
   RuboCop, run `rbenv exec bundle exec rubocop`.

zbs does not run `gem`, install Rails, change Gemfiles or select a system
Ruby. The [Shopify extension](https://shopify.github.io/ruby-lsp/) can
prepare a composed bundle when you open a project. For Neovim, make
`ruby-lsp` available in the managed Ruby environment before you start the editor.

## iOS

Select `ios` for SwiftFormat and xcbeautify.
[SwiftLint](https://formulae.brew.sh/formula/swiftlint) requires Xcode.
If only the standalone Command Line Tools are active, repeat setup after
you select full Xcode. Check Homebrew's macOS requirements before installation.

1. Install and open Xcode manually. Review the license and required components.
   Use Xcode settings to install the simulator runtimes you need.
2. Run `xcode-select -p`. To test a specific app for one command, use
   `DEVELOPER_DIR=/Applications/Xcode.app zbs doctor --deep`.
3. Check **Developer directory**, **Xcode**, **swift**, **swift-package**,
   **xcodebuild** and **simctl**. The standalone CLT package is optional
   with full Xcode. The deep check lists available iOS devices by runtime.
   It does not boot a device or download anything.

Use [Xcode's tools](https://developer.apple.com/documentation/xcode/xcode-command-line-tool-reference)
for iOS builds. The [Swift extension](https://marketplace.visualstudio.com/items?itemName=swiftlang.swift-vscode)
works best with Swift Package Manager projects. For a project with a Podfile,
follow its CocoaPods instructions. Use the project's Bundler environment
when it specifies CocoaPods. Some [Flutter plugins](https://docs.flutter.dev/packages-and-plugins/swift-package-manager/for-app-developers)
still require it. zbs does not install CocoaPods globally.

## Android

Select `android` for [Android Studio](https://formulae.brew.sh/cask/android-studio)
and [Platform Tools](https://formulae.brew.sh/cask/android-platform-tools).
zbs checks the system and user Applications directories and the `studio`
launcher. A standalone launcher prevents another Studio installation. zbs
does not run the launcher to locate the app or infer a bundled JDK.
It skips Platform Tools if it finds `adb` in any detected SDK or on PATH.

1. Open Android Studio. Use SDK Manager to select the project's SDK platform,
   build tools and optional emulator. Review licenses yourself. Use Device
   Manager if you need a virtual device or system image.
2. Check [ANDROID_HOME](https://developer.android.com/tools/variables).
   zbs checks it before the deprecated `ANDROID_SDK_ROOT`, then
   `~/Library/Android/sdk` and tools on PATH. Correct conflicting values
   in your local shell configuration.
3. Run `zbs doctor`. Check the SDK path, platforms, adb, sdkmanager, emulator
   and bundled JDK. The checks examine files without running adb or starting
   the emulator. If **adb** shows **REVIEW**, compare `command -v adb` with
   the selected SDK's `platform-tools/adb`. Check SDK Manager and the order
   of PATH entries in [shell.zsh](configuration.md#personal-shell-settings).

Use the project's Kotlin plugin and Gradle Wrapper. Check the
[Gradle JDK in Studio](https://developer.android.com/build/jdks) separately
from the JDK in your terminal.

## JVM

Select `jvm` for Java and Kotlin projects. zbs looks for a JDK that contains
both `java` and `javac`. The Apple launchers in `/usr/bin` alone do not qualify.

zbs checks `JAVA_HOME`, SDKMAN, the compiler installation on PATH, macOS JDK
directories, Homebrew, mise, asdf and Android Studio. If you also install
Studio, zbs expects its bundled JDK. Without a JDK, zbs offers
[OpenJDK 21](https://formulae.brew.sh/formula/openjdk@21).
This keg-only formula leaves `JAVA_HOME` unchanged.

1. Check the project's Java toolchain, Kotlin plugin and ktlint tasks in the build files.
2. Select the required JDK. With [SDKMAN](https://sdkman.io/usage/), run
   `sdk current java` to check the selection. Use `sdk use java VERSION`
   to change it for this session.
3. Run the project's [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
   or [Maven Wrapper](https://maven.apache.org/tools/wrapper/) from a trusted checkout.
   Wrappers can download tools and execute project code. zbs does not run them.

For example, if your Gradle project supports the Homebrew OpenJDK 21 fallback,
run the tests in a subshell to keep your current shell settings.

```sh
(
  export JAVA_HOME="$(brew --prefix openjdk@21)/libexec/openjdk.jdk/Contents/Home"
  export PATH="$JAVA_HOME/bin:$PATH"
  ./gradlew test
)
```

The Homebrew formulae for [Kotlin](https://formulae.brew.sh/formula/kotlin),
[ktlint](https://formulae.brew.sh/formula/ktlint),
[Gradle](https://formulae.brew.sh/formula/gradle),
[Maven](https://formulae.brew.sh/formula/maven) and
[JDT LS](https://formulae.brew.sh/formula/jdtls) depend on OpenJDK.
zbs leaves these global tools optional. VS Code's Extension Pack for Java
includes [Java support with JDT LS](https://github.com/redhat-developer/vscode-java).
For Kotlin, use the project IDE. The [JetBrains VS Code extension](https://marketplace.visualstudio.com/items?itemName=JetBrains.kotlin-server)
is in alpha and requires a separate choice.

## Flutter

Select `flutter` for the [Flutter SDK](https://formulae.brew.sh/cask/flutter)
with Dart and [DevTools](https://docs.flutter.dev/tools/devtools).
Choose `ios` or `android` separately for native platform tools.

zbs checks `FLUTTER_ROOT`, `FLUTTER_HOME`, the FVM default SDK, common home
directories and PATH. It also checks the FVM cache and mise and asdf installations.
zbs checks the launchers without invoking Flutter or Dart.

1. Select the project SDK with FVM if zbs finds FVM without an active SDK.
   If a separate `dart` command prevents installation, follow the
   [manual SDK setup](https://docs.flutter.dev/install/manual).
2. Check `command -v flutter` and `command -v dart`. Both should point to
   the intended SDK. If zbs finds an SDK outside PATH, it skips the
   download and reports **REVIEW**. [Check your shell settings](#keep-existing-sdks-available).
3. When you are ready to initialize Flutter, run `flutter doctor -v` to
   check your platforms. This can update caches and start device services.
4. Run `dart devtools` or open DevTools from the Flutter extension in VS Code.

## .NET

Select `dotnet` for the [Homebrew .NET SDK](https://formulae.brew.sh/formula/dotnet).
The SDK includes the C# compiler and the `dotnet nuget` commands.
Add `vscode` for [C# from Microsoft](https://marketplace.visualstudio.com/items?itemName=ms-dotnettools.csharp).
For Neovim, put `OmniSharp` or `omnisharp` on PATH.

1. Check `dotnet --list-sdks`. Compare the list with the project's
   `global.json`. A runtime alone cannot build the project.
2. If zbs finds a host, SDK directory or `DOTNET_ROOT` setting, it keeps
   that installation. Use the same manager to add a missing SDK.
   See [Microsoft's macOS instructions](https://learn.microsoft.com/en-us/dotnet/core/install/macos).
3. Run `zbs doctor --deep` to check SDK and NuGet files. If you use a
   version manager, check the active version in the project. A manager
   shim alone gives **INCOMPLETE**. Check `DOTNET_ROOT`, `DOTNET_ROOT_ARM64`
   and `DOTNET_ROOT_X64` if you see **REVIEW**. Application hosts can use
   a different runtime from the CLI. zbs does not run the manager,
   restore packages or read NuGet sources.

## PHP

Select `php` for [PHP](https://www.php.net/manual/en/install.macosx.packages.php)
and [Composer](https://formulae.brew.sh/formula/composer). Add `vscode` for
[PHP Intelephense](https://marketplace.visualstudio.com/items?itemName=bmewburn.vscode-intelephense-client).
Neovim uses `intelephense` on PATH.

1. Compare `php -v` with the PHP requirement in `composer.json`.
2. Check `command -v composer`. The Homebrew formula requires the default
   Homebrew PHP. With Herd, phpbrew, a versioned PHP or another manager,
   use [Composer's instructions](https://getcomposer.org/download/) for
   that interpreter if Composer is missing.
3. Use the project's `composer.lock` for dependencies. zbs does not run
   Composer scripts or change PHP settings.

## DevOps

Select `devops` for [kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-macos/),
[Helm](https://helm.sh/docs/intro/install/), [K9s](https://formulae.brew.sh/formula/k9s),
[kubectx and kubens](https://github.com/ahmetb/kubectx) and
[Terraform](https://developer.hashicorp.com/terraform/install).
Select `containers` separately if you need Docker CLI and Compose.

1. Check for both `kubectx` and `kubens`. Homebrew supplies them in one
   formula. If you have only one command, add the other with the same
   installation method.
2. Review `hashicorp/tap/terraform` in the preview if Terraform is missing.
   Confirmation lets Homebrew record trust for this formula only.
   See [Homebrew taps](https://docs.brew.sh/Taps) and the official
   [HashiCorp tap](https://github.com/hashicorp/homebrew-tap).
   With tfenv, tenv or tfswitch, select the project version yourself.
3. Run `zbs doctor` to check local paths or `zbs doctor --deep` to resolve
   links as well. A **PASS** means the file is executable. Neither check
   runs the clients or Terraform, reads cluster credentials, or contacts
   a cluster or cloud service.

Check the active context and account before using a client or editor extension.
Add `vscode` for [Kubernetes](https://marketplace.visualstudio.com/items?itemName=ms-kubernetes-tools.vscode-kubernetes-tools)
and [HashiCorp Terraform](https://marketplace.visualstudio.com/items?itemName=hashicorp.terraform).
Neovim uses `terraform-ls` and `helm_ls`. With Helm LS, Neovim detects
templates and `values.yaml` in charts that contain `Chart.yaml`.

## Elixir

Select `elixir` for [Elixir](https://elixir-lang.org/install.html), Erlang/OTP,
Mix and [ElixirLS](https://formulae.brew.sh/formula/elixir-ls).
Mix comes with Elixir. Add `vscode` for the
[ElixirLS extension](https://marketplace.visualstudio.com/items?itemName=jakebecker.elixir-ls).
Neovim uses `elixir-ls` on PATH.

1. Run `elixir --version`. Compare both versions with the project requirements.
2. If you manage Elixir or Erlang separately, select a compatible pair with
   your manager. The Homebrew ElixirLS formula requires Homebrew Elixir.
   Use the [ElixirLS instructions](https://github.com/elixir-lsp/elixir-ls)
   if the preview skips the formula.
3. Check `command -v mix`. Follow the project instructions for Hex, Rebar
   and dependencies. zbs does not start Mix or compile the project.

## Lua

Select `lua` for [Lua](https://formulae.brew.sh/formula/lua),
[LuaRocks](https://luarocks.org/), [StyLua](https://github.com/JohnnyMorganz/StyLua)
and [Lua Language Server](https://luals.github.io/#install).
Add `vscode` for [Lua from LuaLS](https://marketplace.visualstudio.com/items?itemName=sumneko.lua).

1. Check `lua -v`. If you use a separate interpreter, install LuaRocks for
   that interpreter. The Homebrew LuaRocks formula requires Homebrew Lua.
2. With `nvim`, Mason supplies missing editor tools. Without `nvim`, zbs
   uses Homebrew for missing tools. Both selections keep existing commands
   on PATH and tools in the Neovim Mason directory.
3. In Neovim, use `:Mason` to check the editor tools. Mason commands can
   be available only inside Neovim. Use the path from `zbs doctor` to run
   a tool in the terminal. zbs leaves your shell PATH unchanged for Lua.

## Zig

Select `zig` for [Zig](https://ziglang.org/learn/getting-started/) and
[ZLS](https://zigtools.org/zls/install/). Add `vscode` for
[Zig Language](https://marketplace.visualstudio.com/items?itemName=ziglang.vscode-zig).
Neovim uses `zls` on PATH.

1. Check the project requirements before you select a compiler.
2. Compare `zig version` and `zls --version` with the ZLS compatibility
   instructions. If a manager supplies Zig, use a matching ZLS build.
   The Homebrew ZLS formula would also install Homebrew Zig.
3. Run `zbs doctor --deep` to see where the launchers point. A manager
   shim can select a different version in each project. For Homebrew,
   asdf and mise, the check compares release series when the directory
   names identify both versions. Neovim and zbs prefer ZLS on PATH.
   If only Mason supplies ZLS, zbs checks its local installation receipt.
