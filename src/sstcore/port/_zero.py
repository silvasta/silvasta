"""
Support multiple Topics from DependencyLevel Zero

                                  DependencyLevel.sstcore.port[0:0]
"""

__all__: list[str] = [
    "is_private",
    "is_dunder",
    "is_definition",
    "is_module",
    "portlink1",
]

import inspect
from collections.abc import Callable
from types import ModuleType
from typing import Any, TypeIs


def is_private(attr: str, /) -> bool:
    return attr.startswith("_")


def is_dunder(attr: str, /) -> bool:
    return len(attr) > 4 and attr.startswith("__") and attr.endswith("__")


def is_definition(target: Any, /) -> bool:
    # TODO: explain __doc__
    # TODO: add to  reflect._check
    return any(
        (
            inspect.isclass(target),
            inspect.isfunction(target),
            inspect.ismethod(target),
            inspect.isbuiltin(target),
        )
    )


def is_module(target: Any, /) -> TypeIs[ModuleType]:
    # TODO: add to  reflect._check
    return inspect.ismodule(target)


def portlink1[C, P](_protocol: type[P], /) -> Callable[[type[C & P]], type[C]]:  # ty:ignore
    """Anchor an Implementation to its Protocol - How everything began..."""

    def wrapper(cls: type[C & P]) -> type[C]:  # ty:ignore (experimental-syntax)
        """Accept class C iff C implements P and return C unchanged"""

        return cls

    return wrapper
