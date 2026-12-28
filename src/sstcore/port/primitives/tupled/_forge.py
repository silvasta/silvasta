"""
Cached NamedTuple Schema Introspection and Smart Input Resolution

            DependencyLevel.sstcore.port.primitives.tupled[0.1.3:1]
"""

__all__: list[str] = [
    "TupleSchema",
    "extract_tuple_schema",
]

import inspect as _inspect
import typing as _typing
from functools import cache
from typing import Any, NamedTuple

from ..._types import _T
from ...empty import VOID, May
from .._zero import resolve_type_hints
from ._core import Tupled, is_tuplebase_cls
from ._error import TupleCreateError


@cache
def extract_tuple_schema(cls: type[Tupled]) -> TupleSchema:
    """Inspect and cache (fields, defaults, annotations) for a Tupled class."""

    fields: tuple[str, ...] = getattr(cls, "_fields", ())
    defaults: dict[str, Any] = dict(getattr(cls, "_field_defaults", {}))
    sig: _inspect.Signature = _inspect.signature(cls.__new__)
    params: list[_inspect.Parameter] = list(sig.parameters.values())[1:]

    for field, param in zip(fields, params, strict=False):
        if field not in defaults and _has_default(param):
            defaults[field] = param.default

    return TupleSchema(fields, defaults, resolve_type_hints(cls))


def _has_default(param: _inspect.Parameter) -> bool:
    return param.default is not _inspect.Parameter.empty


class TupleSchema(NamedTuple):
    """Helper: Define the Order of the Annotation"""

    fields: _T.StrTuple
    defaults: _T.StrDict
    annotations: _T.StrDict

    def resolve(
        self, cls: type[Tupled], args: _T.Tuple, kwargs: _SD, /
    ) -> list[Any]:
        """Bind positional, keyword, and flattened prefix arguments to field order."""

        if (n_args := len(args)) > (n_fields := len(self.fields)):
            raise TupleCreateError.argfail(cls, n_fields, n_args, op="resolve")

        bound: _T.StrDict = dict(zip(self.fields, args, strict=False))
        pending: _SD = self.split_kwargs(cls, bound, kwargs)
        resolved: list[Any] = []
        missing: list[str] = []

        for field in self.fields:
            value: May = self._resolve_field(field, bound, pending)
            if value is VOID:
                missing.append(field)
            resolved.append(value)

        if not missing and not pending:
            return resolved

        raise TupleCreateError(cls, missing=missing, pending=pending)

    def _resolve_field(self, field: str, bound: _SD, pending: _SD, /) -> Any:
        return (
            self._resolve_tupled(field, pending, bound)
            if is_tuplebase_cls(_field_type := self.annotations.get(field))
            else self._resolve_any(field, bound)
        )

    def _resolve_any(self, field: str, bound: _T.StrDict) -> May:
        if (field_value := bound.get(field, VOID)) is not VOID:
            return field_value
        if field in self.defaults:
            return self.defaults[field]
        if field in bound:
            return None
        return VOID

    def _resolve_tupled(self, field: str, pending: _SD, bound: _SD) -> May:
        _field_type = self.annotations.get(field)
        _tupled_cls = _typing.get_origin(_field_type) or _field_type
        if not is_tuplebase_cls(_tupled_cls):
            raise TupleCreateError.unmixed_base(_tupled_cls)

        if (field_value := bound.get(field, VOID)) is not VOID:
            return _tupled_cls.create(field_value)
        if prefixed := _extract_prefix(field, pending):
            return _tupled_cls.create(**prefixed)
        if field not in bound and field in self.defaults:
            return self.defaults[field]
        return _tupled_cls.create()

    def split_kwargs(self, cls, bound: _SD, kwargs: _SD, /) -> _SD:
        """Extract Kwargs, Sort into Pending or mutate In-Place into Bound"""

        def _multiple_field_values(duplicated: str) -> TupleCreateError:
            return TupleCreateError.fields(cls, duplicated, op="split_kwargs")

        pending: _T.StrDict = {}

        def _sort_next_item(field_name: str, field_value: Any, /) -> None:
            if field_name in self.fields:
                if field_name in bound:
                    raise _multiple_field_values(duplicated=field_name)
                bound[field_name] = field_value
            else:
                pending[field_name] = field_value

        for field_name, field_value in kwargs.items():
            _sort_next_item(field_name, field_value)

        return pending


def _extract_prefix(field: str, pending: _T.StrDict, /) -> _T.StrDict:
    """Pop all `field_*` entries from pending in-place, stripping the prefix."""
    prefix = f"{field}_"
    return {
        k.removeprefix(prefix): pending.pop(k)
        for k in list(pending)
        if k.startswith(prefix)
    }


_SD = _T.StrDict
