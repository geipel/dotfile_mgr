# Working in this repository

Read `GOALS.md` before making changes, and `TESTING.md` before changing tests.
`README.md` describes the layout and usage. `TODO.md` captures planned work.

## Rules

* This is a `chezmoi` source directory. Add new repo-only files to `.chezmoiignore`.
* Test steps belong in the `Makefile`; CI only calls its targets. Add a CI step for each new target.
* Test with `make docker-<target>` before committing.
* Do not run `chezmoi apply`, `install-packages` or `apply_*` targets on this machine without asking.
* Work on a branch and open a pull request; do not push to `main`.
* Keep documentation updated, as new features are added.
