"""
Define the Atomic Components of the Fields

- NamedField: root

- WriteField: __set__
- ReadField: __get__
- DeleteField: __del__
- ReadOnlyField: raise
                                                 DependencyLevel[1]
"""

__all__: list[str] = [
    "NamedField",
    "BaseField",
    "WriteField",
    "ReadOnlyField",
    "ReadField",
    "DeleteField",
]

from typing import Any, ClassVar, Never, Self, overload
from typing import Unpack as _U  # noqa:N814

from ...port import attach
from ...port.empty import VOID, MayBe, MayNot
from ...port.link import portlink
from ...port.primitives import Kwargs
from .. import reflect
from . import _store
from ._raise import FieldRaiser
from ._store import DICT_STORE

_FI = attach.FieldInputs

# TASK: from port.primitives._field:
# class KeyedField[K, V, R](NamedField):
#     def _data(self, target) -> MutableMapping[K, V]: ...
#     def _key(self, target) -> K: ...
#     def _apply(self, value: V, target) -> R: ...
#     # __getitem__/__setitem__/__contains__/__get__ as in port._Field


@portlink(attach.NamedDescriptor)
class NamedField:
    """Provide Name for all Fields"""

    raiser: type[FieldRaiser] = FieldRaiser

    def __set_name__(self, owner: MayBe[type], name: str) -> None:
        # CHECK: FieldDecorator may call __set_name__(VOID, ...) early
        if isinstance(owner, type):
            self.owner: type = owner
        self.public_name: str = name
        self.private_name: str = f"_{name}"

    def __repr__(self) -> str:  # LATER: use __format__ for multiline
        return f"{self}[\n{Kwargs.vars(self):nv}\n]"

    def __str__(self) -> str:  # LATER: something about store?
        name: str = getattr(self, "public_name", "FIELD")
        return f"{reflect.clsname(self)}.{name}"


@portlink(attach.NamedDescriptor)
class BaseField(NamedField):
    """Manage default, frozen and Storage, auto-upgrade to MetaStore on metas"""

    _store_spec: ClassVar[_FI.FieldStoreAny] = _store.DICT_STORE

    def __init_subclass__(
        cls, *, store: MayNot[_FI.StoreSpec] = None, **kwargs
    ) -> None:
        super().__init_subclass__(**kwargs)
        if store is not None:
            cls._store_spec: _FI.FieldStoreAny = _store.resolve(store)

    def __init__(self, **tkw: _U[_FI.Base]):
        self.default: Any = tkw.get("default", VOID)
        self.frozen: bool = tkw.get("frozen", False)
        raw_store: MayNot[_FI.StoreSpec] = tkw.get("store")
        spec: _FI.FieldStoreAny = (
            _store.resolve(raw_store)
            if raw_store is not None
            else self._store_spec
        )
        self._store: attach.FieldStoring = _store.materialize(spec)
        super().__init__()

    def __set_name__(self, owner: MayBe[type], name: str) -> None:
        super().__set_name__(owner, name)
        if self._store is DICT_STORE and reflect.types.is_metaclass(owner):
            self._store: _store.MetaStore = _store.META_STORE

    def _get_val(self, unit: object, /) -> Any:
        return self._store.get(unit, self.private_name)

    def _set_val(self, unit: object, value: Any, /) -> None:
        self._store.set(unit, self.private_name, value)

    def _del_val(self, unit: object, /) -> None:
        self._store.delete(unit, self.private_name)

    def _has_val(self, unit: object, /) -> bool:
        return self._store.has(unit, self.private_name)


@portlink(attach.WriteDescriptor)
class WriteField[FieldT](BaseField):
    """Enforce frozen, write-once guard and persist values via store"""

    def __set__(self, unit: object, value: FieldT) -> None:
        self.write(unit, value)

    def write(self, unit: object, value: FieldT, /) -> None:
        if self.frozen and self._has_val(unit):
            raise self.raiser.ReadOnly(self, unit)
        self._set_val(unit, value)


class ReadOnlyField(BaseField):
    """Block __set__ and __delete__"""

    def __set__(self, unit: object, value: Never) -> Never:
        raise self.raiser.ReadOnly(self, unit, value=value)

    def __delete__(self, unit: object) -> Never:
        raise self.raiser.ReadOnly(self, unit, attr=self.public_name)


@portlink(attach.ReadDescriptor)
class ReadField[FieldT](BaseField):
    """Dispatch Unit/Owner and resolve stored value with default or Raise"""

    @overload
    def __get__(self, unit: None, owner: MayNot[type]) -> Self: ...
    @overload
    def __get__(self, unit: object, owner: MayNot[type]) -> FieldT: ...
    def __get__(
        self, unit: MayNot[object], owner: MayNot[type] = None
    ) -> FieldT | Self:
        _ = owner
        return self if unit is None else self.read(unit)

    def read(self, unit: object) -> FieldT:
        if not self._has_val(unit):
            if self.default is not VOID:
                return self.default
            raise self.raiser.ReadMissing(self, unit)
        return self._get_val(unit)


@portlink(attach.DeleteDescriptor)
class DeleteField(BaseField):
    """Remove stored value if present, no-op when unset"""

    def __delete__(self, unit: object) -> None:
        self.remove(unit)

    def remove(self, unit: object) -> None:
        if self._has_val(unit):
            self._del_val(unit)
