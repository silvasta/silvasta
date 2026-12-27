"""
Most basic parts

- Keep Attr Definition
- Assign general methods and dunders

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:0]
"""

from enum import StrEnum

__all__: list[str] = [
    "get_named_value_item",
    "merge_into_mapping",
    "merge_into_sequence",
    "extract_vars",
    "extract_slots",
    "VarsView",
    "SlotView",
]

import typing as _typing
from types import NotImplementedType
from typing import Any, Self, overload

from ..._types import _T
from .._frozen import frozendict
from ..flow import SlotWalker

type VarsView = _typing.Literal["live", "dict", "frozen"]

# IDEA: push down do SlotWalker?
type SlotView = _typing.Literal["dict", "frozen"]


# IDEA: StrEnum for VarsView/SlotView, maybe paired with Literal (for signature typing as str)
class CaptureView(StrEnum):  # RENAME: something shorter
    @classmethod
    def parse(
        cls,
        view: str,  # subclasses use like Self|XxxView(Literal)
    ) -> Self:
        """Raise clear Error on Fail"""
        raise NotImplementedError(view)

    def apply(self, map: _T.Map) -> _T.Map:  # IDEA: overload per member?
        """Transform Any-Map to Self-Map, e.g. match like in extract_vars below"""
        raise NotImplementedError(map)

    def extract(self, target: object, /) -> _T.Map:
        """Extract ... from Target and Apply MapView"""
        _map = self._extract(target)
        return self.apply(_map)

    @staticmethod
    def _extract(target: object, /) -> _T.Map:
        """Mount extract_vars/slots (depending on subclass) directly here?"""
        raise NotImplementedError(target)

    @classmethod
    def snap(cls, target: object, /, *, view: str) -> _T.Map:
        """One shot execution without any intermedate View available"""
        _view = cls.parse(view)
        return _view.extract(target)


# MOVE: to _mixins?
def extract_vars(target: object, /, *, view: VarsView = "dict") -> _T.StrMap:
    """Safely extract __dict__ from target (empty mapping for pure-slot objects)."""
    raw: dict[str, Any] = getattr(target, "__dict__", {})
    match view:
        case "live":
            return raw
        case "dict":
            return dict(raw)
        case "frozen":
            return frozendict(raw)


# MOVE: to _mixins?
def extract_slots(target: object, /, *, view: SlotView = "dict") -> _T.StrMap:
    """Extract initialized __slots__ as a mapping, skipping unset (VOID) slots."""
    data: dict[str, Any] = {
        name: val  # FIX: SlotWalker already collects! how to use this??
        for name, val in SlotWalker(target).items()
    }
    return frozendict(data) if view == "frozen" else data


#  LINE: -- Operations to Mount -- -- - -- -- - -- -- - -- -- - -- -- - -- --


# MOVE: to _var?
def get_named_value_item[T](self, key: str | int) -> T | str:
    """Hardcore Encode Default Behaviour plus Var()[name]=value access"""
    if _typing.TYPE_CHECKING:
        key: Any = key
    match key:
        case int() as index if index == 0:
            return self.name
        case int() as index if index == 1:
            return self.value
        case int() as index:
            raise IndexError(f"{self} got {index=} but needs [0, 1]")
        case str() if key != (name := self.name):
            raise KeyError(f"{self} got {key=} but needs {name=}")
        case str():
            return self.value
        case _:
            raise TypeError(f"{self}: Unknown {type(key)}[{key=}]")


# MOVE: to _kwargs?
@overload
def merge_into_mapping[K, V](
    target: dict[K, V], extra: _T.Map, /
) -> dict[K | Any, V | Any]: ...
@overload
def merge_into_mapping[M: _T.Map](
    target: M, extra: _T.Map, /
) -> M | NotImplementedType: ...
def merge_into_mapping(target: _T.Map, extra: _T.Map, /) -> Any:
    """Apply {Target | Extra} to type of target with overwrites from extra"""

    if (cls := type(target)) is dict:
        return {**target, **extra}

    _payload = extra if type(extra) is dict else dict(extra)

    if (lhs_or := getattr(cls, "__or__", None)) is not None:
        _result = lhs_or(target, _payload)
        if _result is not NotImplemented and type(_result) is cls:
            return _result
    try:
        return cls({**target, **extra})  # ty:ignore
    except TypeError:
        return NotImplemented


# MOVE: to _args?
@overload
def merge_into_sequence[T](
    target: tuple[T, ...], extra: _T.Seq, /
) -> tuple[T | Any, ...]: ...
@overload
def merge_into_sequence[T](
    target: list[T], extra: _T.Seq, /
) -> list[T | Any]: ...
@overload
def merge_into_sequence[Seq: _T.Seq](
    target: Seq, extra: _T.Seq, /
) -> Seq | NotImplementedType: ...
def merge_into_sequence(target: _T.Seq, extra: _T.Seq, /) -> Any:
    """Apply [Target + Extra] to type of target with overwrites from extra"""

    if (cls := type(target)) is tuple:
        return (*target, *extra)
    if cls is list:
        return [*target, *extra]
    if issubclass(cls, (str, bytes, bytearray)):
        return NotImplemented

    if (lhs_add := getattr(cls, "__add__", None)) is not None:
        try:
            _payload = cls(extra)  # ty:ignore
        except TypeError:
            _payload = extra
        _result = lhs_add(target, _payload)
        if _result is not NotImplemented and type(_result) is cls:
            return _result

    try:
        return cls((*target, *extra))  # ty:ignore
    except TypeError:
        return NotImplemented
