"""MacPorts."""

from __future__ import annotations

from dotinstall.backends.base import Backend

PORT = '/opt/local/bin/port'


class Port(Backend):
    def listed(self) -> set:
        lines = self.runner.output([PORT, '-q', 'installed']).splitlines()
        return {line.split()[0] for line in lines if '(active)' in line}

    def prepare(self) -> None:
        self.runner.sudo([PORT, 'selfupdate'])

    def install(self, tool) -> None:
        self.runner.sudo([PORT, 'install', *tool.packages])
        if 'python314' in tool.packages:
            for group in ('python', 'python3'):
                self.runner.sudo([PORT, 'select', '--set', group, 'python314'])

    def uninstall(self, tool) -> None:
        self.runner.sudo([PORT, 'uninstall', *tool.packages])

    def upgrade(self) -> None:
        self.prepare()
        self.runner.sudo([PORT, 'upgrade', 'outdated'])
