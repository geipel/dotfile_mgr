"""Decide what to do with each tool, and do it."""

from __future__ import annotations

from dotinstall.runner import CommandError

INSTALL, KEEP, SKIP, UNINSTALL = 'install', 'keep', 'skip', 'uninstall'


def all_tools(groups: list) -> dict:
    return {tool.name: tool for group in groups for tool in group.tools}


def options(tool, present: bool) -> list:
    """Anything listed can be removed, except what the system or dotfiles depend on."""
    if not present:
        return [INSTALL, SKIP]
    return [KEEP] if tool.protected else [KEEP, UNINSTALL]


def defaults(groups: list, present: set, state, extra: tuple = ()) -> dict:
    """Saved choices, else the default groups. Never proposes an uninstall."""
    actions = {}
    for group in groups:
        for tool in group.tools:
            wanted = group.name in extra or state.choices.get(tool.name, group.default)
            missing = INSTALL if wanted else SKIP
            actions[tool.name] = KEEP if tool.name in present else missing
    return actions


def group_options(group, present: set) -> list:
    can_remove = any(t.name in present and not t.protected for t in group.tools)
    return [INSTALL, KEEP, UNINSTALL] if can_remove else [INSTALL, KEEP]


def set_group(actions: dict, group, action: str, present: set) -> None:
    """Apply a group action, using the nearest valid one for each tool."""
    for tool in group.tools:
        fallback = KEEP if tool.name in present else SKIP
        actions[tool.name] = action if action in options(tool, tool.name in present) else fallback


def changes(actions: dict) -> list:
    return [(name, action) for name, action in actions.items() if action in (INSTALL, UNINSTALL)]


def remember(actions: dict, state) -> None:
    for name, action in actions.items():
        state.choices[name] = action in (INSTALL, KEEP)


def perform(tool, action: str, backend) -> None:
    if action == INSTALL:
        backend.install(tool)
        return
    if not backend.managed(tool):
        backend.adopt(tool)
    backend.uninstall(tool)


def execute(groups: list, actions: dict, backends: dict) -> list:
    """Carry out the changes, system packages before mise. Returns failure messages."""
    tools = all_tools(groups)
    todo = sorted(changes(actions), key=lambda item: tools[item[0]].manager == 'mise')
    failures = []
    for source in unique_sources(tools, todo):
        failures += attempt(source, backends[source].prepare)
    for name, action in todo:
        backend = backends[tools[name].manager]
        failures += attempt(name, lambda t=tools[name], a=action, b=backend: perform(t, a, b))
    return failures


def unique_sources(tools: dict, todo: list) -> list:
    installs = [tools[name].manager for name, action in todo if action == INSTALL]
    # Casks need Homebrew itself, which the formula backend prepares
    return list(dict.fromkeys('brew' if source == 'cask' else source for source in installs))


def attempt(label: str, step) -> list:
    try:
        step()
    except CommandError as error:
        return [f'{label}: {error}']
    return []
