"""
Cached NamedTuple Schema Introspection and Smart Input Resolution

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:1]
"""

__all__: list[str] = [
    "TupleSchema",
    "extract_tuple_schema",
    "slice_prefixed",
]

import inspect as _inspect
import typing as _typing
from functools import cache
from typing import Any, NamedTuple

from ...._types import _T
from ....empty import VOID, May
from ..._zero import resolve_schema_hints
from .. import _zero as _z
from .._zero import Tupled


@cache  # IDEA: mount call to this on TupleSchema
def extract_tuple_schema(cls: type[Tupled]) -> TupleSchema:
    """Inspect and cache (fields, defaults, annotations) for a Tupled class."""

    fields: tuple[str, ...] = getattr(cls, "_fields", ())
    defaults: dict[str, Any] = dict(getattr(cls, "_field_defaults", {}))
    sig: _inspect.Signature = _inspect.signature(cls.__new__)
    params: list[_inspect.Parameter] = list(sig.parameters.values())[1:]

    for field, param in zip(fields, params, strict=False):
        if field not in defaults and _has_default(param):
            defaults[field] = param.default

    return TupleSchema(fields, defaults, resolve_schema_hints(cls))


def _has_default(param: _inspect.Parameter) -> bool:
    return (
        param.default is not _inspect.Parameter.empty
        and param.default is not VOID
    )


