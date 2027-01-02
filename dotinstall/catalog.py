"""Turn the package data into the groups and tools available on this machine."""

from __future__ import annotations

import json
import os
import platform
import subprocess
from dataclasses import dataclass
from pathlib import Path

# For each system package manager, the spec keys it can use, best first
SOURCES = {'brew': ('cask', 'brew', 'mise'), 'port': ('port', 'mise'), 'apt': ('apt', 'script', 'mise')}


@dataclass(frozen=True)
class Tool:
    name: str
    manager: str
    packages: tuple
    app: str = ''
    command: str = ''
    protected: bool = False


@dataclass(frozen=True)
class Group:
    name: str
    description: str
    default: bool
    tools: tuple


def os_release(path: str = '/etc/os-release') -> str:
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return ''
    return dict(line.split('=', 1) for line in lines if '=' in line).get('ID', '').strip('"')


def system_manager(system: str, machine: str, os_id: str, intel_brew: str) -> str:
    """brew on Apple Silicon; on Intel macOS, brew if installed, else port; apt on Ubuntu."""
    if system == 'Darwin':
        return 'brew' if machine == 'arm64' or Path(intel_brew).exists() else 'port'
    if os_id == 'ubuntu':
        return 'apt'
    raise ValueError(f'unsupported system: {system} {os_id}')


def detect_manager(data: dict) -> str:
    return system_manager(platform.system(), platform.machine(), os_release(), data['intelBrew'])


def resolve(name: str, spec: dict, manager: str):
    """The Tool for this package manager, or None if it is not available there."""
    for source in SOURCES[manager]:
        if source in spec:
            value = spec[source]
            return Tool(
                name=name,
                manager=source,
                packages=tuple(value) if isinstance(value, list) else (value,),
                app=spec.get('app', ''),
                command=spec.get('command', ''),
                protected=spec.get('protected', False),
            )
    return None


def build(data: dict, manager: str) -> list:
    groups = []
    for entry in data['groups']:
        resolved = (resolve(name, data['tools'][name], manager) for name in entry['tools'])
        tools = tuple(tool for tool in resolved if tool)
        groups.append(Group(entry['name'], entry['description'], entry.get('default', False), tools))
    return groups


def load_data(source: Path) -> dict:
    """From the on-change script's environment, else by asking chezmoi."""
    text = os.environ.get('DOTFILES_CATALOG')
    if not text:
        text = subprocess.check_output(['chezmoi', f'--source={source}', 'data', '--format=json'], text=True)
    return json.loads(text)
