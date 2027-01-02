"""One backend per package manager."""

from __future__ import annotations

from dotinstall.backends.apt import Apt, Script
from dotinstall.backends.brew import ARM_BREW, Brew, Cask
from dotinstall.backends.mise import Mise
from dotinstall.backends.port import Port

__all__ = ['create']


def create(manager: str, runner, intel_brew: str, machine: str) -> dict:
    """The backends usable with this system package manager, keyed by tool source."""
    if manager == 'brew':
        path = ARM_BREW if machine == 'arm64' else intel_brew
        system = {'brew': Brew(runner, path), 'cask': Cask(runner, path)}
    elif manager == 'port':
        system = {'port': Port(runner)}
    else:
        system = {'apt': Apt(runner), 'script': Script(runner)}
    return {**system, 'mise': Mise(runner)}
