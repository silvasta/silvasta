"""
Reference the Implementations back to their Definitions in the port

- Link and Sync docstrings at import time
  - Use docstring from sstcore.port as Single-Source-of-Truth (SSoT)
  - Append optional local docstring with implementation details

- Provide simple IDE navigation hook like in nvim: 'gd'

- Trigger static type checker warning on implementation mismatch

                                  DependencyLevel.sstcore.port[0:4]
"""

from . import _control, _data, _define, _operate
from ._control import *
from ._data import *
from ._define import *
from ._operate import *

__all__: list[str] = [
    "PortLinking",
    "PortLink",
    "portlink",
    "tap",
    *_operate.__all__,
    *_control.__all__,
    *_define.__all__,
    *_data.__all__,
]

import typing as _typing

from ..empty import MayNot as _MayNot
from ._assemble import _PortLink


class PortLinking(_typing.Protocol):
    """Anchor an Implementation to its Protocol"""

    @property
    def tap(self) -> _control.Tap:
        """Debug Engine: hold as well mutable Link Configuration"""

    @property
    def registry(self) -> _data.LinkRegistry:
        """Store the decorated Classes in a WeakRef Table"""

    @property
    def config(self) -> _control.LinkConfig:
        """Always read the active frozen LinkConfig directly from Tap."""

    def __call__[C, P](self, protocol: type[P], /) -> _define.PortLinker[C, P]:
        """Merge docstrings and enforce static type check"""

    def docmerge(self, cls: type, protocol: type):
        """Apply the Protocol Docs to Cls for both MRO pipelines"""

    def show(self):
        """Display Registry Overview if active Printer in Tap"""

    def evolve(
        self,
        **changes: _typing.Unpack[_define.LinkInputs.Config],  # TODO: shorten
    ) -> _typing.Self:
        """Spawn new PortLink with isolated derived Tap"""

    @classmethod
    def boot(
        cls,
        *,
        tap: _MayNot[_control.Tap],
        registry: _MayNot[_data.LinkRegistry],
    ) -> _typing.Self:
        """Launch with defaults or overwrites"""

    # def test(self): ... # NOTE: uncomment to see warning on line: @_portlink(PortLinking)


@_PortLink.boot()(PortLinking)
class PortLink(_PortLink):
    """Expose the Final Class (including being portlinked)"""


portlink: PortLink = PortLink.boot()  # TARGET: the main object

tap: _control.Tap = portlink.tap  # TARGET: debug probe and mutable config
