# Testing

The `Makefile` holds every test step. CI and the local environments call the same targets.

## Where a target runs

| Command | Runs in |
| :--- | :--- |
| `make <target>` | This machine |
| `make docker-<target>` | Disposable `ubuntu:26.04` container |
| `make tart-<target>` | Disposable macOS VM (Apple Silicon only) |

The last two call `dotfile_mgr.py`, which shares the working tree read-only and runs the
matching `setup_*` target first. Pass options with `ARGS`, for example
`ARGS="--dry-run"`, `ARGS="--image ubuntu:25.10"` or `ARGS="--shell bash"`.

## Targets

`make help` lists them all. The groups are:

* `lint`: static checks. Safe to run anywhere.
* `test_basic`: apply without installing packages, then verify.
* `test_container`: container detection, without sudo.
* `test_full`: install packages and tools, then verify.
* `fmt_up` / `fmt_down`: start/stop the persistent container (`ruff`, `shfmt`, `taplo`) that backs
  the Claude Code format-on-edit hook (`.claude/settings.json`, `.test/fmt-hook.sh`). Unlike the
  disposable `docker-*`/`tart-*` containers, this one stays running and mounts the repo
  **read-write**, since it formats files in place.
* `lint_fmt_image`: builds the format-hook image fresh and runs each tool's `--version` inside it,
  to prove the populated image actually works.

`apply_*` and `test_*` change `$HOME`, so on a bare machine they require `DISPOSABLE=1`.
CI sets `CI`, which also allows them.

## CI

`.github/workflows/ci.yml` runs each target as its own step. `lint` runs first, then
`test_basic` on Ubuntu and macOS, `test_container` in an Ubuntu container, and
`docker-test_full` for a full Ubuntu 26.04 install.
When adding a target to a group in the `Makefile`, add its step to the workflow too.

## Notes

* Templates are rendered before ShellCheck, with `--override-data` covering each OS/arch.
* `lint_gitconfig_*` controls `PATH` so both `delta` branches are tested.
* `verify_login` catches startup errors that `bash -n` and `zsh -n` cannot.

## Non-obvious issues

### Speed and network

* `test_full` downloads a lot: every APT package in `.chezmoidata.toml` (including `docker.io`),
  `chezmoi`, `mise`, Pure, and the `mise` tools. Docker runs start from a bare image and cache
  nothing between runs. For quick iteration, use `docker-lint` or `docker-test_basic`.
* The first Tart run also downloads the macOS VM image.
* `mise` and other downloads from GitHub can hit its rate limit for anonymous requests.

### What a passing run does not prove

* `test_basic` and `test_container` install no packages. Only `test_full` exercises package installs.
* `verify_login` checks that shells start, not that prompts or key bindings work. Check those
  with `make docker-shell`.
* Tart's `base` image already has Homebrew, so it does not test the Homebrew bootstrap.
* Tart covers Apple Silicon only, not Intel or MacPorts.

### Environment differences

* Docker starts with the same packages as the CI container (`make`, `ca-certificates`, `git`).
  Add anything else in a `setup_*` target, or preinstalled packages can hide a missing dependency.
* A container is detected as one, so package installs are skipped. `apply_full` overrides this.
* A fresh machine has no `chezmoi` config data, so `execute-template` needs `--override-data`.
* Full installs need Ubuntu 26.04 or newer (`starship` package, `fzf --bash` and `--zsh`).
* `apt-get install` installs nothing if any one package is unavailable.
* Node needs `libatomic1`, which minimal Ubuntu images lack.
* GitHub-hosted Apple Silicon runners cannot run Tart VMs (no nested virtualization).
* `lint_fmt_image` needs a real Docker daemon, so it is deliberately **not** part of `lint` or
  `check`. `docker-lint` runs the `lint` aggregate *inside* a disposable container that has no
  Docker socket of its own; adding `lint_fmt_image` there would be Docker-in-Docker. Run it
  directly on a host with Docker instead.
* `fmt up` only builds the image and creates the container the first time; if the container
  already exists it just `docker start`s it, even if `.test/fmt.Dockerfile` changed since. Run
  `fmt_down` then `fmt_up` to pick up Dockerfile edits.
* The hook skips `*.tmpl` files and `.chezmoiexternal.toml`: template syntax is not valid shell or
  TOML, and `shfmt` rewrites some templates badly. Zsh files are all templates, so none are formatted.
* Formatter style comes from `.editorconfig` (`shfmt`), `.taplo.toml` and `ruff.toml`.
* The hook always exits successfully, so formatting failures (or a missing `jq`) are silent.
* A brand-new `.claude/settings.json` (or a hook added to it) is not picked up by reopening
  `/hooks` alone — that only reloads hooks Claude Code already knew about. It took a full Claude
  Code session restart before the `PostToolUse` hook started firing; edits made after only
  reopening `/hooks` are silently not formatted.

### Editing the tests

* macOS ships GNU make 3.81, so avoid newer features such as `.ONESHELL`.
* The repo is mounted read-only, so tools must write caches and reports elsewhere.
* New repo-only files need an entry in `.chezmoiignore`, unless their names start with a dot.
  Otherwise `chezmoi` deploys them to `$HOME`.

### Harmless output

* `cannot set terminal process group` and `no job control` come from interactive shells
  running without a terminal.
* `which mise` in Zsh prints a shell function, which means activation worked.

## Installer

* `pytest` fakes every external command, so no test installs anything.
* `make install ARGS=--dry-run` runs the real menu and prints the commands it would run.
* `apply_full` sets `DOTFILES_GROUPS=all`, so full runs install every group. Without a terminal the
  installer never shows the menu and never uninstalls.
* `catalog.py` and the on-change script both must run on Python 3.9 (macOS).
* Package names are only proven by a real install: a dry run does not check them.
* With no saved choices, a run without a terminal installs the default groups (`core` and `dev`).
* Any listed, unprotected tool can be uninstalled, including ones installed by hand. Try changes with
  `--dry-run` first; tests for uninstall paths use the fake runner only.
* `--adopt` followed by uninstall for hand-installed cask apps has not been tried on a real Mac.
  Homebrew can refuse to adopt an app that differs from the cask; that tool is then reported as failed.
