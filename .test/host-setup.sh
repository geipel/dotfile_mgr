#!/bin/bash
# Runs as root inside the disposable Ubuntu container (see Makefile).
set -euo pipefail

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends curl ca-certificates git zsh sudo
useradd -m -s /bin/bash tester
echo "tester ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers

su - tester -c '
set -euo pipefail
sh -c "$(curl -fsLS get.chezmoi.io)" -- -b "$HOME/.local/bin"
data="{\"isContainer\":false,\"installPackages\":true}"
"$HOME/.local/bin/chezmoi" init --source=/repo --promptDefaults
"$HOME/.local/bin/chezmoi" apply --source=/repo --override-data "$data" --force
'
