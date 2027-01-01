#!/bin/bash
# Claude Code PostToolUse(Write|Edit) hook: format the edited file using the persistent
# dotfile-mgr-fmt container (see `make fmt_up`/`fmt_down`). Never blocks the edit: exits 0
# on every path, including "container isn't running" and formatting failures.
set -u

input=$(cat)
file_path=$(jq -r '.tool_input.file_path // empty' <<<"$input")
[[ -n "$file_path" ]] || exit 0

repo_root=$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel 2>/dev/null) || exit 0

case "$file_path" in
  "$repo_root"/*) relpath=${file_path#"$repo_root"/} ;;
  *) exit 0 ;; # edit outside this repo
esac

[[ "$(docker inspect -f '{{.State.Running}}' dotfile-mgr-fmt 2>/dev/null)" == "true" ]] || exit 0

case "$(basename "$file_path")" in
  *.py)
    docker exec dotfile-mgr-fmt ruff format "/repo/$relpath" ;;
  *.sh | *.sh.tmpl | *.bash | *.zsh | dot_bashrc.tmpl | dot_bash_profile.tmpl | dot_zshrc.tmpl | dot_zprofile.tmpl | dot_zshenv.tmpl)
    docker exec dotfile-mgr-fmt shfmt -w "/repo/$relpath" ;;
  *.toml | *.toml.tmpl)
    docker exec dotfile-mgr-fmt taplo format "/repo/$relpath" ;;
  *)
    exit 0 ;;
esac

exit 0
