# Test targets. Names: <environment>-<target>; underscores join words in a target.
# Must stay compatible with GNU make 3.81 (the version shipped with macOS).
SHELL := /bin/bash
.DEFAULT_GOAL := help
.NOTPARALLEL:

export PATH := $(HOME)/.local/bin:$(PATH)
export PYTHONDONTWRITEBYTECODE := 1

ACTIONLINT_VERSION ?= 1.7.12
BIN := $(HOME)/.local/bin
RUFF_VERSION ?= 0.17.8
SHFMT_VERSION ?= 3.10.0
TAPLO_VERSION ?= 0.9.3
FMT_IMAGE ?= dotfile-mgr-fmt:local
P := set -euo pipefail;
CM := chezmoi --source="$(CURDIR)"
# Lets templates render on a machine where 'chezmoi init' has never run
DATA := --override-data '{"isContainer":false,"installPackages":false}'
SUDO := $(shell [ "$$(id -u)" = 0 ] || echo sudo)
UNAME := $(shell uname -s)
# Prefer uv: it supplies a Python new enough for tomllib, plus pytest
PY = $(shell command -v uv >/dev/null && echo 'uv run --no-project --python 3.12 --with pytest --with pytest-cov python' || echo python3)

help: ## Show targets
	@echo "Run here:          make <target>"
	@echo "Run in Docker:     make docker-<target>   (or docker-shell)"
	@echo "Run in a Tart VM:  make tart-<target>     (or tart-shell; Apple Silicon only)"
	@echo
	@grep -hE '^[a-z_]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-28s %s\n", $$1, $$2}'

# --- setup -------------------------------------------------------------------

setup_chezmoi:
	@$(P) command -v chezmoi >/dev/null || { script=$$(curl -fsLS get.chezmoi.io); sh -c "$$script" -- -b "$(BIN)"; }

setup_lint: packages_lint setup_chezmoi ## Install lint tools

# Packages come first: installing chezmoi needs curl
packages_lint:
ifeq ($(UNAME),Darwin)
	brew install shellcheck actionlint uv jq
