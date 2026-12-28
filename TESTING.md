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
| **`PATH="/usr/bin:/bin"` + `mktemp` `trap` in `make lint`** | When running `make lint` locally on a workstation that already has `git-delta` installed (via Homebrew, MacPorts, or APT), restricting `PATH` to `/usr/bin:/bin` forces `chezmoi`'s `lookPath "delta"` to evaluate to `false` so the non-`delta` branch is genuinely tested. Using `mktemp -d` with a shell `trap` guarantees temporary stub directories are always cleaned up, even if an assertion fails. |


---

## Local Testing via `Makefile`

The repository includes a [`Makefile`](Makefile) for running static linters and disposable Docker-based end-to-end tests locally before pushing changes. The local repository is mounted read-only (`/repo:ro`) so host files are never modified.

### Available Targets

| Target | Purpose & Behavior |
| :--- | :--- |
| **`make help`** *(default)* | Prints all available targets, descriptions, and configurable variables (`IMAGE` and `SHELL_BIN`). |
| **`make lint`** | Runs local static analysis matching the `lint-shell` CI job: parses all `.toml` files with Python's `tomllib`, lints `.github/workflows/ci.yml` with `actionlint`, renders `dot_bash_profile.tmpl`, `dot_bashrc.tmpl`, and `.chezmoiscripts/` across `darwin/arm64`, `darwin/amd64`, and `linux/amd64` (Ubuntu) for `ShellCheck`, and validates both branches of `dot_gitconfig.tmpl` (`lookPath "delta"` enabled and disabled) using `git config`. *(Requires `python3`, `actionlint`, `chezmoi`, `shellcheck`, and `git` installed locally.)* |
| **`make test`** | Spins up a disposable Ubuntu Docker container with a non-root `tester` user (`sudo` enabled) and overrides `isContainer=false` and `installPackages=true`. Executes the full host bootstrap (APT package installs, `mise` runtime installs, and `chezmoi apply`) and verifies `python`, `uv`, `node`, and `mise` resolve in both `bash -lic` and `zsh -lic`. |
| **`make test-container`** | Spins up a minimal root Ubuntu container without overriding `isContainer`, verifying automatic container detection (`"isContainer": true`), dotfile deployment, and `bash -lic` / `zsh -lic` startup parity with the `test-container` CI job. |
| **`make shell`** | Provisions the full Ubuntu host test environment (matching `make test`) and drops into an interactive login shell inside the container so you can visually inspect prompts (Pure / Starship), aliases, and `PATH` ordering. Defaults to `bash`; pass `SHELL_BIN=zsh` to launch Zsh. |
| **`make check`** | Runs `lint`, `test`, and `test-container` sequentially as a pre-push verification gate. |

### Configuration Variables

* **`IMAGE`** *(default: `ubuntu:24.04`)*: Override the Docker base image (for example, `make test IMAGE=ubuntu:22.04`).
* **`SHELL_BIN`** *(default: `bash`)*: Choose the interactive shell spawned by `make shell` (`make shell SHELL_BIN=zsh`).

