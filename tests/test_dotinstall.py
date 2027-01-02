"""The installer, with every external command faked."""

from __future__ import annotations

import json

import pytest

from dotinstall import __main__ as cli
from dotinstall import backends, catalog, plan
from dotinstall.backends import base
from dotinstall.menu import Menu
from dotinstall.runner import CommandError, Runner
from dotinstall.state import State

DATA = {
    'intelBrew': '/nonexistent/brew',
    'groups': [
        {'name': 'core', 'description': 'basics', 'default': True, 'tools': ['git', 'fzf', 'mise']},
        {'name': 'dev', 'description': 'dev', 'tools': ['tmux', 'ty', 'desk']},
    ],
    'tools': {
        'git': {'apt': 'git', 'protected': True},
        'fzf': {'apt': 'fzf', 'brew': 'fzf', 'port': 'fzf'},
        'mise': {'script': 'mise', 'brew': 'mise', 'protected': True},
        'tmux': {'apt': 'tmux'},
        'ty': {'mise': 'ty'},
        'desk': {'cask': 'desk', 'app': 'No Such.app'},
    },
}

# What each package manager's query prints when fzf is installed
INSTALLED_FZF = (('dpkg-query', 'installed fzf\n'), ('--formula', 'fzf\n'), ('installed', 'fzf @1 (active)\n'))


class FakeRunner(Runner):
    def __init__(self, fail=None, outputs=None, tty=False):
        super().__init__()
        self.calls, self.fail, self.outputs, self.tty = [], fail, outputs or {}, tty

    def run(self, cmd):
        self.calls.append(' '.join(cmd))
        if self.fail and self.fail in cmd:
            raise CommandError('boom')

    def sudo(self, cmd):
        self.run(cmd)

    def output(self, cmd):
        return next((text for key, text in self.outputs.items() if key in cmd), '')

    def interactive(self):
        return self.tty


def parts(manager='apt', **kwargs):
    runner = FakeRunner(**kwargs)
    groups = catalog.build(DATA, manager)
    return runner, groups, backends.create(manager, runner, DATA['intelBrew'], 'arm64')


@pytest.mark.parametrize(
    'system,machine,os_id,brew,expected',
    [
        ('Darwin', 'arm64', '', '/nonexistent', 'brew'),
        ('Darwin', 'x86_64', '', '/', 'brew'),
        ('Darwin', 'x86_64', '', '/nonexistent', 'port'),
        ('Linux', 'x86_64', 'ubuntu', '/', 'apt'),
    ],
)
def test_system_manager(system, machine, os_id, brew, expected):
    assert catalog.system_manager(system, machine, os_id, brew) == expected


def test_unsupported_system():
    with pytest.raises(ValueError):
        catalog.system_manager('Linux', 'x86_64', 'fedora', '/')


def test_tools_without_a_source_are_not_offered():
    names = set(plan.all_tools(catalog.build(DATA, 'port')))
    assert names == {'fzf', 'ty'}


def test_load_data_from_environment(monkeypatch):
    monkeypatch.setenv('DOTFILES_CATALOG', json.dumps(DATA))
    assert catalog.load_data(cli.REPO) == DATA


def test_os_release(tmp_path):
    path = tmp_path / 'os-release'
    path.write_text('NAME="Ubuntu"\nID=ubuntu\n')
    assert catalog.os_release(str(path)) == 'ubuntu'
    assert catalog.os_release(str(tmp_path / 'none')) == ''


def test_defaults_select_default_groups_and_saved_choices():
    _, groups, _ = parts()
    actions = plan.defaults(groups, {'git'}, State(choices={'tmux': True, 'fzf': False}))
    assert actions == {'git': 'keep', 'fzf': 'skip', 'mise': 'install', 'tmux': 'install', 'ty': 'skip'}


def test_anything_but_protected_tools_can_be_removed():
    _, groups, _ = parts()
    tools = plan.all_tools(groups)
    assert plan.options(tools['git'], True) == ['keep']
    assert plan.options(tools['fzf'], True) == ['keep', 'uninstall']


def test_execute_installs_system_packages_before_mise_tools():
    runner, groups, managers = parts()
    assert plan.execute(groups, {'ty': 'install', 'tmux': 'install'}, managers) == []
    assert runner.calls[0] == 'apt-get update'
    assert 'install -y tmux' in runner.calls[1] and 'ty@latest' in runner.calls[2]


def test_one_failure_does_not_stop_the_rest():
    runner, groups, managers = parts(fail='tmux')
    failures = plan.execute(groups, {'tmux': 'install', 'fzf': 'install'}, managers)
    assert failures == ['tmux: boom'] and 'install -y fzf' in runner.calls[-1]


def test_casks_prepare_homebrew_first():
    runner, groups, managers = parts('brew')
    plan.execute(groups, {'desk': 'install'}, managers)
    assert 'install.sh' in runner.calls[0] or runner.calls[0].endswith('brew update')
    assert runner.calls[-1].endswith('install --cask desk')


@pytest.mark.parametrize(
    'manager,name,outputs',
    [
        ('apt', 'fzf', {'dpkg-query': 'installed fzf\nconfig-files tmux\n'}),
        ('brew', 'fzf', {'--formula': 'fzf\n'}),
        ('port', 'fzf', {'installed': '  fzf @1.0 (active)\n'}),
        ('apt', 'ty', {'ls': '{"ty": []}'}),
    ],
)
def test_backends_detect_installed(manager, name, outputs):
    _, groups, managers = parts(manager, outputs=outputs)
    tool = plan.all_tools(groups)[name]
    assert managers[tool.manager].present(tool)


