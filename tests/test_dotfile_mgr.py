import pytest

import dotfile_mgr as mgr


class FakeRunner(mgr.Runner):
    def __init__(self, fail_on=None):
        super().__init__()
        self.calls, self.fail_on = [], fail_on

    def run(self, cmd, check=True):
        self.calls.append(cmd)
        if self.fail_on and self.fail_on in cmd[-1]:
            raise mgr.MgrError("boom")
        return 0

    def start(self, cmd):
        self.calls.append(cmd)

    def require(self, program):
        pass


def platform_is(monkeypatch, system, machine):
    monkeypatch.setattr(mgr.platform, "system", lambda: system)
    monkeypatch.setattr(mgr.platform, "machine", lambda: machine)


@pytest.mark.parametrize(
    "target,setup", [("lint", "setup_lint"), ("lint_toml", "setup_lint"), ("test_full", "setup_apply")]
)
def test_setup_target(target, setup):
    assert mgr.setup_target(target) == setup


def test_docker_mounts_repo_read_only():
    runner = FakeRunner()
    mgr.docker(runner, "lint", "img", "zsh")
    cmd = runner.calls[0]
    assert f"{mgr.REPO}:/repo:ro" in cmd and "-it" not in cmd
    assert cmd[-3:] == ["lint", "setup_lint", "zsh"]


def test_docker_shell_gets_a_tty():
    runner = FakeRunner()
    mgr.docker(runner, "shell", "img", "bash")
    assert "-it" in runner.calls[0]


@pytest.mark.parametrize("system,machine", [("Linux", "x86_64"), ("Linux", "aarch64"), ("Darwin", "x86_64")])
def test_tart_requires_apple_silicon(monkeypatch, capsys, system, machine):
    platform_is(monkeypatch, system, machine)
    assert mgr.main(["tart", "lint"]) == 1
    assert "only supported on Apple Silicon" in capsys.readouterr().err


@pytest.mark.parametrize("fail_on", [None, "make -C"])
def test_tart_always_deletes_vm(monkeypatch, fail_on):
    platform_is(monkeypatch, "Darwin", "arm64")
    runner = FakeRunner(fail_on)
    if fail_on:
        with pytest.raises(mgr.MgrError):
            mgr.tart(runner, "lint", "img", "zsh")
    else:
        mgr.tart(runner, "lint", "img", "zsh")
    assert runner.calls[-1][:2] == ["tart", "delete"]


def test_dry_run(capsys):
    assert mgr.main(["docker", "lint", "--dry-run"]) == 0
    assert capsys.readouterr().out.startswith("+ docker run")


def test_rejects_shell_injection():
    with pytest.raises(SystemExit):
        mgr.main(["docker", "lint; rm -rf /"])


def test_runner_reports_failure():
    with pytest.raises(mgr.MgrError):
        mgr.Runner().run(["false"])


def test_runner_reports_missing_program():
    with pytest.raises(mgr.MgrError):
        mgr.Runner().require("no-such-program-xyz")


def test_tart_shell_provisions_then_opens_shell(monkeypatch):
    platform_is(monkeypatch, "Darwin", "arm64")
    runner = FakeRunner()
    mgr.tart(runner, "shell", "img", "bash")
    assert any("apply_full" in cmd[-1] for cmd in runner.calls)
    assert any(cmd[-2:] == ["/bin/bash", "-l"] for cmd in runner.calls)


def test_wait_for_vm_times_out(monkeypatch):
    runner = FakeRunner()
    monkeypatch.setattr(runner, "run", lambda cmd, check=True: 1)
    monkeypatch.setattr(mgr.time, "sleep", lambda seconds: None)
    with pytest.raises(mgr.MgrError, match="timed out"):
        mgr.wait_for_vm(runner, "vm", timeout=0)


def test_dry_run_start_launches_nothing(capsys):
    assert mgr.Runner(dry_run=True).start(["tart", "run", "vm"]) is None
    assert capsys.readouterr().out == "+ tart run vm\n"


def test_ctrl_c_exit_code(monkeypatch):
    def interrupt(*args):
        raise KeyboardInterrupt

    monkeypatch.setitem(mgr.BACKENDS, "docker", (interrupt, "img"))
    assert mgr.main(["docker", "lint"]) == 130
