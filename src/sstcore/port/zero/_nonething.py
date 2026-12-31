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
from inspect import Parameter
from typing import Any

if sys.version_info >= (3, 15):
    from builtins import sentinel
else:
    from typing_extensions import sentinel


type May[SomeT = Any] = SomeT | None
type MayBe[SomeT = Any] = SomeT | VOID

_VOID = sentinel("VOID")  # import _VOID to _avoid public module cluttering


def unvoid[T](target: T | VOID, default: T, /) -> T:
    """Resolve VOID to typed concrete fallback"""
    return default if target is VOID else target


VOID: _VOID = _VOID  # just show type(VOID) == VOID

EMPTY: Any = Parameter.empty  # WARN: is Any fine for narrowing?


class _GhostBaseEradicator:
    """Create class dummy that gets filtered out at composition"""

    def __mro_entries__(self, _bases: tuple) -> tuple:
        """The Trick: Empty tuple in __mro_entries__ eradicates the Ghost"""
        return ()

    def __getitem__(self, *_, **__):
        """Swallow Type Parametrization"""
        return self


Ghost = _GhostBaseEradicator()


class ViewSentinel:
    """Imitate ViewMixin to replace None in View selection pipeline"""

    def __cli__(self):
        raise NotImplementedError

    def __log__(self):
        raise NotImplementedError

    def __rich__(self):
        raise NotImplementedError