@pytest.mark.parametrize('manager', ['apt', 'brew', 'port'])
def test_upgrade_and_uninstall(manager):
    runner, groups, managers = parts(manager)
    assert cli.upgrade(managers) == 0
    tool = plan.all_tools(groups)['fzf']
    runner.outputs = {key: text for key, text in INSTALLED_FZF}
    plan.execute(groups, {'fzf': 'uninstall'}, managers)
    assert tool.packages[0] in runner.calls[-1]


def test_port_selects_python_after_installing_it():
    runner = FakeRunner()
    tool = catalog.resolve('python', {'port': 'python314'}, 'port')
    backends.create('port', runner, '', 'x86_64')['port'].install(tool)
    assert runner.calls[-1].endswith('select --set python3 python314')


def test_finds_programs_that_are_not_on_path(monkeypatch, tmp_path):
    program = tmp_path / '.local' / 'bin' / 'only-here'
    program.parent.mkdir(parents=True)
    program.write_text('#!/bin/sh\n')
    program.chmod(0o755)
    monkeypatch.setenv('HOME', str(tmp_path))
    assert base.find_program('only-here') == str(program)


def test_hand_installed_app_is_adopted_before_uninstall():
    runner, groups, managers = parts('brew')
    assert plan.execute(groups, {'desk': 'uninstall'}, managers) == []
    assert runner.calls[-2].endswith('install --cask --adopt desk')
    assert runner.calls[-1].endswith('uninstall --cask desk')


def test_hand_installed_command_is_reported():
    runner, groups, managers = parts()
    failures = plan.execute(groups, {'fzf': 'uninstall'}, managers)
    assert 'remove it by hand' in failures[0] and runner.calls == []


def test_default_group_can_be_unselected():
    _, groups, _ = parts()
    data = {**DATA, 'groups': [{**entry, 'default': True} for entry in DATA['groups']]}
    groups = catalog.build(data, 'apt')
    state = State()
    actions = plan.defaults(groups, set(), state)
    assert actions['tmux'] == 'install'
    plan.set_group(actions, groups[1], 'keep', set())
    plan.remember(actions, state)
    assert plan.defaults(groups, set(), state)['tmux'] == 'skip'


def run_menu(answers, present=(), state=None):
    _, groups, _ = parts()
    state = state or State()
    actions = plan.defaults(groups, set(present), state)
    replies, shown = iter(answers), []
    menu = Menu(groups, set(present), actions, lambda _: next(replies), shown.append)
    return menu.run(), '\n'.join(shown)


def test_menu_cycles_group_and_tool():
    actions, shown = run_menu(['2', 's 2', '1', 'b', 'a'])
    assert actions['ty'] == 'install' and actions['tmux'] == 'skip'
    assert 'missing' in shown and 'install 2' in shown


def test_menu_offers_uninstall_for_present_tools():
    actions, _ = run_menu(['2', 'a'], {'tmux', 'ty'})
    assert actions == {'git': 'install', 'fzf': 'install', 'mise': 'install', 'tmux': 'uninstall', 'ty': 'uninstall'}


def test_menu_quit_and_bad_input():
    assert run_menu(['', '9', 'x y', 'q'])[0] is None


@pytest.fixture
def machine(monkeypatch, tmp_path):
    monkeypatch.setenv('DOTFILES_CATALOG', json.dumps(DATA))
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    monkeypatch.delenv('DOTFILES_GROUPS', raising=False)
    monkeypatch.setattr(catalog, 'detect_manager', lambda data: 'apt')
    runner = FakeRunner(outputs={'dpkg-query': 'installed git\n'})
    monkeypatch.setattr(cli, 'Runner', lambda dry_run: runner)
    return runner, tmp_path / 'dotinstall' / 'state.json'


def test_install_saves_choices(machine):
    runner, path = machine
    assert cli.main(['--yes']) == 0
    saved = State.load(path)
    assert saved.choices['fzf'] is True and saved.choices['tmux'] is False
    assert not any('tmux' in call for call in runner.calls)


def test_dry_run_saves_nothing(machine):
    assert cli.main(['--yes', '--dry-run']) == 0
    assert not machine[1].exists()


def test_cancel_at_confirmation(machine, monkeypatch):
    runner, path = machine
    runner.tty = True
    replies = iter(['a', 'n'])
    monkeypatch.setattr('builtins.input', lambda _: next(replies))
    monkeypatch.setattr(cli, 'Menu', lambda *args: Menu(*args, read=lambda _: next(replies)))
    assert cli.main([]) == 0
    assert runner.calls == [] and not path.exists()


def test_groups_option_and_errors(machine):
    assert cli.main(['--yes', '--groups', 'dev']) == 0
    assert any('tmux' in call for call in machine[0].calls)
    assert cli.main(['--yes', '--groups', 'nope']) == 1
    assert cli.main(['upgrade']) == 0


def test_failure_sets_exit_code(machine):
    machine[0].fail = 'fzf'
    assert cli.main(['--yes']) == 1


def test_real_runner(capsys):
    Runner(dry_run=True).run(['rm', 'x y'])
    assert "+ rm 'x y'" in capsys.readouterr().out
    assert Runner().output(['no-such-program-xyz']) == ''
    with pytest.raises(CommandError):
        Runner().run(['false'])
