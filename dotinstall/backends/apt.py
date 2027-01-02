"""APT, plus the official installer scripts for tools Ubuntu does not package."""

from __future__ import annotations

from dotinstall.backends.base import Backend

SCRIPTS = {'mise': 'curl -fsSL https://mise.run | sh'}


class Apt(Backend):
    def listed(self) -> set:
        query = ['dpkg-query', '-W', '-f=${db:Status-Status} ${Package}\\n']
        lines = self.runner.output(query).splitlines()
        return {line.split()[1] for line in lines if line.startswith('installed ')}

    def prepare(self) -> None:
        self.runner.sudo(['apt-get', 'update'])

    def install(self, tool) -> None:
        self.runner.sudo(['apt-get', 'install', '-y', *tool.packages])

    def uninstall(self, tool) -> None:
        # No -y: apt lists anything else it would remove, and asks
        self.runner.sudo(['apt-get', 'remove', *tool.packages])

    def upgrade(self) -> None:
        self.prepare()
        self.runner.sudo(['apt-get', 'upgrade'])


class Script(Backend):
    def listed(self) -> set:
        return set()

    def install(self, tool) -> None:
        for package in tool.packages:
            self.runner.run(['/bin/bash', '-c', SCRIPTS[package]])

    def uninstall(self, tool) -> None:
        raise NotImplementedError(f'{tool.name} has no uninstaller')
