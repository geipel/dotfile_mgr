# TODO: Live-Machine Verification Checklist

Use this checklist to verify a full, end-to-end `chezmoi` bootstrap on a real or virtual **macOS** and **Ubuntu** machine (including `installPackages = true`, runtime installations, and interactive login shell behavior, which are skipped in headless CI).

---

## 1. Prepare an Isolated Test Environment

* [ ] **macOS (Apple Silicon and/or Intel):**
  * Create a temporary Admin user in **System Settings → Users & Groups** (or launch a clean macOS VM via UTM/Tart/Parallels) so Homebrew/MacPorts and `$HOME` changes remain isolated.
  * *Notes on testing with [Tart](https://github.com/openai/tart) (commands not yet tried):*
    * macOS can't run as a real Docker container, so use a disposable VM on an Apple Silicon Mac.
    * Install: `brew trust openai/tools && brew install openai/tools/tart`
    * Create and start: `tart clone ghcr.io/cirruslabs/macos-tahoe-vanilla:latest dotfiles-test && tart run dotfiles-test` (login `admin` / `admin`; large download, roughly 25 GB).
    * Use the `vanilla` image: `base` already has Homebrew, which would skip that bootstrap step.
    * Covers only Apple Silicon/Homebrew, not Intel/MacPorts.
    * Remove the VM afterwards with `tart delete dotfiles-test`.
* [ ] **Ubuntu (26.04 LTS):**
  * Launch a clean Ubuntu VM with `sudo` access (for example: `multipass launch 26.04 --name dotfiles-test && multipass shell dotfiles-test`).
  * *(Note: Do not use a root-only Docker container for this test, as containers trigger `isContainer = true` and skip `sudo` package installation.)*

---

## 2. Run a Clean Bootstrap (`installPackages = true`)

* [ ] Run the bootstrap command:
  ```bash
  sh -c "$(curl -fsLS get.chezmoi.io)" -- -b "$HOME/.local/bin" init --apply geipel/dotfile_mgr
  ```
* [ ] When prompted `Install OS packages (Homebrew/MacPorts/APT)?`, answer **`y`** (`true`).
* [ ] Confirm `chezmoi data` reflects `"installPackages": true` and `"isContainer": false`.
* [ ] Verify `run_onchange_before_install-packages.sh` completes cleanly without `sudo` or TTY errors:
  * [ ] **macOS (`arm64`):** Installs Homebrew (if absent) and the selected tools.
  * [ ] **macOS (`amd64` / other):** Installs the selected MacPorts ports and selects Python.
  * [ ] **Ubuntu:** Installs the selected APT packages.
* [ ] Verify `run_onchange_after_mise-install.sh` installs all tools listed in `~/.config/mise/config.toml` (`python`, `uv`, `node`, `actionlint`).

---

## 3. Verify Login & Interactive Shell Behavior

Open a brand-new login shell (`exec zsh -l` or `exec bash -l`) and verify every item below:

* [ ] **XDG Base Directories:**
  * Run `env | grep ^XDG_` and confirm `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME`, `XDG_CACHE_HOME`, and `XDG_BIN_HOME` are all exported.
* [ ] **`PATH` Ordering:**
  * Run `echo "$PATH" | tr ':' '\n' | head -n 5` and confirm `~/.local/bin` appears first, followed by Homebrew (`/opt/homebrew/bin`) or MacPorts (`/opt/local/bin`) ahead of `/usr/bin`.
* [ ] **`mise` Shims & Interactive Activation:**
  * Run `which python uv node mise` in an interactive shell and confirm they resolve to `mise`-managed paths.
  * Run `zsh -c 'which python'` (and `bash -c 'which python'`) to confirm non-interactive subshells resolve via `mise` shims.
* [ ] **Modern CLI Tools & Aliases:**
  * Confirm `rg`, `fzf`, `zoxide`, `eza`, and `bat` (or `batcat` on Ubuntu) are on `PATH`.
  * Run `type ls ll tree cat grep` and confirm aliases point to `eza`, `bat`/`batcat --paging=never`, and `rg`.
* [ ] **Prompt Rendering:**
  * **Zsh:** Confirm the two-line **Pure** prompt renders properly (directory, Git branch/status, command duration, `❯`).
  * **Bash (without Starship, e.g., default macOS):** Confirm the fallback prompt (`\w \$ `) renders cleanly with no errors.
  * **Bash (with Starship installed, e.g., Linux):** Confirm **Starship** initializes automatically and picks up `~/.config/starship.toml`.
* [ ] **XDG History Location:**
  * Run `echo "$HISTFILE"` and verify it points to `~/.local/state/zsh/history` (Zsh) or `~/.local/state/bash/history` (Bash).
* [ ] **Excluded Repo Files:** * Confirm `~/README.md`, `~/TODO.md`, and `~/.github` do **not** exist in `$HOME`.

---

## 4. Verify Idempotency & On-Demand Helper

* [ ] Run `chezmoi apply` a second time and verify it finishes immediately **without** re-running `run_onchange_before_install-packages.sh` or `run_onchange_after_mise-install.sh`.
* [ ] Run `make install` again and confirm it reports no changes.
* [ ] Clean up the temporary macOS user account or delete the test VM (`multipass delete dotfiles-test && multipass purge`).

---

## 5. Format-on-Edit Hook Follow-ups

Deferred from the initial implementation (`.claude/settings.json`, `.test/fmt-hook.sh`,
`dotfile_mgr.py`'s `fmt` backend) — see `TESTING.md` for how it works.

* [ ] Confirm the pinned `SHFMT_VERSION` (`3.10.0`) and `TAPLO_VERSION` (`0.9.3`) in the `Makefile`
  are still current, valid releases, and bump if not. They were set from a plan draft without a
  final check against the actual GitHub releases.
* [ ] Check whether Claude Code's `MultiEdit` tool (where it exists as a name distinct from `Edit`)
  needs its own entry in the `PostToolUse` matcher in `.claude/settings.json` — it currently only
  matches `Write|Edit`, so edits made through `MultiEdit`, if any, would silently skip formatting.
* [ ] Consider having `fmt_up` detect a changed `.test/fmt.Dockerfile` and rebuild automatically,
  instead of requiring a manual `fmt_down` first (see the limitation noted in `TESTING.md`).

---

## 6. Installer Follow-ups

* [ ] Add `clangd`, `clang-tidy` and `valgrind` (Linux only).
* [ ] Find MacPorts names for `clang-format`, `mypy` and `ty`.
* [ ] Offer Chrome, VS Code and the Claude desktop app on Ubuntu (they need extra APT repositories).
* [ ] Confirm every package name with a real install on each platform.
