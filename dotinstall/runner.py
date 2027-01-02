"""All external commands go through here, so dry runs and tests change nothing."""

from __future__ import annotations

import os
import shlex
import subprocess
import sys


class CommandError(Exception):
    pass


class Runner:
    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run

    def run(self, cmd: list) -> None:
        """A command that changes the system: only printed in a dry run."""
        print('+', ' '.join(shlex.quote(part) for part in cmd), flush=True)
        if self.dry_run:
            return
        try:
            code = subprocess.call(cmd)
        except OSError as error:
            raise CommandError(f'{cmd[0]}: {error.strerror}') from error
        if code:
            raise CommandError(f'{cmd[0]} failed with exit code {code}')

    def sudo(self, cmd: list) -> None:
        self.run(cmd if os.geteuid() == 0 else ['sudo', *cmd])

    def output(self, cmd: list) -> str:
        """A read-only query. A missing or failing program means 'nothing installed'."""
        try:
            return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.CalledProcessError):
            return ''

    def interactive(self) -> bool:
        return sys.stdin.isatty() and not os.environ.get('CI')
