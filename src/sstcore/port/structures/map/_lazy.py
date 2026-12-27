"""
Govern the Behaviour of tiny helper Mappings

- MapGate: shared base with utils and rules
- LazyMap: delay loading until imports are safe and loader ready
- ActiveMap: grow at any time usually by inserted key and values
- CacheGate: flyweight fetch with hit accounting and a FIFO cap

                     DependencyLevel.sstcore.port.structures[0.3:2]
"""

from enum import StrEnum, auto

__all__: list[str] = [
    "LazyMap",
    "LazyMode",
]


from collections.abc import Hashable, Mapping
from typing import Any, Literal, Self, Unpack

from ..._types import Types as _T  # noqa: N814
from ...empty import VOID, MayBe, MayNot
from ...primitives import Loader, is_nullary
from ...primitives import LoaderInputs as _LI  # noqa:N814
from ._gate import GateRaiser, MapGate


class LazyModeE(StrEnum):
    AUTO = auto()
    ITEM = auto()
    TABLE = auto()


type LazyModeL = Literal["auto", "item", "table"]
type LazyMode = LazyModeL | LazyModeE


class LazyMap[K: Hashable, V](MapGate[K, V]):
    """Loader may be for all keys or only for incoming"""

    def __init__(
        self,
        loader: MayNot[_LI.Loading[..., Any]] = None,
        /,
        *,
        source: MayNot[_LI.Loading[[], _T.Map[Any, V]]] = None,  # TODO: type
        fallback: MayNot[_LI.Loading[[K], V]] = None,
        mode: LazyMode = "auto",
        cache_fallback: bool = True,
        data: MayNot[Mapping[K, V]] = None,
        **tkw: Unpack[_LI.Extras[V]],
    ) -> None:
        super().__init__(data)
        if mode not in ("auto", "item", "table"):
            raise GateRaiser.load_mode(mode, self)

        item_loader: MayNot[_LI.Loading[[K], V]] = fallback

        if loader is not None:
            _raw_fn = loader._func if isinstance(loader, Loader) else loader
            is_table: bool = mode == "table" or (
                mode == "auto"
                and source is None
                and fallback is None
                and is_nullary(_raw_fn)
            )
            if is_table and source is None:
                source: _LI.Func = loader
            elif item_loader is None:
                item_loader: _LI.Func = loader

        self.source: Loader[[], Mapping[Any, V]] = Loader.loading(source)
        self.fallback: Loader[[K], V] = Loader.loading(item_loader, **tkw)
        self.cache_fallback: bool = cache_fallback
        self._mode: LazyMode = mode

    @property
    def is_loaded(self) -> bool:
        """True once no bulk source is pending and data or item loader exists"""
        source_done: bool = not self.source.is_ready or bool(self.source)
        data_available: bool = bool(self._data) or self.fallback.is_ready
        return source_done and data_available

    def hydrate(self) -> Self:
        """Execute bulk table source once and absorb items through pipeline"""
        if self.source.is_pending:
            loaded: MayBe[Mapping[Any, V]] = self.source.load()
            if loaded is not VOID:
                if not isinstance(loaded, Mapping):
                    raise GateRaiser.source_type(self, type(loaded).__name__)
                self.absorb(loaded)
        return self

    def __missing__(self, lock: K, /) -> MayBe[V]:
        """Hydrate pending bulk source first, then resolve via item loader"""
        if self.source.is_pending:
            self.hydrate()
            if lock in self._data:
                return self._data[lock]

        if self.fallback.is_ready:
            self.fallback.reset()
            value: MayBe[V] = self.fallback.load(lock)
            if value is not VOID:
                refined: V = self.refine(value)
                if self.cache_fallback:
                    self._data[lock] = refined
                return refined

        return VOID
