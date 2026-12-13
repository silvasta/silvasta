"""
Launch TuiSelector for predefined setups

-
"""
# LATER:
# TASK: Collect TuiSelector applications with reusable Pattern
# - check collections from sachmis, flux, robol or others

__all__: list[str] = [
    "single_linear",
    "multi_linear",
    "single_items",
    "multi_items",
]

from typing import Unpack as _U  # noqa:N814

from ...error import TuiSelectorError
from ._list import ListSelectorApp, SelectorItems, _FormatterInput


class SelectorInput(_FormatterInput, closed=True):
    """Define the Kwargs for the selectors"""


def single_linear[T](items: SelectorItems[T], /, **tkw: _U[SelectorInput]) -> T:
    """Select one element from any Iterable or Mapping."""

    tui: ListSelectorApp[T] = ListSelectorApp(items, multi_select=False, **tkw)
    if selected := tui.run():
        return selected[0]

    raise TuiSelectorError  # LATER: custom message


def multi_linear[T](
    items: SelectorItems[T], /, **tkw: _U[SelectorInput]
) -> list[T]:
    """Select multiple elements from any Iterable or Mapping"""

    tui: ListSelectorApp[T] = ListSelectorApp(items, multi_select=True, **tkw)
    if selected := tui.run():
        return selected

    raise TuiSelectorError  # LATER: custom message


def single_items[T](*items: T, **tkw: _U[SelectorInput]) -> T:
    """Select one element from item passed as positional arguments"""
    return single_linear(items, **tkw)


def multi_items[T](*items: T, **tkw: _U[SelectorInput]) -> list[T]:
    """Select multiple elements passed as positional arguments"""
    return multi_linear(items, **tkw)
