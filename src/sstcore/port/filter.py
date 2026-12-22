"""
Define the Shape of the Filters

- FilterSpec: Input Space and Data Definition
- Filter: Core Logic

- PathFiltering: Path specification
- ProjectFiltering: Programming Project specification

                                  DependencyLevel.sstcore.port[0:3]
"""

__all__: list[str] = [
    "FilterSpec",
    "Filter",
    #
    "KeyWords",
    "KeyWord",
    #
    "PathFiltering",
    "ProjectFiltering",
    "FilterArgs",
]

from collections.abc import Iterable, Set
from enum import IntEnum, auto
from pathlib import Path
from typing import Protocol, Self, overload

from .raising import FailedHackError  # 3


class FilterSpec[SetType](Protocol):
    """Define the internal data of the Filter"""

    exclude: set[SetType]
    require_all: set[SetType]
    require_any: set[SetType]

    allow_hidden_files: bool  # NOTE: so far used in ProjectFilter
    return_opposite: bool

    @classmethod
    def clone(cls, args: FilterSpec[SetType]) -> Self:
        """Build derived class from data containing base"""

    def merge(self, args: Self) -> Self:
        """Update internal Sets with incoming Sets"""

    def subtract(self, args: Self) -> Self:
        """Remove incoming Sets from internal Sets"""


class Filter[SetType, TargetType](FilterSpec, Protocol):
    """Define the matching Rules and how to Call it"""

    def fulfills_exclude(self, target_set: set[SetType]) -> bool:
        """Condition 1: Must NOT have any excluded keywords"""

    def fulfills_require_all(self, target_set: set[SetType]) -> bool:
        """Condition 2: Must have ALL required keywords"""

    def fulfills_require_any(self, target_set: set[SetType]) -> bool:
        """Condition 3: Must have AT LEAST ONE required_any keyword"""

    def fulfills_trio(self, target_set: set[SetType]) -> bool:
        """Check if all 3 conditions are fulfilled (default)"""

    def _fulfill(self, target: TargetType) -> bool:
        """Run validation logic -> override for custom behaviour"""

    @overload
    def __call__(self, target: TargetType) -> bool: ...
    @overload
    def __call__(self, target: list[TargetType]) -> list[TargetType]: ...
    @overload
    def __call__(self, target: set[TargetType]) -> set[TargetType]: ...
    @overload
    def __call__(
        self, target: Iterable[TargetType]
    ) -> Iterable[TargetType]: ...
    def __call__(
        self, target: TargetType | list[TargetType]
    ) -> bool | list[TargetType]:
        """Check single item (bool) or filter multiple items from list"""


type KeyWords = list[str] | set[str]
type KeyWord = list[str] | set[str] | str
# LATER: generalize for FilterSet, str->hashable, with parameter


class PathFiltering(Filter[str, Path], Protocol):
    """Filter decomposed Paths: parents, name, stem, suffix..."""

    def _fulfill(self, target: Path) -> bool:  # CHECK: needed?
        """Decide on Path"""


class ProjectFiltering(PathFiltering, Protocol):
    """Filter Project by Dir and File Paths"""

    def _fulfill(self, target: Path) -> bool:
        """Decide on Path"""


class FilterArgs(IntEnum):  # CHECK: EnumOption?
    """Select Presets for Path- and Project Filter"""

    # LATER: FilterBox: provide -> PathFilter,FileFilter...

    PROJECT = auto()
    PYTHON = auto()
    RUST = auto()
    CPP = auto()
    LATEX = auto()
    CONFIG = auto()
    DOCS = auto()
    NONE = auto()
    ALL = auto()

    def build(
        self,
        *,
        include: KeyWords | None = None,
        exclude: KeyWords | None = None,
        require_all: KeyWords | None = None,
        unexclude: KeyWords | None = None,
        allow_hidden: bool = False,
        invert: bool = False,
    ) -> FilterSpec[str]:
        """Create Filter from selected preset and additional (cli) inputs"""
        _ = (include, exclude, require_all, unexclude, allow_hidden, invert)
        raise FailedHackError("Import sstcore.util.filter to attach args")

    @property
    def label(self):
        """TODO __str__??"""
        return self.name.capitalize()


class NameGate(Protocol):
    """Exclude wins, include overrides kind, else visibility bitmask"""

    include: Set[str]
    exclude: Set[str]

    def __call__(self, name: str, /) -> bool: ...
