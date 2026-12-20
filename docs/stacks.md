# Development stacks on macOS

[Installation](install.md#choose-components) · [Editors](configuration.md#editor-and-tools) · [Updates](maintenance.md)

[Containers](#containers) · [Web](#web) · [Python](#python) · [Go](#go) ·
[Rust](#rust) · [C++](#c-with-cmake) · [Ruby](#ruby) · [iOS](#ios) ·
[Android](#android) · [JVM](#jvm) · [Flutter](#flutter)

Use `zbs plan --select` to preview a selection. Use `zbs setup` to install it.
Each stack works with the base shell. Choose `vscode` or `nvim` separately.
The preview lists the software to install and explains which existing
tools zbs can reuse. The full Brewfile is a catalog. Running it directly bypasses these
checks and can install a second SDK.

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

### Keep existing SDKs available

The preview uses the current shell. A new tab can lose access to an SDK
if its only PATH entry or manager setup was in a file that zbs replaces.
When **At risk** appears, check the listed startup files before you confirm.

1. Cancel setup. Copy the relevant PATH entries, SDK variables and manager
   initialization into [local.zsh](configuration.md#local-settings). Create
   `~/.config/zsh/local.zsh` if needed. Preserve any existing local settings.
   For example, for an SDK in `~/tools/flutter`, add this line.

   ```zsh
   path=("$HOME/tools/flutter/bin" $path)
   ```

2. Repeat setup. Confirm the separate **Replace** prompt only when the
   listed files no longer contain the only copy of the settings you need.
   The installer does not run your old shell files or edit `local.zsh`.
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
`rust-analyzer`. It sets stable as the default only if `rustup default` fails. With `vscode`, zbs adds
rust-analyzer and CodeLLDB.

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
the plugins directory under RBENV_ROOT (default `~/.rbenv`). If the command
is missing, review the ruby-build entry in the preview. For other managers
such as RVM, chruby, asdf or mise, check that Ruby is available in the
project. zbs leaves the global Ruby version unchanged.

1. Open a trusted project. Check `.ruby-version`, `Gemfile` and `Gemfile.lock`.
2. Use the project's manager to install the required Ruby. With rbenv,
   run `rbenv version`. If the version is missing, run `rbenv install VERSION`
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
   of PATH entries in [local.zsh](configuration.md#local-settings).

Use the project's Kotlin plugin and Gradle Wrapper. Check the
[Gradle JDK in Studio](https://developer.android.com/build/jdks) separately
from the JDK in your terminal.

## JVM

Select `jvm` for Java and Kotlin projects. zbs looks for `java` and `javac`
together in JAVA_HOME, SDKMAN, the compiler installation on PATH, macOS JDK
directories, Homebrew and Android Studio. The Apple launchers in `/usr/bin`
alone do not qualify. If you also install Studio, zbs expects its bundled JDK.

Without a JDK, zbs offers [OpenJDK 21](https://formulae.brew.sh/formula/openjdk@21).
This keg-only formula does not change JAVA_HOME. Use the JDK required by the
project. For a project compatible with this fallback, you can run one build
in a subshell.

```sh
(
  export JAVA_HOME="$(brew --prefix openjdk@21)/libexec/openjdk.jdk/Contents/Home"
  export PATH="$JAVA_HOME/bin:$PATH"
  ./gradlew test
)
```

Use a trusted project's [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
or [Maven Wrapper](https://maven.apache.org/tools/wrapper/) to run the build.
Wrappers can download tools and execute project code. zbs does not run them.
Check the Java toolchain, Kotlin plugin and ktlint tasks in the build files.
For an existing [SDKMAN](https://sdkman.io/usage/) setup, use `sdk current java`
to check the selection and `sdk use java VERSION` to change this session.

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

zbs checks FLUTTER_ROOT, FLUTTER_HOME, the FVM default SDK, common home
directories and PATH. If it finds FVM without an active SDK, select the
project SDK with FVM. If a separate `dart` command prevents installation,
use the [manual SDK setup](https://docs.flutter.dev/install/manual).
If zbs finds an SDK outside PATH, it skips the download and reports
**REVIEW**. Check that `command -v flutter` and `command -v dart`
point to the intended SDK.
See [Keep existing SDKs available](#keep-existing-sdks-available).

Run `flutter doctor -v` yourself when you are ready to initialize Flutter
and check platforms. This command can update caches and start device services.
zbs checks the launchers without invoking Flutter or Dart. Use `dart devtools`
to start DevTools or open it from the Flutter extension in VS Code.
