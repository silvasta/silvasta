"""
Define Fields that Govern Derived State and Isolated Specs

- SyncField: stamp-invalidated cached evolution from a base value
- SpecField: lazily mounted, isolated Spec/DTO per host (or class on a metaclass)
"""

__all__: list[str] = [
    "SpecField",
    "SyncField",
]


from dataclasses import dataclass
from typing import Unpack as _U  # noqa: N814

from ...port import attach
from ...port.empty import VOID, MayBe, MayNot
from ...port.link import portlink
from ._base import DeleteField, ReadField, WriteField

_FI = attach.FieldInputs


@dataclass(slots=True)
class _SyncState[ValueT, StampT]:
    base: ValueT
    stamp: MayBe[StampT] = VOID
    value: MayBe[ValueT] = VOID
    written: bool = False

    def __bool__(self) -> bool:
        return not (self.stamp is VOID or self.value is VOID)

    @property
    def loaded_value(self) -> ValueT:
        if self.value is VOID:
            raise RuntimeError(f"Access on unloaded value... {self!r}")
        return self.value

    def update(self, value: ValueT, stamp: StampT, /) -> ValueT:
        self.value: ValueT = value
        self.stamp: StampT = stamp
        return value


@portlink(attach.Descriptor)
class SyncField[ValueT, StampT](
    WriteField[ValueT], ReadField[ValueT], DeleteField
):
    """Cache evolved value and recompute only when stamp(unit) drifts"""

    def __init__(
        self,
        *,
        stamp: _FI.StampFn[StampT],
        evolve: _FI.EvolveFn[ValueT, StampT],
        base: MayBe[ValueT] = VOID,
        **tkw: _U[_FI.Base],
    ):
        self.stamp: _FI.StampFn[StampT] = stamp
        self.evolve: _FI.EvolveFn[ValueT, StampT] = evolve
        tkw.setdefault("default", base)
        super().__init__(**tkw)

    def read(self, unit: object) -> ValueT:
        if self._has_val(unit):
            state: _SyncState[ValueT, StampT] = self._get_val(unit)
        else:
            if self.default is VOID:
                # TODO: is this same as ReadField? why not super()??
                raise self.raiser.ReadMissing(self, unit)
            state: _SyncState[ValueT, StampT] = _SyncState(base=self.default)
            self._set_val(unit, state)

        current_stamp: StampT = self.stamp(unit)
        if bool(state) and state.stamp == current_stamp:
            return state.loaded_value

        value: ValueT = self.evolve(unit, state.base, current_stamp)
        return state.update(value, current_stamp)

    def write(self, unit: object, value: ValueT) -> None:
        if self.frozen and self._has_val(unit) and self._get_val(unit).written:
            raise self.raiser.ReadOnly(self, unit)
        self._set_val(unit, _SyncState(base=value, written=True))


@portlink(attach.Descriptor)
class SpecField[SpecT](WriteField[SpecT], ReadField[SpecT]):
    """Mount one isolated Spec/DTO per host instance or metaclass-owned class."""

    def __init__(self, spec_cls: type[SpecT], /, **tkw: _U[_FI.Base]):
        self.spec_cls: type[SpecT] = spec_cls
        tkw.setdefault("frozen", True)
        super().__init__(**tkw)

    def read(self, unit: object) -> SpecT:
        if not self._has_val(unit):
            spec: SpecT = self.spec_cls()
            self._set_val(unit, spec)
            return spec
        return self._get_val(unit)

    def build(self, unit: object, /, **params: object) -> SpecT:
        """Construct and install a fresh Spec from keyword params"""
        return self.install(unit, self.spec_cls(**params))

    def ensure(
        self, unit: object, spec: MayNot[SpecT] = None, /, **params: object
    ) -> SpecT:
        """Install the given Spec or build from params if None"""
        if spec is None:
            spec: SpecT = self.spec_cls(**params)
        elif not isinstance(spec, self.spec_cls):
            raise TypeError(  # TODO: Raiser
                f"{self} expected {self.spec_cls.__name__}, "
                f"got {type(spec).__name__}"
            )
        return self.install(unit, spec)

    def install(self, unit: object, spec: SpecT, /) -> SpecT:
        """Install an already-assembled Spec instance"""
        if not isinstance(spec, self.spec_cls):
            raise TypeError(  # TODO: Raiser
                f"{self} expected {self.spec_cls.__name__}, "
                f"got {type(spec).__name__}"
            )
        self.write(unit, spec)
        return spec
