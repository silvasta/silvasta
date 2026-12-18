"""
Demonstrate the Flyweight Caching of the DataClass Meta

-
"""

from dataclasses import dataclass, field

from fire import Fire
from rich import print

from sstcore import printer
from sstcore.port.structures import CachedDataclassMeta, CacheGate


def main():
    printer.title("Start of DataClasses")
    Fire(component=DataClassDemo)


class DataClassDemo:
    """Assemble App to Fire"""

    def fly(self):
        """Create a few DataClasses and watch Flyweight statistics"""
        _fly_weight_demo1()


@dataclass(frozen=True, slots=True)
class QueryFilter(metaclass=CachedDataclassMeta):
    __cache_max__ = 2

    name: str
    tags: list[str] = field(default_factory=lambda: ["core"])
    flags: dict[str, bool] = field(default_factory=dict)


def _fly_weight_demo1():
    # TODO: text
    print(CacheGate.report())
    # 1. Miss -> creates and caches instance (unhashable list/dict normalized)
    f1 = QueryFilter("alpha", ["a", "b"], {"strict": True})
    print(CacheGate.report())

    # 2. Hit -> identical normalized key returns the exact same object
    f2 = QueryFilter(name="alpha", tags=["a", "b"], flags={"strict": True})
    assert f1 is f2

    print(CacheGate.report())
    # 3. Second unique entry (default_factory resolves to ["core"])
    _f3 = QueryFilter("beta")

    print(CacheGate.report())
    # 4. Third unique entry exceeds __cache_max__ = 2 -> evicts "alpha" (FIFO)
    _f4 = QueryFilter("gamma")

    print(CacheGate.report())
    # Inspect class-level CacheGate stats
    gate = QueryFilter.cache
    print(gate)
    # CacheGate[QueryFilter::+1|-3=4::(2)::Loader[empty]]
    print(
        f"hits={gate.hits}, misses={gate.misses}, "
        f"evictions={gate.evictions}, hit_rate={gate.hit_rate:.0%}"
    )
    # hits=1, misses=3, evictions=1, hit_rate=25%

    # Inspect all CacheGate instances registered across the process
    print(CacheGate.report())
    print()
    print(CachedDataclassMeta.cache)
    print()
    print(f"{CachedDataclassMeta.cache}")
    print()
    print(f"{QueryFilter.cache!r}")
    print(f"{QueryFilter.cache._data!r}")


if __name__ == "__main__":
    main()
