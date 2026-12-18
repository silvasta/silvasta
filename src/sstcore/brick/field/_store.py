"""
Define the Access to the Storage of the Field Values

- Get Unit or Cls by _store.resolve and Create with _store.materialize

"""

__all__: list[str] = [
    "DictStore",
    "SlotStore",
    "MetaStore",
    "WeakStore",
    #
    "DICT_STORE",
    "SLOT_STORE",
    "META_STORE",
    #
    "resolve",
    "materialize",
]

from typing import Any
from weakref import WeakKeyDictionary

from ...port.attach import FieldInputs as _FI  # noqa:N814
from ...port.attach import FieldStoring, StoreMode


class DictStore:
    """Store Values on the Instance.__dict__"""

    __slots__ = ()

    def get(self, unit: object, name: str, /) -> Any:
        return unit.__dict__[name]

    def set(self, unit: object, name: str, value: Any, /) -> None:
        unit.__dict__[name] = value

    def delete(self, unit: object, name: str, /) -> None:
        del unit.__dict__[name]

    def has(self, unit: object, name: str, /) -> bool:
        return name in unit.__dict__


class SlotStore:
    """Manipulate Values via object.__*attr__ for Instance.__slots__"""

    __slots__ = ()

    def get(self, unit: object, name: str, /) -> Any:
        return object.__getattribute__(unit, name)

    def set(self, unit: object, name: str, value: Any, /) -> None:
        object.__setattr__(unit, name, value)

    def delete(self, unit: object, name: str, /) -> None:
        object.__delattr__(unit, name)

    def has(self, unit: object, name: str, /) -> bool:
        try:
            object.__getattribute__(unit, name)
            return True
        except AttributeError:
            return False


class MetaStore:
    """Own-class storage for Fields living on metaclasses"""

    __slots__ = ()

    def get(self, unit: object, name: str, /) -> Any:
        return unit.__dict__[name]

    def set(self, unit: object, name: str, value: Any, /) -> None:
        type.__setattr__(unit, name, value)

    def delete(self, unit: object, name: str, /) -> None:
        type.__delattr__(unit, name)

    def has(self, unit: object, name: str, /) -> bool:
        return name in unit.__dict__


class WeakStore:
    """Store stateful Side-table WeakKeyDictionary per field instance"""

    __slots__ = ("_data",)

    def __init__(self) -> None:
        self._data: WeakKeyDictionary[Any, Any] = WeakKeyDictionary()

    def get(self, unit: object, _name: str, /) -> Any:
        return self._data[unit]

    def set(self, unit: object, _name: str, value: Any, /) -> None:
        self._data[unit] = value

    def delete(self, unit: object, _name: str, /) -> None:
        del self._data[unit]

    def has(self, unit: object, _name: str, /) -> bool:
        return unit in self._data


DICT_STORE = DictStore()
SLOT_STORE = SlotStore()
META_STORE = MetaStore()

_STORES: dict[StoreMode, FieldStoring | type[FieldStoring]] = {
    # LATER: this as enum field on StoreMode(EnumMode)
    StoreMode.DICT: DICT_STORE,
    StoreMode.SLOT: SLOT_STORE,
    StoreMode.META: META_STORE,
    StoreMode.WEAK: WeakStore,  # class -> instantiated per field
}


def resolve(spec: _FI.StoreSpec, /) -> _FI.FieldStoreAny:
    """Provide Cached Instance or Cls for WeakStore"""
    return _STORES[StoreMode(spec)] if isinstance(spec, str) else spec


def materialize(spec: _FI.FieldStoreAny, /) -> FieldStoring:
    """Ensure Unit or Cls is created as Instance"""
    return spec() if isinstance(spec, type) else spec
