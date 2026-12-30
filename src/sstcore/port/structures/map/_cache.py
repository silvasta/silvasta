"""
Govern the Behaviour of tiny helper Mappings

- MapGate: shared base with utils and rules
- LazyMap: delay loading until imports are safe and loader ready
- ActiveMap: grow at any time usually by inserted key and values
- CacheGate: flyweight fetch with hit accounting and a FIFO cap

               DependencyLevel.sstcore.port.structures.map[0.3.0:1]
"""

__all__: list[str] = [
    "MapGate",
    "CacheGate",
]


from collections.abc import Callable, Hashable
from typing import Any, ClassVar
from typing import Unpack as _U  # noqa: N814

from ...empty import VOID, MayBe
from ...primitives import Kwargs, Loader
from ...primitives import LoaderInputs as _LI  # noqa:N814
from ._gate import MapGate

#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class CacheGate[K: Hashable, V](MapGate[K, V]):
    """Observable Flyweight Cache Gate with hit/miss tracking and size guard."""

    _all_caches: ClassVar[list[CacheGate[Any, Any]]] = []

    def __init__(
        self,
        owner: type[V] | None = None,
        max_size: int | None = None,
        **tkw: _U[_LI.Loaded],
    ):
        super().__init__()
        _raw_loader = tkw.pop("loader", None)
        self.owner: type[V] | None = owner
        self.loader: Loader[[K], V] = Loader.loading(_raw_loader, **tkw)
        self.max_size: int | None = max_size
        self.hits: int = 0
        self.misses: int = 0
        self.evictions: int = 0
        self._all_caches.append(self)

    def _evict_if_full(self, lock: K) -> None:
        """Evict oldest inserted key (FIFO) when at capacity for a new key"""
        if (
            lock not in self._data
            and self.max_size is not None
            and self.max_size > 0
            and len(self._data) >= self.max_size
        ):
            self._data.pop(next(iter(self._data)))
            self.evictions += 1

    def __setitem__(self, key: Any, value: Any) -> None:
        if self.max_size is not None and self.max_size <= 0:
            return
        lock: K = self.locksmith(key)
        self._evict_if_full(lock)
        super().__setitem__(lock, value)

    def __getitem__(self, key: Any, /) -> V:
        misses_before: int = self.misses
        value: V = super().__getitem__(key)
        if self.misses == misses_before:
            self.hits += 1
        return value

    def __missing__(self, lock: K, /) -> MayBe[V]:
        self.misses += 1
        if not self.loader.is_ready:
            return VOID
        self.loader.reset()
        value: MayBe[V] = self.loader.load(lock)
        if value is not VOID:
            refined: V = self.refine(value)
            self[lock] = refined
            return refined
        return VOID

    def fetch(self, key: Any, factory: Callable[[], V] | None = None) -> V:
        """Fetch cached value or compute via one-off factory / configured loader"""
        if factory is None:
            return self[key]
        lock: K = self.locksmith(key)
        if lock in self._data:
            self.hits += 1
            return self._data[lock]
        self.misses += 1
        value: V = self.refine(factory())
        self[lock] = value
        return value

    @property
    def hit_rate(self) -> float:
        total: int = self.hits + self.misses
        return (self.hits / total) if total else 0.0

    def reset_stats(self) -> None:
        self.hits = self.misses = self.evictions = 0

    def __str__(self) -> str:
        name: str = type(self).__name__
        owner_label: str = f"{self.owner.__name__}::" if self.owner else ""
        _count: str = f"+{self.hits}|-{self.misses}={self.hits + self.misses}"
        return f"{name}[{owner_label}{_count}::({len(self)})::{self.loader}]"

    def __repr__(self) -> str:
        return f"{Kwargs.vars(self):nv}"

    @classmethod
    def report(cls) -> str:
        return (
            "\n".join(f"{cache}" for cache in cls._all_caches)
            or f"{cls.__name__}[none]"
        )
