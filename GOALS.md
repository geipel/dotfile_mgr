# Goals

This repository manages dotfiles with `chezmoi`, set up so that a new or existing machine can be
configured consistently. Testing those dotfiles is a first-class concern.

## Platforms

* macOS: use Homebrew where installed; otherwise Homebrew on Apple Silicon, MacPorts on Intel.
* Ubuntu, including containers. Leave room for other Linux distributions and WSL.

## Testing

* **Test before committing.** Uncommitted changes can be tested locally, in disposable
  environments, without waiting for a push.
* **One definition per test.** Test steps live in the `Makefile`. CI calls those targets and
  normally does nothing that cannot also be done locally.
* **Granular failures.** Each test has its own named target and CI step, so a failure says what
  went wrong.
* **Same target, different environments.** The environment is a prefix (`docker-`, `tart-`), so
  new ones can be added without rewriting tests.
* **Clear limits.** Where an environment is unsupported, say so plainly (`tart-*` needs
  Apple Silicon).
* **Safe by default.** Tests do not change your own `$HOME` unless you opt in.

## Code

* Get the architecture right first; features can follow incrementally.
* Helper code has a robust command line interface and is covered by `pytest`.

## Documentation

* `README.md`: how to use the repository, and its architecture.
* `TESTING.md`: what the tests do, how to run them, and known gotchas.
* `TODO.md`: planned work.
