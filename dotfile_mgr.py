#!/usr/bin/env python3
# =============================================================================
# Copyright (c) 2024 by Mike Geipel
# MIT License: https://github.com/geipel/dotfile_mgr/blob/main/LICENSE
# =============================================================================

"""Run this repo's Makefile targets inside a disposable Docker or Tart environment.

The working tree is shared read-only, so uncommitted changes are tested. The `fmt`
backend is the exception: its persistent container mounts the repo read-write so the
format-on-edit hook can write files back in place.
Standard library only; must run on the Python 3.9 shipped with macOS.
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent
DOCKER_IMAGE = "ubuntu:26.04"
TART_IMAGE = "ghcr.io/cirruslabs/macos-tahoe-base:latest"
TART_REPO = "/Volumes/My Shared Files/repo"
FMT_IMAGE = "dotfile-mgr-fmt:local"
FMT_CONTAINER = "dotfile-mgr-fmt"


class MgrError(Exception):
    """An error to show to the user without a traceback."""


def setup_target(target: str) -> str:
    return "setup_lint" if target.startswith("lint") else "setup_apply"


class Runner:
    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run

    def run(self, cmd: list[str], check: bool = True) -> int:
        if self.dry_run:
            print("+", " ".join(repr(c) if " " in c else c for c in cmd))
            return 0
        code = subprocess.call(cmd)
        if check and code:
            raise MgrError(f"command failed with exit code {code}: {cmd[0]}")
        return code

    def start(self, cmd: list[str]):
        if self.dry_run:
            self.run(cmd)
            return None
        return subprocess.Popen(cmd)

    def require(self, program: str) -> None:
        if not self.dry_run and shutil.which(program) is None:
            raise MgrError(f"'{program}' is not installed or not on PATH")


def docker(runner: Runner, target: str, image: str, shell: str) -> None:
    runner.require("docker")
    tty = ["-it"] if target == "shell" else []
    runner.run(
        [
            "docker",
            "run",
            "--rm",
            *tty,
            "-v",
            f"{REPO}:/repo:ro",
            image,
            "bash",
            "/repo/.test/docker-entry.sh",
            target,
            setup_target(target),
            shell,
        ]
    )


def check_apple_silicon() -> None:
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        raise MgrError("tart-* targets are only supported on Apple Silicon Macs")


def wait_for_vm(runner: Runner, name: str, timeout: int = 180) -> None:
    deadline = time.monotonic() + timeout
    while runner.run(["tart", "exec", name, "true"], check=False):
        if time.monotonic() > deadline:
            raise MgrError("timed out waiting for the VM")
        time.sleep(3)


def tart(runner: Runner, target: str, image: str, shell: str) -> None:
    check_apple_silicon()
    runner.require("tart")
    name = f"dotfiles-{uuid.uuid4().hex[:8]}"
    goal = "apply_full" if target == "shell" else target
    make = ["tart", "exec", name, "/bin/bash", "-lc", f"make -C '{TART_REPO}' {setup_target(goal)} {goal} DISPOSABLE=1"]
    vm = None
    runner.run(["tart", "clone", image, name])
    try:
        vm = runner.start(["tart", "run", "--no-graphics", f"--dir=repo:{REPO}:ro", name])
        wait_for_vm(runner, name)
        runner.run(make)
        if target == "shell":
            runner.run(["tart", "exec", "-i", "-t", name, f"/bin/{shell}", "-l"], check=False)
    finally:
        runner.run(["tart", "stop", name], check=False)
        if vm:
            vm.wait()
        runner.run(["tart", "delete", name], check=False)


def container_exists(runner: Runner, name: str) -> bool:
    return runner.run(["docker", "container", "inspect", name], check=False) == 0


def build_args_from_env(names: list[str]) -> list[str]:
    """--build-arg flags for whichever of `names` are set in the environment.

    The Dockerfile's ARGs carry their own defaults, so this is a no-op (and the
    defaults apply) when invoked without the Makefile's pinned versions set.
    """
    args = []
    for name in names:
        if name in os.environ:
            args += ["--build-arg", f"{name}={os.environ[name]}"]
    return args


def fmt(runner: Runner, target: str, image: str, shell: str) -> None:
    runner.require("docker")
    if target == "up":
        if container_exists(runner, FMT_CONTAINER):
            runner.run(["docker", "start", FMT_CONTAINER])
        else:
            build_args = build_args_from_env(["RUFF_VERSION", "SHFMT_VERSION", "TAPLO_VERSION"])
            runner.run(
                ["docker", "build", "-f", str(REPO / ".test" / "fmt.Dockerfile"), *build_args, "-t", image, str(REPO)]
            )
            # Read-write mount (no ':ro'): unlike docker()'s disposable mount, this
            # container must write formatted files back into the repo.
            runner.run(
                ["docker", "run", "-d", "--name", FMT_CONTAINER, "-v", f"{REPO}:/repo", image, "sleep", "infinity"]
            )
    elif target == "down":
        runner.run(["docker", "rm", "-f", FMT_CONTAINER], check=False)
    else:
        raise MgrError(f"fmt target must be 'up' or 'down', not {target!r}")


BACKENDS = {"docker": (docker, DOCKER_IMAGE), "tart": (tart, TART_IMAGE), "fmt": (fmt, FMT_IMAGE)}


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("environment", choices=sorted(BACKENDS))
    parser.add_argument("target", help="a Makefile target, or 'shell'")
    parser.add_argument("--image", help="override the default image")
    parser.add_argument("--shell", choices=["bash", "zsh"], default="zsh")
    parser.add_argument("--dry-run", action="store_true", help="print commands only")
    args = parser.parse_args(argv)
    if not args.target.replace("_", "").isalnum():
        parser.error(f"invalid target: {args.target}")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    backend, default_image = BACKENDS[args.environment]
    try:
        backend(Runner(args.dry_run), args.target, args.image or default_image, args.shell)
    except MgrError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
