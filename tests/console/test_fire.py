"""
Test the Ember-Inferno Setup

...
"""

from typing import Unpack

from sstcore.console.cli import Ember
from sstcore.console.cli._fire._fire import FireTypes


def test_ember_cli():
    class TestCLI(Ember):
        def task1(self):
            return 1

        def task2(self, **_tkw: Unpack[FireTypes.CliInput]):
            return 2  # the demo

        def task3(self):
            return 3

    cli = TestCLI()
    assert len(cli) >= 2
    assert "task2" in TestCLI
    # Test repr does not recurse, pick/all/safe run without error, etc.
    # Mock fire.selector if needed.
