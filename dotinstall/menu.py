"""The text menu. Input and output are injected so it can be tested."""

from __future__ import annotations

from dotinstall import plan

HELP = 'number = change action   s NUMBER = show group   a = apply   q = quit'
DETAIL_HELP = 'number = change action   b = back'


def cycle(current: str, choices: list) -> str:
    return choices[(choices.index(current) + 1) % len(choices)] if current in choices else choices[0]


def summary(group, actions: dict) -> str:
    """One word if the whole group agrees, else what will change."""
    names = [tool.name for tool in group.tools]
    counts = [f'{a} {sum(actions[n] == a for n in names)}' for a in (plan.INSTALL, plan.UNINSTALL)]
    busy = [text for text in counts if not text.endswith(' 0')]
    if busy:
        return ', '.join(busy)
    return 'keep' if any(actions[n] == plan.KEEP for n in names) else 'skip'


def pick(text: str, items: list):
    return items[int(text) - 1] if text.isdigit() and 0 < int(text) <= len(items) else None


class Menu:
    def __init__(self, groups: list, present: set, actions: dict, read=input, write=print):
        self.groups = [group for group in groups if group.tools]
        self.present, self.actions = present, actions
        self.read, self.write = read, write

    def show_groups(self) -> None:
        self.write(f'\n   {"Group":<10}{"Installed":<11}Action')
        for number, group in enumerate(self.groups, 1):
            have = sum(tool.name in self.present for tool in group.tools)
            count = f'{have} of {len(group.tools)}'
            self.write(f'{number:<3}{group.name:<10}{count:<11}{summary(group, self.actions)}')
        self.write(HELP)

    def show_tools(self, group) -> None:
        self.write(f'\n{group.name}: {group.description}')
        for number, tool in enumerate(group.tools, 1):
            status = 'installed' if tool.name in self.present else 'missing'
            self.write(f'{number:<3}{tool.name:<16}{status:<11}{self.actions[tool.name]:<10}({tool.manager})')
        self.write(DETAIL_HELP)

    def detail(self, group) -> None:
        while True:
            self.show_tools(group)
            answer = self.read('> ').strip()
            if answer == 'b':
                return
            tool = pick(answer, group.tools)
            if tool:
                choices = plan.options(tool, tool.name in self.present)
                self.actions[tool.name] = cycle(self.actions[tool.name], choices)

    def cycle_group(self, group) -> None:
        choices = plan.group_options(group, self.present)
        current = next((a for a in (plan.UNINSTALL, plan.INSTALL) if self.has(group, a)), plan.KEEP)
        plan.set_group(self.actions, group, cycle(current, choices), self.present)

    def has(self, group, action: str) -> bool:
        return any(self.actions[tool.name] == action for tool in group.tools)

    def handle(self, answer: str) -> None:
        words = answer.split()
        group = pick(words[-1], self.groups) if words else None
        if group and words[0] == 's':
            self.detail(group)
        elif group and len(words) == 1:
            self.cycle_group(group)

    def run(self):
        """The chosen actions, or None if the user quit."""
        while True:
            self.show_groups()
            answer = self.read('> ').strip()
            if answer in ('a', 'q'):
                return self.actions if answer == 'a' else None
            self.handle(answer)
