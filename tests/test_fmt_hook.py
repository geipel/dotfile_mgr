"""Which files the format-on-edit hook hands to which formatter."""

from __future__ import annotations

import json
import os
import subprocess

import pytest

import dotfile_mgr as mgr

FAKE_DOCKER = """#!/bin/sh
if [ "$1" = inspect ]; then echo true; else echo "$@" >> "$DOCKER_LOG"; fi
"""


@pytest.mark.parametrize(
    "name,tool",
    [
        ("dotfile_mgr.py", "ruff"),
        (".test/docker-entry.sh", "shfmt"),
        (".chezmoidata.toml", "taplo"),
        ("dot_zprofile.tmpl", None),
        ("dot_bashrc.tmpl", None),
        (".chezmoiscripts/run_onchange_after_mise-install.sh.tmpl", None),
        (".chezmoiexternal.toml", None),
        ("README.md", None),
    ],
)
def test_hook_picks_formatter(tmp_path, name, tool):
    docker, log = tmp_path / "docker", tmp_path / "log"
    docker.write_text(FAKE_DOCKER)
    docker.chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}", "DOCKER_LOG": str(log)}
    event = json.dumps({"tool_input": {"file_path": str(mgr.REPO / name)}})
    subprocess.run(["bash", str(mgr.REPO / ".test" / "fmt-hook.sh")], input=event, env=env, text=True, check=True)
    calls = log.read_text() if log.exists() else ""
    assert (tool in calls) if tool else not calls
