"""Optional mise tools, kept in their own config file.

chezmoi owns ~/.config/mise/config.toml (the always-on tools), so selections go in conf.d.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from dotinstall.backends.base import Backend, find_program


def executable() -> str:
    return find_program('mise') or 'mise'


def config_file() -> str:
    base = os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config'
    return str(Path(base) / 'mise' / 'conf.d' / 'dotinstall.toml')


class Mise(Backend):
    def listed(self) -> set:
        text = self.runner.output([executable(), 'ls', '--installed', '--json'])
        return set(json.loads(text or '{}'))

    def install(self, tool) -> None:
        for package in tool.packages:
            self.runner.run([executable(), 'use', '--path', config_file(), f'{package}@latest'])

    def uninstall(self, tool) -> None:
        self.runner.run([executable(), 'unuse', '--path', config_file(), *tool.packages])

    def upgrade(self) -> None:
        if shutil.which(executable()):
            self.runner.run([executable(), 'upgrade'])
