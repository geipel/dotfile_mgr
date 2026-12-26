# Dotfiles (`chezmoi`)

Cross-platform dotfiles and developer environment managed with [chezmoi](https://chezmoi.io).

## Supported Environments

| Platform | Package Strategy | Behavior |
| :--- | :--- | :--- |
| **macOS (Apple Silicon / `arm64`)** | Homebrew (`brew bundle`) | Optional via `installPackages` prompt or `~/.local/bin/install-packages`; bootstraps Homebrew if missing and installs CLI tools + GUI casks. |
| **macOS (Intel / Other Architectures)** | MacPorts (`sudo port`) | Optional via `installPackages` prompt or `~/.local/bin/install-packages`; updates ports tree, installs CLI tools, and selects `python313`. |
| **Ubuntu Linux (Host)** | APT (`apt-get`) | Optional via `installPackages` prompt or `~/.local/bin/install-packages`; installs core shell, Python, Docker, and modern CLI utilities. |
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
├── dot_zprofile.tmpl                              # Zsh login profile (XDG dirs, PATH, mise shims)
├── dot_zshrc.tmpl                                 # Zsh interactive config (mise, Pure prompt, CLI aliases)
├── dot_gitconfig.tmpl                             # Git configuration with lookPath guard for git-delta
├── dot_config/
│   └── mise/
│       └── config.toml                            # Global runtimes & tools (python, uv, node, actionlint, pure)
└── README.md                                      # Repository documentation (not deployed to \$HOME)

