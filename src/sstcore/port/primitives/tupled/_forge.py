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
from ...empty import VOID
from ._core import TupleCreateError, Tupled, is_tuplebase_cls


@cache
def extract_tuple_schema(cls: type[Tupled]) -> TupleSchema:
    """Inspect and cache (fields, defaults, annotations) for a Tupled class."""

    fields: tuple[str, ...] = getattr(cls, "_fields", ())
    defaults: dict[str, Any] = dict(getattr(cls, "_field_defaults", {}))
    sig: _inspect.Signature = _inspect.signature(cls.__new__)
    params: list[_inspect.Parameter] = list(sig.parameters.values())[1:]

    for field, param in zip(fields, params, strict=False):
        if (
            field not in defaults
            and param.default is not _inspect.Parameter.empty
        ):
            defaults[field] = param.default

    return TupleSchema(fields, defaults, _resolve_generic_annotations(cls))


def _resolve_generic_annotations(cls: type) -> _T.StrDict:
    """Collect type hints and substitute specialized generic base arguments."""
    # TODO: use primitives.flow._typeargs!
    hints: _T.StrDict = _typing.get_type_hints(cls)
    substitutions: dict[Any, Any] = {}
    for base in getattr(cls, "__mro__", ()):
        for orig_base in getattr(base, "__orig_bases__", ()):
            if (origin := _typing.get_origin(orig_base)) is None:
                continue
            _params = getattr(origin, "__type_params__", ()) or getattr(
                origin, "__parameters__", ()
            )
            _args = _typing.get_args(orig_base)
            for param, arg in zip(_params, _args, strict=False):
                substitutions.setdefault(param, substitutions.get(arg, arg))
    if substitutions:
        for key, hint in list(hints.items()):
            if hint in substitutions:
                hints[key] = substitutions[hint]
    return hints


def _extract_prefix(field: str, pending: _T.StrDict, /) -> _T.StrDict:
    """Pop all `field_*` entries from pending in-place, stripping the prefix."""
    prefix = f"{field}_"
    return {
        k.removeprefix(prefix): pending.pop(k)
        for k in list(pending)
        if k.startswith(prefix)
    }


def _partition_kwargs(
    cls: type, fields: _T.StrTuple, bound: _T.StrDict, kwargs: _T.StrMap, /
) -> _T.StrDict:
    """Extract and Match kwargs and mutate Bound In-Place"""
    pending: _T.StrDict = {}
    for field_name, field_value in kwargs.items():
        if field_name in fields:
            if field_name in bound:
                raise TupleCreateError(
                    cls,
                    reason=f"Multiple values for field {field_name!r}",
                )
            bound[field_name] = field_value
        else:
            pending[field_name] = field_value
    return pending


#  LINE: -- Cache -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class TupleSchema(NamedTuple):
    """Helper: Define the Order of the Annotation"""

    fields: _T.StrTuple
    defaults: _T.StrDict
    annotations: _T.StrDict

    def resolve(
        self,
        cls: type[Tupled],
        args: _T.Tuple,
        kwargs: _T.StrMap,
        /,
    ) -> list[Any]:
        """Bind positional, keyword, and flattened prefix arguments to field order."""
        if (n_args := len(args)) > (n_fields := len(self.fields)):
            raise TupleCreateError(
                cls,
                reason=f"takes at most {n_fields} positional arguments, got {n_args}",
            )

        bound: _T.StrDict = dict(zip(self.fields, args, strict=False))
        pending: _T.StrDict = _partition_kwargs(cls, self.fields, bound, kwargs)

        resolved: list[Any] = []
        missing: list[str] = []

        for field in self.fields:
            value: Any = self._resolve_field(field, bound, pending)
            if value is VOID:
                missing.append(field)
            resolved.append(value)

        if missing or pending:
            raise TupleCreateError(cls, missing=missing, pending=pending)

        return resolved

    def _resolve_field(
        self,
        field: str,
        bound: _T.StrDict,
        pending: _T.StrDict,
        /,
    ) -> Any:
        field_type: object = self.annotations.get(field)
        has_bound: bool = field in bound
        field_value: Any = bound.get(field)

        if is_tuplebase_cls(field_type):
            child_cls: type[Tupled] = (
                _typing.get_origin(field_type) or field_type
            )
            if field_value is not None:
                return child_cls.create(field_value)
            if prefixed := _extract_prefix(field, pending):
                return child_cls.create(**prefixed)
            if not has_bound and field in self.defaults:
                return self.defaults[field]
            return child_cls.create()

        if field_value is not None:
            return field_value
        if field in self.defaults:
            return self.defaults[field]
        if has_bound:
            return None
        return VOID
