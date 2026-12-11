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
    def __init__(self, producer: Any, sink: Callable[[Any], Any]) -> None:
        self._producer: Any = producer
        self._sink: Any = sink
        self.__wrapped__: Any = producer

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        result: Any = self._producer(*args, **kwargs)
        if isinstance(result, EventDTO):
            self._sink(result)
        return result

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        attr: Any = getattr(self._producer, name)
        return _SinkProxy(attr, self._sink) if callable(attr) else attr


@portlink(ReadDescriptor)
class SinkField[P](ReadField[P], ReadOnlyField):
    def __init__(self, _: type[P], /, *, target: str = "", source: str = "dto"):
        self._target: str = target
        self._source: str = source
        super().__init__(frozen=True)

    def read(self, unit: Any) -> P:
        if not self._has_val(unit):
            attr_name: str = self._target or self.public_name
            try:
                origin: Any = getattr(unit, self._source)
            except AttributeError as exc:
                raise AttributeError(
                    f"{type(unit).__name__} has no source '{self._source}' "
                    f"for SinkField.{self.public_name}"
                ) from exc
            try:
                producer: Any = getattr(origin, attr_name)
            except AttributeError as exc:
                raise AttributeError(
                    f"{type(origin).__name__} has no producer '{attr_name}' "
                    f"(SinkField.{self.public_name}; "
                    f"presets need FunctorField, not SinkField)"
                ) from exc
            proxy: Any = _SinkProxy(producer, sink=unit)
            self._set_val(unit, proxy)
            return proxy
        return self._get_val(unit)