class TupleSchema(NamedTuple):
    """Helper: Define the Order of the Annotation"""

    fields: _T.StrTuple
    defaults: _T.StrDict
    annotations: _T.StrDict

    def resolve(
        self, cls: type[Tupled], args: _T.Tuple, kwargs: _T.StrDict, /
    ) -> list[Any]:
        """Bind positional, keyword, and flattened prefix arguments to field order."""

        if (n_args := len(args)) > (n_fields := len(self.fields)):
            raise _z.TupleCreateError.argfail(
                cls, n_fields, n_args, op="resolve"
            )

        bound: _T.StrDict = dict(zip(self.fields, args, strict=False))
        # CHECK: pending: _T.StrDict = self.split_kwargs(cls, bound, kwargs)

        # NEXT:
        pending: _T.StrDict = SplitKwargs(cls, bound, kwargs)(self.fields)
        # NEXT:

        resolved: list[Any] = []
        missing: list[str] = []

        for field in self.fields:
            value: May = self._resolve_field(cls, field, bound, pending)
            if value is VOID:
                missing.append(field)
            resolved.append(value)

        if not missing and not pending:
            return resolved

        raise _z.TupleCreateError.unresolved(
            cls, missing=missing, pending=pending
        )

    def _resolve_field(
        self,
        cls: type[Tupled],
        field: str,
        bound: _T.StrDict,
        pending: _T.StrDict,
        /,
    ) -> Any:
        return (
            self._resolve_tupled(cls, field, pending, bound)
            if _z.is_tupled_cls(self.annotations.get(field))
            else self._resolve_any(field, bound)
        )

    def _resolve_any(self, field: str, bound: _T.StrDict) -> May:
        if (field_value := bound.get(field)) is not None:
            return field_value
        if field in self.defaults:
            return self.defaults[field]
        if field in bound:
            return None
        return VOID

    def _resolve_tupled(
        self,
        cls: type[Tupled],
        field: str,
        pending: _T.StrDict,
        bound: _T.StrDict,
    ) -> Any:
        _field_type = self.annotations.get(field)
        _tupled_cls = _typing.get_origin(_field_type) or _field_type
        if not _z.is_tupled_cls(_tupled_cls):
            raise _z.TupleTypeError.unmixed(_tupled_cls)

        prefixed: _T.StrDict = slice_prefixed(field, pending)
        if (field_value := bound.get(field)) is not None:
            if prefixed:
                raise _z.TupleCreateError.fields(cls, field, op="resolve")
            return _tupled_cls.create(field_value)
        if prefixed:
            return _tupled_cls.create(**prefixed)
        if (default := self.defaults.get(field)) is not None:
            return default
        return _tupled_cls.create()

    def _split_kwargs(
        self,
        cls: type[Tupled],
        bound: _T.StrDict,
        kwargs: _T.StrDict,
        /,
        *,
        overwrite=False,
    ) -> _T.StrDict:
        """Sort kwargs into field-bound updates vs pending (prefix) keys."""
        pending: _T.StrDict = {}
        for name, value in kwargs.items():
            if name not in self.fields:
                pending[name] = value
                continue
            if name in bound and not overwrite:
                raise _z.TupleCreateError.fields(cls, name, op="split_kwargs")
            bound[name] = value
        return pending

    def resolve_evolve(
        self, instance: Tupled, args: _T.Tuple, changes: _T.StrMap, /
    ) -> list[Any]:  # NEXT: what is her returned?
        """Patch instance with changes, evolving nested TupleBase fields in place."""

        cls: type[Tupled] = type(instance)
        if (n_args := len(args)) > (n_fields := len(self.fields)):
            raise _z.TupleCreateError.argfail(
                cls, n_fields, n_args, op="evolve"
            )

        current: _T.StrDict = dict(
            zip(self.fields, tuple.__iter__(instance), strict=True)  # ty:ignore
        )
        pos_updates: _T.StrDict = dict(zip(self.fields, args, strict=False))
        overlap: set[str] = set(pos_updates) & set(changes)
        if overlap:
            raise _z.TupleCreateError.fields(cls, *overlap, op="evolve")

        bound: _T.StrDict = {**current, **pos_updates}
        explicit: set[str] = (set(pos_updates) | set(changes)) & set(
            self.fields
        )
        # NEXT:
        split = SplitKwargs(cls, bound, dict(changes))
        split(self.fields, overwrite=True)

        pending = SplitKwargs(cls, bound, dict(changes))(
            self.fields, overwrite=True
        )

        # # NEXT:
        # pending: _T.StrDict = self.split_kwargs(
        #     cls, bound, dict(changes), overwrite=True
        # )

        def _resolve_evole_step(field):  # NEXT: what is her returned?
            return self._evolve_field(
                cls, field, bound, pending, explicit, current[field]
            )

        _resolved = [_resolve_evole_step(field) for field in self.fields]

        if not pending:
            return _resolved

        raise _z.TupleCreateError.unresolved(cls, op="evolve", pending=pending)

    def _evolve_field(
        self,
        cls: type[Tupled],
        field: str,
        bound: _T.StrDict,
        pending: _T.StrDict,
        explicit: set[str],
        current: Any,
        /,
    ) -> Any:  # NEXT: what is her returned?
        annotation: Any = self.annotations.get(field)
        tupled_cls: Tupled = _typing.get_origin(annotation) or annotation
        if not _z.is_tupled_cls(tupled_cls):
            return bound[field]

        prefixed: _T.StrDict = slice_prefixed(field, pending)
        if field in explicit:
            if prefixed:
                raise _z.TupleCreateError.fields(cls, field, op="evolve")
            return tupled_cls.create(bound[field])  # ty:ignore FIX:

        if prefixed:
            if isinstance(current, Tupled):
                return current.evolve(**prefixed)
            return tupled_cls.create(**prefixed)  # ty:ignore FIX:
        return current


def slice_prefixed(field: str, pending: _T.StrDict, /) -> _T.StrDict:
    """Extract and collect all prefixed Fields in Pending (mutate in-place)"""
    prefix = f"{field}_"
    return {
        k.removeprefix(prefix): pending.pop(k)
        for k in list(pending)
        if k.startswith(prefix)
    }


class SplitKwargs(NamedTuple):
    # TODO: analyze how much this is worth...
    cls: type[Tupled]
    bound: _T.StrDict
    kwargs: _T.StrDict
    # IDEA: don't mutate in place, generate in ctor, return both dicts!

    def __call__(
        self,
        fields,  # NEXT: type!
        *,
        overwrite=False,
    ) -> _T.StrDict:
        """Sort kwargs into field-bound updates vs pending (prefix) keys."""
        pending: _T.StrDict = {}
        for name, value in self.kwargs.items():
            if name not in fields:
                pending[name] = value
                continue
            if name in self.bound and not overwrite:
                raise _z.TupleCreateError.fields(
                    self.cls, name, op="split_kwargs"
                )
            self.bound[name] = value
        return pending
