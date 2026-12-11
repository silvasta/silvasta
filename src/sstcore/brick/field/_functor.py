"""
Mount the Functors as Fields

-
"""

__all__: list[str] = [
    "FunctorField",
    "SinkField",
]

from typing import Any, get_protocol_members

from ...port.attach import ReadDescriptor
from ...port.event._dto import EventDTO
from ...port.functorial import MountableFunctor
from ...port.link import portlink
from ._base import ReadField, ReadOnlyField


@portlink(ReadDescriptor)
class FunctorField[F: MountableFunctor](ReadField[F], ReadOnlyField):
    """
    Declaratively mount a Functor class to a host class as a read-only field

    - Instantiate Functor lazily per host instance via F.__mount__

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
    def __init__(self, producer, sink, methods: frozenset[str]) -> None:
        self._producer = producer
        self._sink = sink
        self._methods = methods
        self.__wrapped__ = producer

    def __call__(self, *args, **kwargs):
        result = self._producer(*args, **kwargs)
        if isinstance(result, EventDTO):
            self._sink(result)  # PrinterCore, once
        return result

    def __getattr__(self, name: str):
        if name not in self._methods:
            raise AttributeError(
                f"{self._producer!r} has no preset method {name!r}"
            )
        attr = getattr(self._producer, name)
        if not callable(attr):
            return attr
        return _SinkProxy(attr, self._sink, frozenset())


@portlink(ReadDescriptor)
class SinkField[P](ReadField[P], ReadOnlyField):
    def __init__(
        self, protocol: type[P], /, *, target: str = "", source: str = "dto"
    ):
        self._target = target
        self._source = source
        self._methods = frozenset(
            n for n in get_protocol_members(protocol) if n != "__call__"
        )
        super().__init__(frozen=True)

    def read(self, unit):
        if self._has_val(unit):
            return self._get_val(unit)
        source = getattr(unit, self._source)
        name = self._target or self.public_name
        try:
            producer = getattr(source, name)
        except AttributeError:
            raise AttributeError(
                f"{self} is a printer preset, not {type(source).__name__}.{name}"
            ) from None
        proxy = _SinkProxy(producer, sink=unit, methods=self._methods)
        self._set_val(unit, proxy)
        return proxy
