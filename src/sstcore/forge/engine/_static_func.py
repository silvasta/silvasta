"""
Shape the Blueprint for Toolkits equipped with Static Functions

StaticFuncMeta
  - auto-convert public methods in class body to staticmethod
  - attach customizable views with defaults

"""

__all__: list[str] = [
    "StaticFuncMeta",
    "StaticFuncMetaData",
    "LockedStaticMeta",
]


import inspect
from typing import Any

from ...brick.color.box import Colors
from ...port.link import portlink
from ...port.primitives import LockedClsMeta
from ...port.shape import Meta, MetaData
from .. import labor
from ._meta_view import ClsViewBase, ClsViewData

colors = Colors()


@portlink(MetaData)
class StaticFuncMetaData(ClsViewData):  # IDEAS: - some toolkit config
    """Collect views and ..."""


@portlink(Meta)
class StaticFuncMeta(ClsViewBase, type):
    """Create Blueprint for Static Functorials"""

    def __new__(
        mcls,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, Any],
        data: StaticFuncMetaData,
    ):
        """Attach all methods as staticmethod and load input for dunder data"""

        labor.namespace.update_static_func(namespace)
        return super().__new__(mcls, name, bases, namespace, data=data)

    def __call__(cls, *_, **__) -> Any:
        raise TypeError(f"StaticFunc[{cls}] is Not available as Instance!")

    def toolkit(cls, sort: bool = True) -> list[str]:
        """Provide names of all public staticmethods"""

        names: list[str] = [
            # EXTRACT: candidate for format.reflect
            # Parameter: - public/private
            # - {static|class}method|property, what else?
            name
            for name in dir(cls)
            if not name.startswith("_")
            and isinstance(inspect.getattr_static(cls, name), staticmethod)
        ]
        return sorted(names) if sort else names


class LockedStaticMeta(LockedClsMeta):
    """Locked namespace combining TypeAlias presets and static Option factories."""

    def __new__(
        mcls,
        name: str,
        bases: tuple[type, ...],
        namespace: dict[str, Any],
    ):

        labor.namespace.update_static_func(namespace)
        return super().__new__(mcls, name, bases, namespace)
