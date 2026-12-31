"""
Nonething interesting to see here...

- Ghost: type check dummy for temporary abc
- ViewSentinel: enum dispatch dummy for views

- VOID: global sentinel created for public use
  - MayBe: VOID as bool(VOID) == True
  - May: None as bool(None) == False
  - May: short for MayBeNot, VOID and None

Sentinel:

Replace None and Any with Type Safe Alternatives
- Avoid Any to erasure the type just for widening the annotation
- Avoid None as imprecise and unpredictable placeholder

Use the VOID Sentinel as Value and as Type!
- number: int | VOID = VOID
- clearly narrows the type afterwards,
  like after isinstance(number,int) == False
  -> number clearly identified as VOID

                           DependencyLevel.sstcore.port.zero[0.0:0]
"""  # TODO: update

__all__: list[str] = [
    "May",
    "VOID",
    "MayBe",
    "unvoid",
    "Ghost",
    "ViewSentinel",
    "sentinel",  # until 3.15 bump in pyproject.toml
]


import sys
from dataclasses import MISSING
from enum import Enum, auto
from inspect import _empty
from typing import TYPE_CHECKING as _TYPECHECKING
from typing import Any

if sys.version_info >= (3, 15):
    from builtins import sentinel
else:
    from typing_extensions import sentinel

type May[SomeT = Any] = SomeT | None
type MayBe[SomeT = Any] = SomeT | VOID

_VOID = sentinel("VOID")  # import _VOID to _avoid public module cluttering

VOID: _VOID = _VOID  # just show type(VOID) == VOID


def unvoid[T](target: T | VOID, default: T, /) -> T:
    """Resolve VOID to typed concrete fallback"""
    return default if target is VOID else target


class _GhostBaseEradicator:
    """Create class dummy that gets filtered out at composition"""

    def __mro_entries__(self, _bases: tuple) -> tuple:
        """The Trick: Empty tuple in __mro_entries__ eradicates the Ghost"""
        return ()

    def __getitem__(self, *_, **__):
        """Swallow Type Parametrization"""
        return self


Ghost = _GhostBaseEradicator()


class _Undefined(Enum):
    """Guide for none empty void and other Sentinel Types"""

    NONE = auto()
    ELLIPSIS = auto()
    VOID_SST = auto()
    MISSING_DATACLASS = auto()
    EMPTY_INSPECT = auto()

    def realisation(self) -> Any:
        match self:
            case self.NONE:
                return None
            case self.VOID_SST:
                return VOID
            case self.MISSING_DATACLASS:
                return MISSING
            case self.EMPTY_INSPECT:
                return _empty
            case self.ELLIPSIS:
                return Ellipsis


class ViewSentinel:
    """Imitate ViewMixin to replace None in View selection pipeline"""

    def __cli__(self):
        raise NotImplementedError

    def __log__(self):
        raise NotImplementedError

    def __rich__(self):
        raise NotImplementedError


# AI_IGNORE: this below is mainly playground, documentation and history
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
