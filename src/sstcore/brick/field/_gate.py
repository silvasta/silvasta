from collections.abc import Callable, Mapping
from typing import Any

from ...port import attach
from ...port.link import portlink
from ...port.structures._gate import MapGate
from ._base import DeleteField, ReadField, WriteField

type GateFactory[G: MapGate[Any, Any]] = Callable[[Any], G]

# AI: this was created very recently


@portlink(attach.ReadDescriptor)
class GateField[G: MapGate[Any, Any]](
    WriteField[Mapping[Any, Any]], ReadField[G], DeleteField
):
    """
    Lazily attach an isolated MapGate per host instance (or class on a metaclass).

    - Reading (`unit.gate`) returns the host's MapGate, creating it on first access.
    - Writing (`unit.gate = mapping`) replaces contents *through* the gate's
      locksmith/refine/__merging__ pipeline instead of swapping out the gate.
    - Deleting (`del unit.gate`) clears the gate's data.
    """  # TODO: shorten

    def __init__(
        self,
        gate: type[G] | GateFactory[G],
        /,
        *,
        bind_unit: bool = False,
        allow_replace: bool = False,
        **gate_kwargs: Any,
    ) -> None:
        self.gate_factory: type[G] | GateFactory[G] = gate
        self.bind_unit: bool = bind_unit
        self.allow_replace: bool = allow_replace
        self.gate_kwargs: dict[str, Any] = gate_kwargs
        super().__init__(frozen=not allow_replace)

    @classmethod
    def bound(
        cls, gate: type[G] | GateFactory[G], /, **gate_kwargs: Any
    ) -> GateField[G]:
        """Pass the host `unit` as the first argument when instantiating the gate."""
        return cls(gate, bind_unit=True, **gate_kwargs)

    def _assemble(self, unit: object) -> G:
        if self.bind_unit:
            return self.gate_factory(unit, **self.gate_kwargs)  # ty:ignore FIX:
        return self.gate_factory(**self.gate_kwargs)  # ty:ignore FIX:

    def read(self, unit: object) -> G:
        if not self._has_val(unit):
            gate: G = self._assemble(unit)
            self._set_val(unit, gate)
            return gate
        return self._get_val(unit)

    def write(self, unit: object, value: Mapping[Any, Any]) -> None:
        if not self.allow_replace:
            raise self.raiser.ReadOnly(self, unit, value=value)
        _raise_not_map(self, value)
        gate: G = self.read(unit)
        gate.clear()
        gate.absorb(value)

    def remove(self, unit: object) -> None:
        if self._has_val(unit):
            self._get_val(unit).clear()


def _raise_not_map(self, value: object, /) -> None:  # TODO: Raiser
    if not isinstance(value, Mapping):
        raise TypeError(f"{self} expects a Mapping, got {type(value).__name__}")
