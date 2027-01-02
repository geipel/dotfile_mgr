"""Per-machine memory of what was chosen."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


def default_path() -> Path:
    base = os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config'
    return Path(base) / 'dotinstall' / 'state.json'


@dataclass
class State:
    choices: dict = field(default_factory=dict)  # tool name -> wanted

    @classmethod
    def load(cls, path: Path) -> State:
        if not path.exists():
            return cls()
        data = json.loads(path.read_text())
        return cls(data.get('choices', {}))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {'choices': self.choices}
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')
        temp.replace(path)
