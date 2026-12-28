# Dotfiles (`chezmoi`)

Cross-platform dotfiles for developer environment, managed with [`chezmoi`](https://chezmoi.io) supporting:
**macOS** (Apple Silicon via Homebrew, Intel/other via MacPorts), **Ubuntu hosts**, and **Linux Docker/Dev Containers**.

---

## How `chezmoi` Support Works

`chezmoi` stores source files in this repository using naming prefixes (`dot_`, `executable_`) and Go `text/template` files (`.tmpl`) that render differently depending on the target OS, architecture, and environment:

* **Environment Detection (`.chezmoi.toml.tmpl`):**
  * Automatically detects container environments (`/.dockerenv`, `/run/.containerenv`, `REMOTE_CONTAINERS`, or `CODESPACES`) and sets `isContainer = true`.
  * On non-container hosts, prompts once during `chezmoi init` (`Install OS packages (Homebrew/MacPorts/APT)?`, defaulting to `false`) and stores the answer as `installPackages` in `~/.config/chezmoi/chezmoi.toml`.
* **Declarative Package & Runtime Lists:**
  * `.chezmoidata.toml` defines OS-specific packages for macOS `arm64` (Homebrew taps, brews, and casks), other macOS architectures (MacPorts), and Ubuntu (APT packages).
  * `dot_config/mise/config.toml` defines cross-platform developer runtimes and CLI tools (`python`, `uv`, `node`, and `actionlint`).
  * `.chezmoiexternal.toml` downloads the Pure prompt on Linux.
* **Automated `run_onchange_` Scripts (`.chezmoiscripts/`):**
  * `run_onchange_before_install-packages.sh.tmpl`: Runs before dotfiles are applied whenever `.chezmoidata.toml` changes—**only if** `installPackages = true` and `isContainer = false`. Installs Homebrew (if missing) and syncs `brew bundle`, MacPorts, or APT packages.
  * `run_onchange_after_mise-install.sh.tmpl`: Runs after files are applied whenever `dot_config/mise/config.toml` changes, installing or updating `mise`-managed tools.
* **On-Demand Package Sync (`~/.local/bin/install-packages`):**
  * `dot_local/bin/executable_install-packages.tmpl` renders an executable helper script into `~/.local/bin/install-packages` so you can install or update OS packages manually at any time, even if you answered `false` during `chezmoi init`.

---

## Quick Start & Bootstrap

### Fresh Machine (Automated Bootstrap)
```bash
sh -c "$(curl -fsLS get.chezmoi.io)" -- init --apply geipel/dotfile_mgr
```
### Container / Non-Interactive Setup
```bash
chezmoi init --source=. --promptDefaults
chezmoi apply --source=. --force
```

### Local Testing & Validation (`Makefile`)
Run local linters or spin up disposable Ubuntu Docker environments to test changes before pushing (see [`TESTING.md`](TESTING.md) for details):

```bash
make help            # List all available targets and options
make lint            # Run TOML, actionlint, and ShellCheck validation locally
make test            # Run full Ubuntu host E2E test in Docker (installPackages=true)
make test-container  # Run Ubuntu container-mode test in Docker (isContainer=true)
make shell           # Spawn an interactive Bash login shell in the test container (or SHELL_BIN=zsh)
```

---

## Shell Architecture: Zsh & Bash

Both Zsh and Bash split configuration across multiple files to separate **environment/login setup** from **interactive shell features**.

### Why Different Files Are Used

| Purpose | Zsh File | Bash File | When It Runs & Why It Exists |
| :--- | :--- | :--- | :--- |
| **Universal Environment** | `~/.zshenv` (`dot_zshenv.tmpl`) | *(Handled in `~/.bash_profile`)* | Zsh reads `~/.zshenv` for **every** Zsh invocation (login, interactive, and scripts). Used strictly to export XDG Base Directory variables (`XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`, `XDG_BIN_HOME`). |
| **Login & `PATH` Setup** | `~/.zprofile` (`dot_zprofile.tmpl`) | `~/.bash_profile` (`dot_bash_profile.tmpl`) | Runs **once** for login shells (Terminal windows, SSH sessions). Sets `PATH` order (`~/.local/bin`, Homebrew, MacPorts) and activates `mise` shims (`mise activate <shell> --shims`) so GUI apps and non-interactive subshells find `mise` tools. In Zsh, placing `PATH` here ensures it runs *after* macOS's `/etc/zprofile` (`path_helper`). Bash login shells also source `~/.bashrc` at the end. |
| **Interactive Shell** | `~/.zshrc` (`dot_zshrc.tmpl`) | `~/.bashrc` (`dot_bashrc.tmpl`) | Runs for every **interactive** shell (`tmux` panes, IDE terminals, subshells). Configures XDG-compliant command history (`~/.local/state/<shell>/history`), completions, dynamic `mise` hooks (`mise activate <shell>`), prompts, and CLI aliases (`eza`, `bat`, `ripgrep`, `fzf`, `zoxide`). |

### Prompt Strategy (macOS Zsh vs. Linux/macOS Bash)

* **Zsh (Default on macOS):** Uses [**Pure**](https://github.com) (installed by Homebrew or MacPorts on macOS, and by `.chezmoiexternal.toml` on Linux), with a clean built-in fallback prompt (`%~ %# `) when Pure is not yet installed.
* **Bash (Default on most Linux distributions; secondary on macOS):**
  * Pure is a Zsh-only prompt and does not support Bash.
  * `dot_bashrc.tmpl` uses [**Starship**](https://starship.rs) (`eval "$(starship init bash)"`) **if `starship` is already installed**, styled via `~/.config/starship.toml` (`dot_config/starship.toml`) to match Pure's minimal two-line aesthetic.
  * **On macOS**, since Zsh is the default shell, Starship is not installed automatically; if you launch Bash on macOS without Starship installed, `~/.bashrc` falls back cleanly to a minimal colored prompt (`\[\e[34m\]\w\[\e[0m\] \$ `).
  * **On Linux**, where Bash is typically the default interactive shell, you can optionally install `starship` (for example via APT/package manager, `mise`, or the official Starship installer) to enable the Starship prompt automatically.

---

## Supported Environments

| Platform | Package Strategy | Behavior |
| :--- | :--- | :--- |
| **macOS (Apple Silicon / `arm64`)** | Homebrew (`brew bundle`) | Optional via `installPackages` prompt or `~/.local/bin/install-packages`; bootstraps Homebrew if missing and installs CLI tools + GUI casks. |
| **macOS (Intel / Other Architectures)** | MacPorts (`sudo port`) | Optional via `installPackages` prompt or `~/.local/bin/install-packages`; updates ports tree, installs CLI tools, and selects `python314`. |
| **Ubuntu Linux (Host)** | APT (`apt-get`) | Optional via `installPackages` prompt or `~/.local/bin/install-packages`; installs core shell, Python, Docker, modern CLI utilities, and `mise` (official installer). Requires 26.04 or newer. |
| **Containers (Docker / Podman / Dev Containers)** | Skips OS package manager | Detected via `isContainer`; forces `installPackages = false`, applies dotfiles and `mise` tools only, and omits SSH private keys. |

## Repository Structure

```text
~/.local/share/chezmoi/
├── .chezmoi.toml.tmpl                             # Container detection (`isContainer`) & opt-in `installPackages` prompt
├── .chezmoidata.toml                              # OS & architecture package definitions
├── .chezmoiignore                                 # Excludes README.md, .github/, macOS Library/ on Linux, and private SSH keys in containers
├── .chezmoiscripts/
│   ├── run_onchange_before_install-packages.sh.tmpl # Gated OS package installer (runs only if `installPackages = true`)
│   └── run_onchange_after_mise-install.sh.tmpl    # Installs/updates mise tools when config.toml changes (if `mise` is installed)
├── .github/
│   └── workflows/
│       └── ci.yml                                 # GitHub Actions CI (ShellCheck, actionlint, macOS/Ubuntu host, Ubuntu container)
├── dot_local/
│   └── bin/
│       └── executable_install-packages.tmpl       # On-demand CLI script (`~/.local/bin/install-packages`) to install/update OS packages
├── dot_bash_profile.tmpl                          # Bash login profile (XDG dirs, PATH, mise shims, sources .bashrc)
├── dot_bashrc.tmpl                                # Bash interactive config (mise, Pure-style prompt, CLI aliases)
├── dot_zshenv.tmpl                                # Zsh environment (XDG dirs)
├── dot_zprofile.tmpl                              # Zsh login profile (PATH, mise shims)
├── dot_zshrc.tmpl                                 # Zsh interactive config (mise, Pure prompt, CLI aliases)
├── dot_gitconfig.tmpl                             # Git configuration with lookPath guard for git-delta
├── dot_config/
│   ├── starship.toml                              # Starship configured to simulate Pure prompt, for bash installs
│   └── mise/
│       └── config.toml                            # Global runtimes & tools (python, uv, node, actionlint)
├── LICENSE                                        # MIT open-source license
├── README.md                                      # Repository documentation
├── TESTING.md                                     # Continuous Integration and Testing Guide
└── TODO.md                                        # Future Plans
```