else
	$(SUDO) apt-get update
	$(SUDO) env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends curl ca-certificates shellcheck git jq python3 python3-pytest python3-pytest-cov
	@command -v uv >/dev/null || { curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$(BIN)" UV_NO_MODIFY_PATH=1 sh; }
	@$(P) command -v actionlint >/dev/null || { mkdir -p "$(BIN)"; \
	  curl -fsSL https://raw.githubusercontent.com/rhysd/actionlint/main/scripts/download-actionlint.bash \
	  | bash -s -- $(ACTIONLINT_VERSION) "$(BIN)"; }
endif

setup_apply: packages_apply setup_chezmoi ## Install what the apply/verify targets need

packages_apply:
ifeq ($(UNAME),Linux)
	$(SUDO) apt-get update
	$(SUDO) env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends curl ca-certificates git zsh
endif

# --- lint --------------------------------------------------------------------

lint: lint_workflows lint_toml lint_bash lint_install_scripts lint_package_manager lint_gitconfig_nodelta lint_gitconfig_delta lint_ruff lint_python ## All lint targets

lint_workflows: ## actionlint
	actionlint -color

lint_toml: ## Parse TOML files, including hidden ones
	$(PY) -c 'import tomllib; [tomllib.load(open(p, "rb")) for p in (".chezmoidata.toml", "dot_config/starship.toml", "dot_config/mise/config.toml")]'

lint_bash: ## ShellCheck the Bash dotfiles and mise script
	$(P) $(CM) execute-template $(DATA) < dot_bash_profile.tmpl | shellcheck -s bash -e SC1091 -
	$(P) $(CM) execute-template $(DATA) < dot_bashrc.tmpl | shellcheck -s bash -e SC1090,SC1091 -
	$(P) $(CM) execute-template $(DATA) < .chezmoiscripts/run_onchange_after_mise-install.sh.tmpl | shellcheck -s bash -

lint_install_scripts: ## ShellCheck install scripts for each OS/arch
	@$(P) for f in .chezmoiscripts/run_onchange_before_install-packages.sh.tmpl dot_local/bin/executable_install-packages.tmpl; do \
	  for case in 'brew darwin arm64' 'brew darwin amd64' 'port darwin amd64' 'apt linux amd64'; do \
	    read -r pm os arch <<< "$$case"; \
	    echo "$$f: $$case"; \
	    $(CM) execute-template --override-data "{\"installPackages\":true,\"isContainer\":false,\"packageManager\":\"$$pm\",\"chezmoi\":{\"os\":\"$$os\",\"arch\":\"$$arch\",\"osRelease\":{\"id\":\"ubuntu\"}}}" < "$$f" \
	      | shellcheck -s bash -; \
	  done; \
	done

lint_package_manager: ## brew on Apple Silicon; on Intel, brew if installed, else port
	@$(P) tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; cm=$$(command -v chezmoi); touch "$$tmp/brew"; \
	check() { \
	  got=$$(PATH="$$tmp" "$$cm" --source="$(CURDIR)" execute-template \
	    --override-data "{\"intelBrew\":\"$$3\",\"chezmoi\":{\"os\":\"$$1\",\"arch\":\"$$2\"}}" \
	    '{{ includeTemplate "package-manager" . }}'); \
	  echo "$$1 $$2, brew at $$3: $$got"; [ "$$got" = "$$4" ] || { echo "expected $$4" >&2; exit 1; }; \
	}; \
	check darwin amd64 "$$tmp/brew" brew; \
	check darwin amd64 "$$tmp/none" port; \
	check darwin arm64 "$$tmp/none" brew; \
	check linux amd64 "$$tmp/brew" apt

lint_gitconfig_nodelta: ## gitconfig renders without delta
	@$(P) tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; cm=$$(command -v chezmoi); \
	PATH="$$tmp" "$$cm" --source="$(CURDIR)" execute-template $(DATA) < dot_gitconfig.tmpl > "$$tmp/cfg"; \
	git config --list --file "$$tmp/cfg" >/dev/null; \
	if git config --file "$$tmp/cfg" --get core.pager; then echo "unexpected pager" >&2; exit 1; fi

lint_gitconfig_delta: ## gitconfig uses delta when present
	@$(P) tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; \
	printf '#!/bin/sh\nexit 0\n' > "$$tmp/delta"; chmod +x "$$tmp/delta"; \
	PATH="$$tmp:$$PATH" $(CM) execute-template $(DATA) < dot_gitconfig.tmpl > "$$tmp/cfg"; \
	test "$$(git config --file "$$tmp/cfg" --get core.pager)" = delta

lint_ruff: ## Python lint and format check
	$(P) uv=$$(command -v uv); \
	"$$uv" tool run ruff@$(RUFF_VERSION) check --no-cache .; \
	"$$uv" tool run ruff@$(RUFF_VERSION) format --no-cache --diff .

lint_python: ## pytest with coverage for the helper
	$(P) tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; \
	COVERAGE_FILE="$$tmp/coverage" $(PY) -m pytest -q -p no:cacheprovider \
	  --cov=dotfile_mgr --cov-report=term-missing --cov-fail-under=90 tests

# NOT part of `lint`: needs a real Docker daemon. Running it under `docker-lint` would be
# Docker-in-Docker -- that disposable container has no Docker socket of its own.
lint_fmt_image: ## Build the fmt image fresh and prove ruff/shfmt/taplo work inside it
	docker build -f .test/fmt.Dockerfile \
	  --build-arg RUFF_VERSION=$(RUFF_VERSION) --build-arg SHFMT_VERSION=$(SHFMT_VERSION) --build-arg TAPLO_VERSION=$(TAPLO_VERSION) \
	  -t $(FMT_IMAGE) .
	docker run --rm $(FMT_IMAGE) ruff --version
	docker run --rm $(FMT_IMAGE) shfmt --version
	docker run --rm $(FMT_IMAGE) taplo --version

# --- apply / verify (these modify $HOME) -------------------------------------

require_disposable:
	@[ -n "$${CI:-}" ] || [ "$(DISPOSABLE)" = 1 ] || { \
	  echo "This changes $(HOME). Use docker-/tart- targets, or set DISPOSABLE=1." >&2; exit 1; }

apply_basic: require_disposable ## Apply without installing packages
	$(CM) init --promptDefaults
	$(CM) apply --force

apply_container: require_disposable ## Apply and check container detection
	$(CM) init --promptDefaults
	$(P) $(CM) data | grep -q '"isContainer": true'
	$(CM) apply --force

apply_full: require_disposable ## Apply with package installs
	$(CM) init --promptDefaults
	$(CM) apply --force --override-data '{"isContainer":false,"installPackages":true}'

verify_files: ## Expected files are deployed, repo files are not
	@$(P) for f in .zshrc .zprofile .bashrc .bash_profile .gitconfig .config/mise/config.toml .config/starship.toml; do \
	  test -f "$$HOME/$$f" || { echo "missing $$f" >&2; exit 1; }; done; \
	test -x "$$HOME/.local/bin/install-packages"; \
	for f in README.md .github tests; do test ! -e "$$HOME/$$f" || { echo "unexpected $$f" >&2; exit 1; }; done

verify_syntax: ## Deployed shell files parse
	@$(P) for f in .bash_profile .bashrc .local/bin/install-packages; do bash -n "$$HOME/$$f"; done; \
	for f in .zprofile .zshrc; do zsh -n "$$HOME/$$f"; done

verify_gitconfig: ## Deployed gitconfig is valid
	$(P) test "$$(git config --file "$$HOME/.gitconfig" --get merge.conflictstyle)" = zdiff3

verify_login: ## Login shells start
	bash -lic 'exit 0'
	zsh -lic 'exit 0'

verify_tools: ## mise-managed tools resolve
	bash -lic 'which python uv node mise'
	zsh -lic 'which python uv node mise'

verify_no_sudo: ## Container mode did not need sudo
	@if command -v sudo >/dev/null; then echo "unexpected sudo" >&2; exit 1; fi

# --- groups ------------------------------------------------------------------

verify: verify_files verify_syntax verify_gitconfig verify_login
test_basic: apply_basic verify ## Apply without packages, then verify
test_container: apply_container verify verify_no_sudo ## Container mode
test_full: apply_full verify verify_tools ## Full install, then verify
test: test_full ## Same as test_full
check: docker-lint docker-test_full docker-test_container ## Everything, in Docker

# --- environments ------------------------------------------------------------

fmt_up: ## Start the persistent container with ruff/shfmt/taplo for the format hook
	RUFF_VERSION=$(RUFF_VERSION) SHFMT_VERSION=$(SHFMT_VERSION) TAPLO_VERSION=$(TAPLO_VERSION) \
	  python3 dotfile_mgr.py fmt up $(ARGS)

fmt_down: ## Stop and remove the format-hook container
	python3 dotfile_mgr.py fmt down $(ARGS)

docker-%:
	python3 dotfile_mgr.py docker $* $(ARGS)

tart-%:
	python3 dotfile_mgr.py tart $* $(ARGS)
