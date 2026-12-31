#!/bin/bash
# Runs as root inside a disposable Ubuntu container: docker-entry.sh TARGET SETUP SHELL
set -euo pipefail
target=$1 setup=$2 shell=$3

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends make ca-certificates git  # same as the CI container; setup_* adds the rest

# Container mode runs as root, without sudo
if [[ $target == test_container || $target == apply_container ]]; then
    exec make -C /repo "$setup" "$target" DISPOSABLE=1
fi

DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends sudo
useradd -m -s /bin/bash tester
echo "tester ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers

if [[ $target == shell ]]; then
    su - tester -c "make -C /repo setup_apply apply_full DISPOSABLE=1"
    exec su - tester -s "/bin/$shell"
fi
exec su - tester -c "make -C /repo $setup $target DISPOSABLE=1"
