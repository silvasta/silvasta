from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ...port.empty import VOID, MayBe
from ._base import DeleteField, ReadField, WriteField

# AI: this was created very recently

type StampFn[S] = Callable[[Any], S]

# WARN: Any==owner not always required/desired
type EvolveFn[T, S] = Callable[[Any, T, S], T]


@dataclass(slots=True)
class _SyncState[T, S]:  # TEST:
    base: T
    stamp: MayBe[S] = VOID
    value: MayBe[T] = VOID


# AI_TASK: resolve the shortcut T,S to something short but meaningful


class SyncField[T, S](WriteField[T], ReadField[T], DeleteField):
    """
    Cache a derived/evolved value and rebuild on demand when its stamp changes.

    - Read (`unit.x`): compare `stamp(unit)` against last stamp; evolve only
      on drift.
    - Write (`unit.x = new_base`): replace the base value and mark stale.
    - Delete (`del unit.x`): drop cached state and revert to `default`.
    """  # TODO: shorten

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


# LATER: sync with SstMeta
class SpecField[SpecT](WriteField[SpecT], ReadField[SpecT]):
    """Mount one isolated Spec/Data DTO per class on a metaclass."""

    def __init__(self, spec_cls: type[SpecT], /) -> None:
        self.spec_cls: type[SpecT] = spec_cls
        super().__init__(frozen=True)

    def read(self, unit: object) -> SpecT:
        if not self._has_val(unit):
            self._set_val(unit, spec := self.spec_cls())
            return spec
        return self._get_val(unit)

    def build(self, unit: object, /, **params) -> SpecT:
        """Construct the Field with Params for a new Spec"""
        spec: SpecT = self.spec_cls(**params)
        self.write(unit, spec)
        return spec

    def ensure(self, unit: object, spec: SpecT | None, **params) -> SpecT:
        if not isinstance(spec, self.spec_cls):
            spec: SpecT = self.spec_cls(**params)
        self.write(unit, spec)  # CHECK: wired well with Meta?
        return spec

    def install(self, unit: object, spec: SpecT, /) -> SpecT:
        """Construct the Field with an already assembled Field"""
        self.write(unit, spec)
        return spec
