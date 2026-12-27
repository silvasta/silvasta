"""
Govern the Behaviour of tiny helper Mappings

- MapGate: shared base with utils and rules
- LazyMap: delay loading until imports are safe and loader ready
- ActiveMap: grow at any time usually by inserted key and values
- CacheGate: flyweight fetch with hit accounting and a FIFO cap

                     DependencyLevel.sstcore.port.structures[0.3:2]
"""

__all__: list[str] = [
    "MapGate",
    "GateRaiser",
]


from collections.abc import Hashable, Iterator, KeysView, Mapping
from contextlib import contextmanager
from typing import Any

from ..._types import _Stringable
from ...empty import VOID, MayBe
from ...primitives import (
    Args,
    Kwargs,
    RaiserField,
    RaiserMeta,
    RaiserParams,
    Var,
)
from ...primitives.flow import Loader
from ...raising import SstPortError


class MapGate[K: Hashable, V]:
    """Prepare the Structure for the Gating Mappings"""

    def __init__(self, data: Mapping[K, V] | None = None):
        self._data: dict[K, V] = {}
        if data:
            self.absorb(data)

    def __getitem__(self, key: object, /) -> V:
        """Read Value or call Missing and Raise on Fail"""

        lock: K = self.locksmith(key)

        if lock in self._data:
            return self._data[lock]

        recovery: MayBe[V] = self.__missing__(lock)

        if recovery is VOID:
            raise GateRaiser.key_miss(key, self)

        return recovery

    def __missing__(self, _lock: K, /) -> MayBe[V]:
        """Find a solution for an absent Key or return VOID to Raise"""
        return VOID

    def __setitem__(self, key: object, value: Any) -> None:
        """Sanitize Inputs, write Value or handle merge result on duplication"""

        lock: K = self.locksmith(key)
        data: V = self.refine(value)

        if lock not in self._data:
            self._data[lock] = data
            return

        resolved: MayBe[V] = self.__merging__(lock, data)

        if resolved is not VOID:
            self._data[lock] = resolved

    def __merging__(self, _lock: K, data: MayBe[V] = VOID, /) -> MayBe[V]:
        """Find a solution for a duplicated Key or return VOID to Ignore"""
        return data

    def __delitem__(self, key: Any) -> None:
        lock: K = self.locksmith(key)
        if lock not in self._data:
            raise GateRaiser.key_miss(key, self)
        del self._data[lock]

    def __contains__(self, key: Any) -> bool:
        """Is the processed Key in Data?"""
        with self.safe():
            if self.locksmith(key) in self._data:
                return True  # type check mock
        return False

    def locksmith(self, key: Any) -> K:
        """Prepare the incoming Key"""
        return key

    def refine(self, value: Any) -> V:
        """Prepare the incoming Value"""
        return value

    @contextmanager
    def safe(self):
        try:
            yield
        except KeyError, TypeError:
            pass

    def absorb(self, map: Mapping | None = None, /, **kwargs) -> Any:
        """Send mapped Items trough register pipeline"""
        if map is not None:
            for key, item in map.items():
                self[key] = item
        for key, item in kwargs.items():
            self[key] = item
        return self

    def get(self, key: Any, default: Any = None) -> Any:
        try:
            return self[key]
        except KeyError, TypeError:
            return default

    def clear(self) -> None:
        self._data.clear()

    def keys(self) -> KeysView:
        """Provide Keys for **unpacking"""
        return self._data.keys()

    def values(self) -> Iterator[V]:
        """Stream all Values"""
        yield from self._data.values()

    def items(self) -> Iterator[tuple[K, V]]:
        yield from self._data.items()

    def __iter__(self) -> Iterator[Var]:
        """Provide all named key and value tuples."""
        for name, value in self._data.items():
            var = Var(f"{name}", value)  # LATER: use Var.unique
            var.sep = "::"
            yield var

    def __len__(self) -> int:
        return len(self._data)

    def __str__(self) -> str:
        return f"{type(self).__name__}[{len(self)}]"

    def __repr__(self) -> str:
        return f"{self}[\n{Kwargs({str(k): v for k, v in self.items()}):nv}\n]"


class GateRaiser(metaclass=RaiserMeta):
    """Explain Failures Meaningful"""

    _erroror = SstPortError

    enum_member = RaiserField[[str, _Stringable]](
        KeyError,
        "{label}: Unknown Enum Member: {member!r}",
        # test_input=("LABEL", _TestEnum.FAILING),
    )
    enum_type = RaiserField[[str, _Stringable, _Stringable]](
        TypeError,
        "{label}: Expected {owner} but received {incoming}",
        # test_input=("LABEL", _TestEnum, Enum),
    )
    enum_extra = RaiserField[[str, _Stringable]](
        KeyError,
        "{label}: Unexpected extra Enum Member(s): {extra}",
        test_input=("LABEL", "EXTRA_MEMBER"),
    )
    enum_missing = RaiserField[[str, _Stringable]](
        KeyError,
        "{label}: Missing value(s) for Enum Member(s): {missing}",
        test_input=("LABEL", "MISSING_MEMBER"),
    )
    key_miss = RaiserField[[_Stringable, _Stringable]](
        KeyError,
        "Invalid {key!r} for {self}!",
        test_input=(423, Loader(default="data")),
    )
    load_mode = RaiserField[[_Stringable, _Stringable]](
        ValueError,
        "Unknown load mode {mode!r} for {self}!",
        test_input=("invalid_mode", "LazyMap[0]"),
    )
    source_type = RaiserField[[_Stringable, str]](
        TypeError,
        "{self}: Bulk source must return a Mapping, got {actual_type}",
        test_input=("LazyMap[0]", "list"),
    )

    @RaiserField.deco(
        TypeError,
        "Expected {data}, got {other} ({type})",
    )
    def deco1(expected: type, actual: Any, /):  # noqa:N805
        _args = Args.absorb(expected.__name__, actual, type(actual).__name__)
        return RaiserParams.create(text_args=_args)
