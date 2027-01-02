"""Homebrew formulae and casks."""

from __future__ import annotations

import os

from dotinstall.backends.base import Backend

ARM_BREW = '/opt/homebrew/bin/brew'
INSTALLER = 'https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh'


class Brew(Backend):
    kind = '--formula'

    def __init__(self, runner, path: str = ARM_BREW):
        super().__init__(runner)
        self.path = path

    def listed(self) -> set:
        return set(self.runner.output([self.path, 'list', self.kind, '-1']).split())

    def prepare(self) -> None:
        if not os.path.exists(self.path):
            if self.runner.interactive():
                self.runner.run(['sudo', '-v'])
            script = f'NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL {INSTALLER})"'
            self.runner.run(['/bin/bash', '-c', script])
        self.runner.run([self.path, 'update'])

    def install(self, tool) -> None:
        self.runner.run([self.path, 'install', self.kind, *tool.packages])

    def uninstall(self, tool) -> None:
        self.runner.run([self.path, 'uninstall', self.kind, *tool.packages])

    def upgrade(self) -> None:
        self.runner.run([self.path, 'update'])
        self.runner.run([self.path, 'upgrade'])


class Cask(Brew):
    kind = '--cask'

    def adopt(self, tool) -> None:
        if not tool.app:
            super().adopt(tool)
        self.runner.run([self.path, 'install', '--cask', '--adopt', *tool.packages])

    def upgrade(self) -> None:
        """'brew upgrade' already covers casks."""

    def prepare(self) -> None:
        """The formula backend prepares Homebrew."""
