"""What every package manager backend provides."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from dotinstall.runner import CommandError

# Where installers put programs; PATH may not include these yet
SEARCH = ('~/.local/bin', '/opt/homebrew/bin', '/usr/local/bin', '/opt/local/bin')


def find_program(name: str):
    """shutil.which, also looking in the usual install locations."""
    paths = os.pathsep.join(os.path.expanduser(path) for path in SEARCH)
    return shutil.which(name) or shutil.which(name, path=paths)


class Backend:
    def __init__(self, runner):
        self.runner = runner
        self._listed = None

    def listed(self) -> set:
        """Names of the packages this manager has installed."""
        raise NotImplementedError

    def present(self, tool) -> bool:
        """Installed by any means, including by hand."""
        if tool.app and Path('/Applications', tool.app).exists():
            return True
        if tool.command and find_program(tool.command):
            return True
        return self.managed(tool)

    def managed(self, tool) -> bool:
        """Installed by this package manager."""
        if self._listed is None:
            self._listed = self.listed()
        return all(package in self._listed for package in tool.packages)

    def adopt(self, tool) -> None:
        """Take over a hand-installed tool so that it can be uninstalled."""
        raise CommandError(f'{tool.name} was not installed by this package manager; remove it by hand')

    def prepare(self) -> None:
        """Run once before installing."""

    def install(self, tool) -> None:
        raise NotImplementedError

    def uninstall(self, tool) -> None:
        raise NotImplementedError

    def upgrade(self) -> None:
        """Upgrade everything this manager installed."""
