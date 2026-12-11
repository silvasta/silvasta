"""
Mount the Functors as Fields

-
"""

__all__: list[str] = [
    "FunctorField",
    "SinkField",
]


from collections.abc import Callable
from typing import Any

from ...port.attach import ReadDescriptor
from ...port.event._dto import EventDTO
from ...port.functorial import MountableFunctor
from ...port.link import portlink
from ._base import ReadField, ReadOnlyField


@portlink(ReadDescriptor)
class FunctorField[F: MountableFunctor](ReadField[F], ReadOnlyField):
    """
    Declaratively mount a Functor class to a host class as a read-only field

    - Non-decorator, read-only data descriptor (`ReadField` + `ReadOnlyField`).
    - Instantiates the Functor lazily per host instance via `F.__mount__`
      and caches it in `unit.__dict__`.
    """

    def __init__(self, functor_cls: type[F], /, **mount_kwargs: Any) -> None:
        self.functor_cls: type[F] = functor_cls
        self.mount_kwargs: dict[str, Any] = mount_kwargs
        super().__init__(frozen=True)

    def _assemble(self, unit: object) -> F:
        return self.functor_cls.__mount__(
            unit, name=self.public_name, **self.mount_kwargs
        )

    def read(self, unit: object) -> F:
        if not self._has_val(unit):
            mounted: F = self._assemble(unit)
            self._set_val(unit, mounted)
            return mounted
        return self._get_val(unit)


class _SinkProxy:
    """Forward calls and __getattr__ chains to Producer and EventDTOs to sink"""

    def __init__(self, producer: Any, sink: Callable[[Any], Any]) -> None:
        self._producer: Any = producer
        self._sink: Any = sink
        self.__wrapped__: Any = producer  # Preserve inspect.sig for @portlink

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        result: Any = self._producer(*args, **kwargs)
        if isinstance(result, EventDTO):
            self._sink(result)
        return result

    def __getattr__(self, name: str) -> Any:
        attr: Any = getattr(self._producer, name)
        return _SinkProxy(attr, self._sink) if callable(attr) else attr


@portlink(ReadDescriptor)
class SinkField[P](ReadField[P], ReadOnlyField):
    """Mount `unit.<source>.<target>` as a cached, read-only auto-sinking proxy typed as `P`."""

    def __init__(
        self, protocol: type[P], /, *, target: str = "", source: str = "dto"
    ) -> None:
        _ = protocol
        self._target: str = target
        self._source: str = source
        super().__init__(frozen=True)

    def read(self, unit: Any) -> P:
        if not self._has_val(unit):
            attr_name: str = self._target or self.public_name
            producer: Any = getattr(getattr(unit, self._source), attr_name)
            proxy: Any = _SinkProxy(producer, sink=unit)
            self._set_val(unit, proxy)
            return proxy
        return self._get_val(unit)
