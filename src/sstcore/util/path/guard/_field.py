"""
Mound Magic Fields to PathGuard for Hybrid Usage

                         DependencyLevel.sstcore.util.path.guard[2]
"""

__all__: list[str] = [
    "PathGuardField",
    "DirField",
    "FileField",
    "UniqueField",
    "PathSpecField",
]

from collections.abc import Callable
from pathlib import Path
from typing import Any, Self, Unpack, overload
from typing import Unpack as _U  # noqa:N814

from ....brick import reflect
from ....brick.field import DecoratedField, ReadField, ValidField
from ....port import attach
from ....port.attach import FieldLoader
from ....port.link import portlink
from ....util.path._modulecast import ModuleArg, ModuleSpec
from .._pathcast import PathArg, PathSpec
from .._pathcast import PathTypes as _PT  # noqa:N814
from . import _ensure

# INFO: from port.attach:
# class FieldLoader[T](_Callable, _t.Protocol):
#     def __call__(self, _: _t.Any, /) -> T:
#         """Execute with exactly the attached Instance as Input"""


@portlink(attach.ReadDescriptor)
class PathGuardField(DecoratedField[PathArg, Path]):
    """
    Hybrid Descriptor that runs a getter method and applies PathGuard logic.

    - Supports both `@PathGuard.Dir` and `@PathGuard.Dir(lazy=True)`
    - Evaluates to a `Path` on attribute access (`instance.attr`)
    - Read-only on assignment (`instance.attr = x` raises `FieldRaiser.ReadOnly`)
    - Supports cache invalidation via `del instance.attr` when `lazy=True`
    """

    def __init__(
        self,
        func: FieldLoader[PathArg] | None = None,
        /,
        *,
        policy: dict[str, Any] | None = None,
        **spec: _U[_PT.Input],
    ) -> None:
        self.spec: _PT.Input = spec
        # AI_TASK: why spec and policy? they should be redundant!
        self.policy: dict[str, Any] = policy or {}
        super().__init__(func)

    def transform(self, _unit: object, raw: PathArg, /) -> Path:
        path: Path = PathSpec.ok(raw, **self.spec)
        return self.logic(path, **self.policy)

    @property
    # IDEA: resolve this completely?
    # use transform here with PathSpec
    # use super().transform in predecessors?
    def logic(self) -> _PT.PathStrategy:  # TODO: PathStrategy more precise?
        return lambda path: path


class DirField(PathGuardField):
    """Ensure directory exists when attribute is accessed."""

    @property
    def logic(self) -> _PT.PathStrategy:
        return _ensure._dir_logic


class FileField(PathGuardField):
    """Ensure file exists (or write default_content) when attribute is accessed."""

    @property
    def logic(self) -> _PT.PathStrategy:  # TODO: PathStrategy more precise?
        return _ensure._file_logic

    def __init__(
        self,
        func: FieldLoader[PathArg] | None = None,  # TODO: Loader?
        /,
        *,
        raise_error: bool = True,
        default_content: str | None = None,
        **spec: _U[_PT.Input],
    ):
        super().__init__(
            func,
            policy={
                "raise_error": raise_error,
                "default_content": default_content,
            },
            **spec,
        )


class UniqueField(PathGuardField):
    """Provide an auto-incremented unique Path when attribute is accessed."""

    @property
    def logic(self) -> _PT.PathStrategy:  # TODO: PathStrategy more precise?
        return _ensure._file_logic

    def __init__(
        self,
        func: FieldLoader[PathArg] | None = None,
        /,
        *,
        ensure_parent: bool = False,
        **spec: _U[_PT.Input],
    ) -> None:
        super().__init__(
            func,
            policy={"ensure_parent": ensure_parent},
            **spec,
        )


@portlink(attach.ValidDescriptor)
class PathSpecField(ReadField[Path], ValidField[PathArg]):
    """
    Assignable descriptor that normalizes and validates `PathArg` via `PathSpec`.

    Example:
        class Config:
            source = PathGuard.SpecField(must_exists=True, resolve=True)
            output = PathGuard.SpecField(ensure_parent=True)
    """

    def __init__(
        self,
        *,
        default: PathArg | Any = ...,  # TODO: just MayNot[PathArg]
        frozen: bool = False,
        **spec_kwargs: Unpack[_PT.Input],
    ) -> None:
        self.spec_kwargs: _PT.Input = spec_kwargs
        init_kwargs: dict[str, Any] = {"frozen": frozen}
        if default is not ...:  # TODO: setdefault?
            init_kwargs["default"] = default
        super().__init__(**init_kwargs)

    def validate(self, _unit: object, value: PathArg, /) -> Path:
        return PathSpec.ok(value, **self.spec_kwargs)

    def read(self, unit: object) -> Path:
        if not self._has_val(unit) and self.default is not ...:
            validated: Path = self.validate(unit, self.default)
            self._set_val(unit, validated)
            return validated
        return super().read(unit)


class LazyModuleField[T]:  # CHECK: how well does this work?
    """Resolve and Cache 'pkg.mod:Attr' ModulePath on first access"""

    def __init__(
        self,
        fget: Callable[[Any], ModuleArg],
        *,
        call_if_callable: bool = False,
    ) -> None:
        self.fget: Callable[[Any], ModuleArg] = fget
        self.call_if_callable: bool = call_if_callable
        self.attr_name: str = reflect.funcname(fget)

    @overload
    def __get__(self, unit: None, owner: type | None) -> Self: ...
    @overload
    def __get__(self, unit: object, owner: type | None) -> T: ...
    def __get__(self, unit: Any, owner: type | None = None) -> T | Self:
        _ = owner
        if unit is None:
            return self
        _mp = ModuleSpec.ok(self.fget(unit), resolve=True, must_exists=True)
        val: T = _mp.lazy_loader(call_if_callable=self.call_if_callable)()
        setattr(unit, self.attr_name, val)  # Cache on instance dict
        return val
