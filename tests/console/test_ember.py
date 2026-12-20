"""
Test the Ember-Inferno Setup

...
"""

import pytest

from sstcore.console.cli import Ember


def test_default_pick_returns(monkeypatch):
    ran = []

    class App(Ember):
        def pick(self):
            ran.append("pick")

    monkeypatch.setattr(App.spec, "default", "pick")
    App._fire_default_commands()
    assert ran == ["pick"]


def test_unknown_default_raises():
    class App(Ember):
        pass

    App.spec.default = "nope"  # ty:ignore or evolve a spec with that default
    with pytest.raises(RuntimeError, match="Unknown"):
        App._fire_default_commands()


def test_build_ember_repr_does_not_recurse():
    class App(Ember):
        pass

    inst = App._build_ember()()
    assert type(inst).__name__ in repr(inst)


def test_fire_command_invokes_task_not_mount(monkeypatch):
    ran = []

    def task2():
        ran.append("task2")

    Ember(task2).fire(["task2"])
    assert ran == ["task2"]


def test_fire_all_does_not_mount_string():
    calls = []

    def task2():
        calls.append("task2")

    Ember(task2).fire(["all"])
    assert calls == ["task2"]


def test_prepare_rejects_cli_token():
    with pytest.raises(TypeError):
        Ember.prepare("task2")  # ty:ignore FIX:
