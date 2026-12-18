"""
Attach Isolated MapGate Instances as Fields

- GateField
"""

__all__: list[str] = [
    "GateField",
]

from collections.abc import Mapping
from typing import Any, Self
from typing import Unpack as _U  # noqa:N814

from ...port import attach
from ...port.link import portlink
from ...port.structures._gate import MapGate
from ._base import DeleteField, ReadField, WriteField

_FI = attach.FieldInputs


@portlink(attach.ReadDescriptor)
class GateField[G: MapGate[Any, Any]](
    WriteField[Mapping[Any, Any]], ReadField[G], DeleteField
):
    """Lazily attach an isolated MapGate, writes flow through absorb(), deletes clear()."""

    def __init__(self, gate: _FI.GateFactory[G], /, **tkw: _U[_FI.Gate]):
        self.gate_factory: _FI.GateFactory[G] = gate
        self.bind_unit: bool = tkw.pop("bind_unit", False)
        self.allow_replace: bool = tkw.pop("allow_replace", False)

        base_kw: _FI.Base = {"frozen": not self.allow_replace}
        if (store := tkw.pop("store", None)) is not None:
            base_kw["store"] = store

        self.gate_kwargs: dict[str, Any] = dict(tkw)
        super().__init__(**base_kw)

    @classmethod
    def bound(
        cls, gate: _FI.BoundGateFactory[G], /, **tkw: _U[_FI.BoundGate]
    ) -> Self:
        """Instantiate the gate with the host `unit` as its first argument."""
        return cls(gate, bind_unit=True, **tkw)

    def _assemble(self, unit: object) -> G:
        if self.bind_unit:
            return self.gate_factory(unit, **self.gate_kwargs)
        return self.gate_factory(**self.gate_kwargs)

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
        if value is gate:
            return
        backup = dict(gate)
        gate.clear()
        try:
            gate.absorb(value)
        except Exception:
            gate.clear()
            gate.absorb(backup)
            raise

    def remove(self, unit: object) -> None:
        if self._has_val(unit):
            self._get_val(unit).clear()


def _raise_not_map(field: object, value: object, /) -> None:  # TODO: Raiser
    if not isinstance(value, Mapping):
        raise TypeError(
            f"{field} expects a Mapping, got {type(value).__name__}"
        )
