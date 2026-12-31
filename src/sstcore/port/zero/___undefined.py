"""
Assemble different Enums or other Container for Nonething Types

...
"""

from dataclasses import MISSING
from enum import Enum, IntFlag, auto
from typing import TYPE_CHECKING as _TYPECHECKING
from typing import Any

from ._nonething import EMPTY, VOID, Ghost


class _UndefinedEnum(Enum):
    NONE = None
    VOID_SST = VOID
    ELLIPSIS = Ellipsis
    EMPTY_INSPECT = EMPTY
    MISSING_DATACLASS = MISSING


class _UndefinedFlag(IntFlag):
    """Guide for none empty void and other Sentinel Types"""

    NONE = auto()
    VOID_SST = auto()
    ELLIPSIS = auto()
    EMPTY_INSPECT = auto()
    MISSING_DATACLASS = auto()

    def realisation(self) -> Any:
        match self:
            case self.NONE:
                return None
            case self.VOID_SST:
                return VOID
            case self.MISSING_DATACLASS:
                return MISSING
            case self.EMPTY_INSPECT:
                return EMPTY
            case self.ELLIPSIS:
                return Ellipsis
        raise LookupError(f"Mysterious Enum Type: {self}")


class _UndefinedWithNarrowing(Enum):
    NONE = auto()
    VOID_SST = auto()
    ELLIPSIS = auto()
    EMPTY_INSPECT = auto()
    MISSING_DATACLASS = auto()

    def realisation(self) -> Any:
        match self:
            case self.NONE:
                return None
            case self.VOID_SST:
                return VOID
            case self.MISSING_DATACLASS:
                return MISSING
            case self.EMPTY_INSPECT:
                return EMPTY
            case self.ELLIPSIS:
                return Ellipsis  # CHECK: why not on IntFLag?
        raise LookupError(f"Mysterious Enum Type: {self}")


if __name__ == "__main__" or _TYPECHECKING and VOID:  # ty:ignore

    def _example_pipeline():  # TODO: more beautiful
        """
        Provide Ghost class imitation that disappears for runtime MRO

        The Idea:
        - show the type checker a full class composition
        - instead (hiddenly) replace the class by the Ghost
        -> enjoy full typing with zero runtime effect

        Current Experience:

        It can help quite well, instead of duck typing with protocols or
        annotations it just does everything desired. Still, the issue
        when the type checker gets scared due to a later on composition...

        It is still a Ghost, nice until it starts to do strange things..

        Recommendation, prepare it as toggle (# with comment) and overall,
        it will save time and it is harmless at runtime, but mocking the
        type checker to hard is not recommended.
        """

        # TASK: show the idea with alternating type(.,.,.) : see ParsedName

        class BaseClass:
            def base_method(self) -> None: ...

        class EarlyMixin:
            def early_method(self) -> None: ...

        if _TYPECHECKING:
            # Show the type checker the desired class hierarchy
            class _EarlyStateMixin(EarlyMixin, BaseClass): ...
        else:
            # Place instead an MRO-empty ghost object there
            _EarlyStateMixin = Ghost  # noqa:N806

        class IntermediateMixin(_EarlyStateMixin):
            def late_method(self) -> None:
                """IDE and type checker still see everything!"""
                self.base_method()
                self.early_method()

        if _TYPECHECKING:
            # Show the type checker the next step
            class _MediumStateMixin(IntermediateMixin, _EarlyStateMixin): ...
        else:
            _MediumStateMixin = Ghost  # noqa:N806

        class LateMixin(_MediumStateMixin):
            def do_work(self) -> None:
                pass

        class FinalWorker(LateMixin, IntermediateMixin, EarlyMixin, BaseClass):
            pass

    def _impossible_type_mock(*classes: type):  # REMOVE:
        """Dynamic MRO unpacking fails... proves why the static Ghost is needed!"""

        if not _TYPECHECKING:
            return Ghost

        class _TypeCheckerGhost(*classes): ...  # ty:ignore

        return _TypeCheckerGhost
