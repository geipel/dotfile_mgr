"""Command line: python3 -m dotinstall [install|upgrade] [--dry-run] [--yes] [--groups LIST]."""

from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

from dotinstall import backends, catalog, plan
from dotinstall.menu import Menu
from dotinstall.runner import Runner
from dotinstall.state import State, default_path

REPO = Path(__file__).resolve().parent.parent


def parse_args(argv: list):
    parser = argparse.ArgumentParser(prog='dotinstall', description='Install the tools these dotfiles use.')
    parser.add_argument('command', nargs='?', choices=['install', 'upgrade'], default='install')
    parser.add_argument('--dry-run', action='store_true', help='show commands; change and save nothing')
    parser.add_argument('--yes', action='store_true', help='no menu: apply saved choices')
    parser.add_argument('--groups', default=os.environ.get('DOTFILES_GROUPS', ''), help="comma list, or 'all'")
    parser.add_argument('--source', type=Path, default=REPO, help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def extra_groups(text: str, groups: list) -> tuple:
    names = [group.name for group in groups]
    if text == 'all':
        return tuple(names)
    wanted = tuple(filter(None, text.split(',')))
    unknown = set(wanted) - set(names)
    if unknown:
        raise ValueError(f'unknown group: {", ".join(sorted(unknown))}')
    return wanted


def confirmed(actions: dict) -> bool:
    for name, action in plan.changes(actions):
        print(f'  {action:<10}{name}')
    if not plan.changes(actions):
        print('No changes.')
        return True
    return input('Proceed? [y/N] ').strip().lower() == 'y'


def choose(args, groups: list, present: set, state: State, runner: Runner):
    """Actions from the menu, or without one when there is no terminal. None = cancelled."""
    actions = plan.defaults(groups, present, state, extra_groups(args.groups, groups))
    if args.yes or not runner.interactive():
        return actions
    actions = Menu(groups, present, actions).run()
    return actions if actions is not None and confirmed(actions) else None


def install(args, groups: list, managers: dict, runner: Runner) -> int:
    path = default_path()
    state = State.load(path)
    present = {name for name, tool in plan.all_tools(groups).items() if managers[tool.manager].present(tool)}
    actions = choose(args, groups, present, state, runner)
    if actions is None:
        print('Cancelled; nothing changed.')
        return 0
    plan.remember(actions, state)
    failures = plan.execute(groups, actions, managers)
    if not args.dry_run:
        state.save(path)
    for failure in failures:
        print(f'FAILED {failure}', file=sys.stderr)
    return 1 if failures else 0


def upgrade(managers: dict) -> int:
    failures = []
    for name, backend in managers.items():
        failures += plan.attempt(name, backend.upgrade)
    for failure in failures:
        print(f'FAILED {failure}', file=sys.stderr)
    return 1 if failures else 0


def run(args) -> int:
    runner = Runner(args.dry_run)
    data = catalog.load_data(args.source)
    manager = catalog.detect_manager(data)
    managers = backends.create(manager, runner, data['intelBrew'], platform.machine())
    if args.dry_run:
        print('DRY RUN: nothing will be installed, removed or saved.')
    if args.command == 'upgrade':
        return upgrade(managers)
    return install(args, catalog.build(data, manager), managers, runner)


def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        return run(args)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f'error: {error}', file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print('\nCancelled.')
        return 130


if __name__ == '__main__':
    sys.exit(main())
