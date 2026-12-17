from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ...port.empty import VOID, MayBe, MayNot
from ._base import DeleteField, ReadField, WriteField

type StampFn[S] = Callable[[Any], S]
type EvolveFn[T, S] = Callable[[Any, T, S], T]


@dataclass(slots=True)
class _SyncState[T, S]:  # TEST:
    base: T
    stamp: MayBe[S] = VOID
    value: MayBe[T] = VOID


class SyncField[T, S](WriteField[T], ReadField[T], DeleteField):
    """
    Cache a derived/evolved value and rebuild on demand when its stamp changes.

    - Read (`unit.x`): compare `stamp(unit)` against last stamp; evolve only
      on drift.
    - Write (`unit.x = new_base`): replace the base value and mark stale.
    - Delete (`del unit.x`): drop cached state and revert to `default`.
    """  # TODO:

    def __init__(
        self,
        *,
        base: T,
        stamp: StampFn[S],
        evolve: EvolveFn[T, S],
        **kwargs: Any,
    ) -> None:
        self.stamp: StampFn[S] = stamp
        self.evolve: EvolveFn[T, S] = evolve
        super().__init__(default=base, **kwargs)

    def read(self, unit: object) -> T:
        cur_stamp: S = self.stamp(unit)
        state: _SyncState[T, S]

        if not self._has_val(unit):
            state: _SyncState[T, S] = _SyncState(base=self.default)
            self._set_val(unit, state)
        else:
            state: _SyncState[T, S] = self._get_val(unit)

        if state.stamp == cur_stamp and state.value is not VOID:
            return state.value

        state.value = self.evolve(unit, state.base, cur_stamp)
        state.stamp = cur_stamp
        return state.value

    def write(self, unit: object, value: T) -> None:
        if self.frozen and self._has_val(unit):
            raise self.raiser.ReadOnly(self, unit)
        self._set_val(unit, _SyncState(base=value))


# NEXT: sync with SstMeta
class SpecField[SpecT](WriteField[SpecT], ReadField[SpecT]):
    """Mount one isolated Spec/Data DTO per class on a metaclass."""

    def __init__(self, spec_cls: type[SpecT], /) -> None:
        self.spec_cls: type[SpecT] = spec_cls
        super().__init__(frozen=True)

    def read(self, unit: object) -> SpecT:
        if not self._has_val(unit):
            spec: SpecT = self.spec_cls()
            self._set_val(unit, spec)
            return spec
        return self._get_val(unit)

    def build(
        self,
        unit: object,
        spec: MayNot[SpecT] = None,
        /,
        **kwargs,  # NEXT: ckw
    ) -> SpecT:
        """Accept either a pre-built DTO or kwargs to construct one."""
        if spec is not None and kwargs:
            raise TypeError(f"{self}: pass either a Spec DTO Or kwargs")
        resolved: SpecT = spec if spec is not None else self.spec_cls(**kwargs)
        self.write(unit, resolved)
        return resolved
