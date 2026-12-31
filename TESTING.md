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
