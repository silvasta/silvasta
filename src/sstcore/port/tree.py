"""
Define the Shape of Nodes and Edges

- preferably without too much cycles

                                    DependencyLevel.sstcore.port[0]
"""

__all__: list[str] = [
    "SimpleTree",
    "PathTree",
    "AsTree",
    "AstKind",
    "CsTree",
]


from collections.abc import Sequence
from enum import StrEnum, auto
from typing import Any, Protocol


class SimpleTree(Protocol):
    """Build Tree with with 0..N SubTrees each with own SubTrees"""

    # TASK: complete review!

    @property
    def name(self) -> str:
        """Name? TODO"""

    @property
    def id(self) -> str | None:
        """Identifier? TODO"""

    @property
    def branches(self) -> Sequence[SimpleTree]:
        """Child Nodes"""

    @property
    def display_label(self) -> str:
        """Show public representation e.g. in Selector or Visualization"""

    @property
    def identifier(self) -> Any:
        """Provide value that allows identification (No test for uniqueness here!)"""


class PathTree(SimpleTree, Protocol):
    """Protocol for path-based tree nodes."""

    @property
    def path(self) -> Any:
        """The full path of the current Node"""


class AsTree(SimpleTree, Protocol):  # TASK:
    """Abstract Syntax Tree"""


class CsTree(SimpleTree, Protocol):  # TASK:
    """Concrete Syntax Tree"""


class AstKind(StrEnum):
    """Abstract Syntax Tree Kind"""

    MODULE = auto()
    CLASS = auto()
    DEF = auto()
    ASYNC_DEF = auto()
    ASSIGN = auto()  # optional module-level


class _ScanModeG45(StrEnum):
    Zero = auto()
    API = auto()


class _ApiStyle(StrEnum):
    COMPACT = auto()
    STUB = auto()
