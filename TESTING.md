# Continuous Integration & Testing Guide

This repository uses GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) to validate configuration syntax, template rendering, cross-platform deployment, and shell startup behavior on every push and pull request to `main` or `master`.

## Pipeline Architecture

The workflow enforces a fail-fast, two-stage pipeline:

1. **`lint-shell` (Gatekeeper Job):** Runs first on `ubuntu-latest` to catch syntax errors, template bugs, and workflow issues quickly before spinning up multi-OS integration runners.
2. **`test-host` & `test-container` (Integration Matrix):** Run in parallel only after `lint-shell` passes (`needs: lint-shell`), verifying actual `chezmoi apply` behavior across macOS, Ubuntu Linux, and a minimal Ubuntu Docker container.

*(Note: `defaults.run.shell: bash` is set globally so multi-line `run:` blocks behave identically across Linux and macOS runners.)*

---

## Job Breakdown

### 1. `lint-shell` — Static Analysis & Template Rendering
* **Workflow Linting (`actionlint`):** Downloads the official `actionlint` release via `gh release download` (authenticated with `GH_TOKEN` to avoid GitHub API rate limits) and validates `.github/workflows/ci.yml`. Because `shellcheck` is installed in the same step, `actionlint` also lints all inline `run:` scripts inside the workflow itself.
* **TOML Validation (`tomllib`):** Uses Python's standard-library `tomllib` to parse `dot_config/starship.toml`, `dot_config/mise/config.toml`, and `.chezmoidata.toml`, catching malformed tables, unquoted keys, or duplicate definitions before `chezmoi` reads them.
* **Rendered Shell Linting (`ShellCheck`):** Renders `dot_bash_profile.tmpl`, `dot_bashrc.tmpl`, and `.chezmoiscripts/run_onchange_after_mise-install.sh.tmpl` using `chezmoi execute-template` and pipes the output into `shellcheck`.
* **Multi-Architecture Script Matrix:** Loops over both `.chezmoiscripts/run_onchange_before_install-packages.sh.tmpl` and `dot_local/bin/executable_install-packages.tmpl`, using `--override-data` to simulate all three target OS/architecture branches (`darwin/arm64`, `darwin/amd64`, and `linux/amd64` Ubuntu) and passing every rendered variant through `shellcheck`.
* **Conditional `dot_gitconfig.tmpl` Verification:** Tests both branches of the `lookPath "delta"` template guard by validating the rendered output with `git config --list --file` first without `delta` in `PATH`, and then with a temporary executable `/tmp/mock-bin/delta` stub prepended to `PATH` to confirm `core.pager = delta` renders cleanly.

### 2. `test-host` — macOS & Ubuntu Host Integration
* **Matrix:** Runs with `fail-fast: false` on `ubuntu-latest` and `macos-latest` so a failure on one OS does not cancel diagnostics on the other.
* **Non-Interactive Initialization:** Runs `chezmoi init --source=. --promptDefaults` and asserts `"installPackages": false` in `chezmoi data`, ensuring heavy OS package installations (Homebrew Casks, MacPorts, APT) are skipped during CI while executing the full `chezmoi apply --source=. --force` lifecycle (including `.chezmoiscripts/`).
* **Deployment & Ignore Assertions:** Verifies that all expected dotfiles (`.zshrc`, `.zprofile`, `.bashrc`, `.bash_profile`, `.gitconfig`, `.config/mise/config.toml`, `.config/starship.toml`) exist, `~/.local/bin/install-packages` has executable permissions (`test -x`), and repository-only files (`README.md`, `.github/`) are excluded via `.chezmoiignore`.
* **Static & Runtime Shell Checks:**
  * Parses every rendered shell file with `bash -n` and `zsh -n`.
  * Launches actual login interactive shells (`bash -lic 'exit 0'` and `zsh -lic 'exit 0'`) to catch runtime startup errors (such as missing functions, broken `eval` hooks, or `PATH` issues) that static syntax checks (`-n`) cannot detect.

### 3. `test-container` — Minimal Ubuntu Container Parity
* **Environment:** Runs directly inside an `ubuntu:24.04` container with only `curl`, `ca-certificates`, `git`, and `zsh` installed.
* **Automatic Container Detection:** Runs `chezmoi init --source=.` **without** `--promptDefaults` to verify that `.chezmoi.toml.tmpl` automatically detects the container environment (`"isContainer": true`), sets `"installPackages": false` without hanging on an interactive prompt, and completes `chezmoi apply --source=. --force` cleanly.
* **Privilege & Runtime Checks:** Confirms `sudo` is absent and never invoked by `chezmoi` scripts, then runs the same file existence, `.chezmoiignore`, `git config`, `bash -n`/`zsh -n`, and `bash -lic`/`zsh -lic` smoke checks as `test-host`.

---

## Non-Obvious Testing Strategies

| Strategy | Why It Is Used |
| :--- | :--- |
| **Rendering templates before `ShellCheck`** | `ShellCheck` cannot parse Go `text/template` directives (`{{- if ... -}}`). Piping `chezmoi execute-template` output into `shellcheck` with `--override-data` lets a single Linux runner statically analyze macOS Homebrew, MacPorts, and Ubuntu APT code paths. |
| **Selective `SC1090` / `SC1091` exclusions** | When `shellcheck` reads from stdin (`-`), it cannot resolve dynamic `source` targets (`~/.bashrc` in `dot_bash_profile.tmpl` or `eval "$(fzf --bash)"` in `dot_bashrc.tmpl`). Excluding `SC1090`/`SC1091` avoids false-positive "can't follow non-constant source" warnings while keeping all other checks active. |
| **Mock `delta` binary stub in `PATH`** | `chezmoi`'s `lookPath "delta"` checks whether an executable named `delta` exists in `PATH` at render time. Creating a 2-line executable `/tmp/mock-bin/delta` stub tests the `delta`-enabled Git config branch without installing `git-delta` during the lint job. |
| **`--promptDefaults` on hosts vs. bare `init` in containers** | On `test-host`, `--promptDefaults` accepts the default `false` value for `promptBoolOnce` non-interactively. On `test-container`, omitting `--promptDefaults` proves that `isContainer` detection bypasses the prompt altogether. |
| **Login interactive smoke tests (`-lic 'exit 0'`)** | `bash -n` and `zsh -n` only check grammar. Running `bash -lic 'exit 0'` and `zsh -lic 'exit 0'` forces both shells to source their login profiles (`.bash_profile` / `.zprofile`) and interactive configs (`.bashrc` / `.zshrc`) end-to-end, verifying that `mise`, `starship`, `zoxide`, and `fzf` guards handle missing binaries gracefully. |

