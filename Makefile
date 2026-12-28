IMAGE ?= ubuntu:26.04
SHELL_BIN ?= bash
.DEFAULT_GOAL := help
.PHONY: help lint test test-container shell check

define BASE_PKGS
apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends curl ca-certificates git zsh sudo
endef

define HOST_SETUP
set -euo pipefail; $(BASE_PKGS); \
useradd -m -s /bin/bash tester && echo "tester ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers; \
su - tester -c 'sh -c "$$(curl -fsLS get.chezmoi.io)" -- -b "$$HOME/.local/bin" && "$$HOME/.local/bin/chezmoi" init --source=/repo --promptDefaults --override-data "{\"isContainer\":false,\"installPackages\":true}" && "$$HOME/.local/bin/chezmoi" apply --source=/repo --force'
endef

help: ## Show available Makefile targets and usage options
	@echo "Usage: make [target] [IMAGE=ubuntu:26.04] [SHELL_BIN=bash|zsh]"
	@echo ""
	@echo "Targets:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

lint: ## Validate TOML files, GitHub workflows, and rendered shell templates locally
	python3 -c 'import tomllib, glob; [tomllib.load(open(p, "rb")) for p in glob.glob("**/*.toml", recursive=True)]'
	actionlint -color
	chezmoi execute-template --source=. < dot_bash_profile.tmpl | shellcheck -s bash -e SC1091 -
	chezmoi execute-template --source=. < dot_bashrc.tmpl | shellcheck -s bash -e SC1090,SC1091 -
	chezmoi execute-template --source=. < .chezmoiscripts/run_onchange_after_mise-install.sh.tmpl | shellcheck -s bash -
	for f in .chezmoiscripts/run_onchange_before_install-packages.sh.tmpl dot_local/bin/executable_install-packages.tmpl; do \
		for d in '{"installPackages":true,"isContainer":false,"chezmoi":{"os":"darwin","arch":"arm64"}}' \
		         '{"installPackages":true,"isContainer":false,"chezmoi":{"os":"darwin","arch":"amd64"}}' \
		         '{"installPackages":true,"isContainer":false,"chezmoi":{"os":"linux","arch":"amd64","osRelease":{"id":"ubuntu"}}}'; do \
			chezmoi execute-template --source=. --override-data "$$d" < "$$f" | shellcheck -s bash -; \
		done; \
	done
	tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; \
	PATH="/usr/bin:/bin" chezmoi execute-template --source=. < dot_gitconfig.tmpl > "$$tmp/no-delta.cfg"; \
	git config --list --file "$$tmp/no-delta.cfg" >/dev/null; \
	! git config --file "$$tmp/no-delta.cfg" --get core.pager >/dev/null; \
	printf '#!/bin/sh\nexit 0\n' > "$$tmp/delta" && chmod +x "$$tmp/delta"; \
	PATH="$$tmp:$$PATH" chezmoi execute-template --source=. < dot_gitconfig.tmpl > "$$tmp/delta.cfg" && git config --file "$$tmp/delta.cfg" --get core.pager | grep -qx 'delta'

test: ## Run full Ubuntu host E2E test in Docker (installPackages=true, isContainer=false)
	docker run --rm -v "$(PWD):/repo:ro" $(IMAGE) bash -lc '$(HOST_SETUP); su - tester -c "bash -lic \"which python uv node mise\" && zsh -lic \"which python uv node mise\""'

test-container: ## Run Ubuntu container-mode test in Docker (isContainer=true, installPackages=false)
	docker run --rm -v "$(PWD):/repo:ro" $(IMAGE) bash -lc 'set -euo pipefail; $(BASE_PKGS); sh -c "$$(curl -fsLS get.chezmoi.io)" -- -b "$$HOME/.local/bin"; "$$HOME/.local/bin/chezmoi" init --source=/repo --promptDefaults; "$$HOME/.local/bin/chezmoi" data | grep -q "\"isContainer\": true"; "$$HOME/.local/bin/chezmoi" apply --source=/repo --force; bash -lic "exit 0"; zsh -lic "exit 0"'

shell: ## Spawn an interactive login shell inside the configured Ubuntu test container
	docker run --rm -it -v "$(PWD):/repo:ro" $(IMAGE) bash -lc '$(HOST_SETUP); exec su - tester -s /bin/$(SHELL_BIN) -l'

check: lint test test-container ## Run all local lint, host E2E, and container tests

