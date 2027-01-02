# Dotfiles (`chezmoi`)

Cross-platform dotfiles for developer environment, managed with [`chezmoi`](https://chezmoi.io) supporting:
**macOS** (Homebrew, or MacPorts on Intel Macs without Homebrew), **Ubuntu hosts**, and **Linux Docker/Dev Containers**.

---

See [`GOALS.md`](GOALS.md) for what this repository is trying to achieve.
See [`TESTING.md`](TESTING.md) for key insights as to how testing is automated.

## How `chezmoi` Support Works

`chezmoi` stores source files in this repository using naming prefixes (`dot_`, `executable_`) and Go `text/template` files (`.tmpl`) that render differently depending on the target OS, architecture, and environment:

* **Environment Detection (`.chezmoi.toml.tmpl`):**
  * Automatically detects container environments (`/.dockerenv`, `/run/.containerenv`, `REMOTE_CONTAINERS`, or `CODESPACES`) and sets `isContainer = true`.
  * On non-container hosts, prompts once during `chezmoi init` (`Install OS packages (Homebrew/MacPorts/APT)?`, defaulting to `false`) and stores the answer as `installPackages` in `~/.config/chezmoi/chezmoi.toml`.
* **Declarative Package & Runtime Lists:**
  * `.chezmoidata.toml` defines OS-specific packages for macOS with Homebrew (taps, brews, and casks), macOS with MacPorts, and Ubuntu (APT packages).
  * `dot_config/mise/config.toml` defines cross-platform developer runtimes and CLI tools (`python`, `uv`, `node`, and `actionlint`).
  * `.chezmoiexternal.toml` downloads the Pure prompt on Linux.
* **Automated `run_onchange_` Scripts (`.chezmoiscripts/`):**
  * `run_onchange_before_install-packages.sh.tmpl`: Runs the installer before dotfiles are applied whenever the tool list in `.chezmoidata.toml` changes, **only if** `installPackages = true` and `isContainer = false`.
  * `run_onchange_after_mise-install.sh.tmpl`: Runs after files are applied whenever `dot_config/mise/config.toml` changes, installing or updating `mise`-managed tools.
* **Installer (`dotinstall/`):** see below.

## Installing Tools

```bash
make install ARGS=--dry-run   # Try the menu: nothing is installed, removed or saved
make install                  # Choose what to install or remove
make upgrade                  # Upgrade installed packages and mise tools
```

Tools are listed in groups in `.chezmoidata.toml`. The `core` and `dev` groups are selected by default;
`desktop` is not. The menu shows what is installed, and lets you select or unselect a group or a
single tool. To unselect `dev`, press its number until the action reads `skip` (nothing installed yet)
or `uninstall` (to remove what is there).

* The installer may manage **anything in its list**, including tools you installed by hand.
  Choosing `uninstall` removes them. You always see the plan and confirm it first.
* A hand-installed cask app is first adopted by Homebrew, then uninstalled. Anything else installed
  outside the package manager is reported, for you to remove by hand.
* Tools the system or dotfiles depend on (such as `git`, `zsh`, `python` and `mise`) are never removed.
* Unselecting is remembered per machine in `~/.config/dotinstall/state.json`. A new tool added to a
  default group is installed on the next run; elsewhere it shows as missing until you choose it.
* Without a terminal (or with `ARGS=--yes`) it applies the saved choices, else the default groups,
  and never uninstalls. `ARGS="--yes --groups desktop"` adds groups.
* Optional `mise` tools go in `~/.config/mise/conf.d/dotinstall.toml`. Always-on ones stay in
  `dot_config/mise/config.toml`.

**Architecture:** `catalog.py` reads the tool list and picks the package manager, `backends/` has one
module per manager, `plan.py` decides and performs changes, `menu.py` is the user interface and
`state.py` the saved choices. Nothing in it is templated, so Ruff and `pytest` cover it directly.

---

## Quick Start & Bootstrap

### Fresh Machine (Automated Bootstrap)
```bash
sh -c "$(curl -fsLS get.chezmoi.io)" -- -b "$HOME/.local/bin" init --apply geipel/dotfile_mgr
```
### Container / Non-Interactive Setup
```bash
chezmoi init --source=. --promptDefaults
chezmoi apply --source=. --force
```

### Local Testing & Validation (`Makefile`)
Test the working tree, including uncommitted changes, before pushing (see [`TESTING.md`](TESTING.md)):

```bash
make help              # List all targets
make docker-lint       # Lint in an Ubuntu container
make docker-test_full  # Full install and verification
make docker-shell      # Full install, then a login shell
make tart-test_basic   # macOS VM (Apple Silicon only)
```

### Format-on-Edit Hook (Claude Code)
`.claude/settings.json` wires a `PostToolUse` hook (`.test/fmt-hook.sh`) that formats Python,
Bash, and TOML files (not templates) with `ruff`/`shfmt`/`taplo` after Claude Code writes or edits them. The hook needs `jq`; none of
those formatters need to be installed on your machine — they run inside a persistent Docker container
instead (see `TESTING.md` for why it's persistent rather than disposable like `docker-*`/`tart-*`).

This is **opt-in per session, not automatic**:

```bash
make fmt_up    # Build (first time) and start the container -- enables the hook
make fmt_down  # Stop and remove the container -- the hook silently no-ops until you fmt_up again
```

The hook never starts the container itself, so if you haven't run `make fmt_up`, edits simply
aren't formatted — nothing breaks, nothing errors, it just does nothing. `make fmt_down` keeps the
built image cached for a fast restart; to also reclaim that disk space, run
`docker rmi dotfile-mgr-fmt:local` (next `fmt_up` then rebuilds from scratch).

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
| **macOS with Homebrew, or Apple Silicon** | Homebrew (`brew bundle`) | Optional via `installPackages` prompt or `make install`; bootstraps Homebrew if missing; CLI tools and GUI casks. |
| **Intel macOS without Homebrew** | MacPorts (`sudo port`) | Optional via `installPackages` prompt or `make install`; CLI tools; selects `python314`. |
| **Ubuntu Linux (Host)** | APT (`apt-get`) | Optional via `installPackages` prompt or `make install`; core shell, Python and CLI tools; `mise` via its official installer. Requires 26.04 or newer. |
| **Containers (Docker / Podman / Dev Containers)** | Skips OS package manager | Detected via `isContainer`; forces `installPackages = false`, applies dotfiles and `mise` tools only, and omits SSH private keys. |

## Repository Structure

```text
~/.local/share/chezmoi/
├── .chezmoi.toml.tmpl                               # Container detection (`isContainer`) and opt-in `installPackages` prompt
├── .chezmoidata.toml                                # Package lists (Homebrew, MacPorts, APT) and the Intel Homebrew path
├── .chezmoiexternal.toml                            # Downloads the Pure prompt on Linux
├── .chezmoiignore                                   # Keeps repo-only files out of `$HOME`
├── .claude/settings.json                            # Claude Code format-on-edit hook
├── .chezmoiremove                                 # Files to delete from `$HOME`
├── .chezmoiscripts/
│   ├── run_onchange_before_install-packages.sh.tmpl # Runs the installer (only if `installPackages = true`)
│   └── run_onchange_after_mise-install.sh.tmpl      # Installs mise tools when their config changes
├── .editorconfig                                    # Shell formatting style
├── .github/workflows/ci.yml                         # CI: runs `Makefile` targets
├── .gitignore                                       # Files Git does not track
├── .taplo.toml                                      # TOML formatting style
├── .test/
│   ├── docker-entry.sh                              # Sets up the disposable Docker test container
│   ├── fmt-hook.sh                                  # Formats files edited by Claude Code
│   └── fmt.Dockerfile                               # Image with the formatters
├── .vscode/                                         # Editor settings and recommended extensions
├── dot_config/
│   ├── mise/config.toml                             # Global tools (python, uv, node, actionlint)
│   └── starship.toml                                # Bash prompt, styled like Pure
├── dot_bash_profile.tmpl                            # Bash login setup
├── dot_bashrc.tmpl                                  # Bash interactive config
├── dot_zshenv.tmpl                                  # Zsh environment
├── dot_zprofile.tmpl                                # Zsh login setup
├── dot_zshrc.tmpl                                   # Zsh interactive config
├── dot_gitconfig.tmpl                               # Git config, using delta when present
├── dotinstall/                                    # Interactive installer (`make install`)
│   └── backends/                                  # Homebrew, MacPorts, APT and mise
├── tests/
│   ├── test_dotinstall.py                           # `pytest` tests for the installer
│   ├── test_dotfile_mgr.py                          # `pytest` tests for the helper
│   └── test_fmt_hook.py                             # `pytest` tests for the format hook
├── dotfile_mgr.py                                   # Runs `make` targets in Docker or Tart; manages the format container
├── Makefile                                         # All setup and test targets
├── ruff.toml                                        # Python lint and format rules
├── CLAUDE.md                                        # Instructions for Claude Code
├── GOALS.md                                         # What this repository is for
├── LICENSE                                          # MIT license
├── README.md                                        # Usage and architecture
├── TESTING.md                                       # Testing guide and known issues
└── TODO.md                                          # Planned work
```
`chezmoi` skips source entries that start with a dot, apart from its own `.chezmoi*` files.
Other repo-only files must be listed in `.chezmoiignore`.

