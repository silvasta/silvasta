"""
Define the Shape of the Core Register

- 1 Interface for _Any type of Vaults -> enable independent data handling

                                  DependencyLevel.sstcore.port[0.5]
"""

__all__: list[str] = [
    "Register",
    "RegisterCore",
    # primitives
    "ListRegister",
    "TupleRegister",
    "DictRegister",
    # extensions
    "MixinRegister",
    "FuncRegister",
    ## bisect
    "BisectRegister",
    "BoundaryPolicy",
    "InsertPolicy",
    "BisectDTO",
    #
    "RegistryTypes",
]

import enum as _enum
import typing as _typing
from typing import Any as _Any
from typing import Protocol as _Protocol

from . import zero as _z
from .solid import PolicyEnum as _PolicyEnum
from .zero import _T


class RegisterCore[Item, Vault: _RT.Vault, K: _T.Hash = _Any](_Protocol):
    # TASK: combine this again with Register!
    # - pydantic mix worked but is long-term inefficiant
    # - use full registry here, adapt to other setups with other strategy
    """Dunder-safe Vault protocol (e.g. Pydantic)"""

    vault: Vault
    policy: VaultPolicy

    def add(self, data: Item | Vault, /) -> Vault:
        """Extend vault by Items, get removed files back"""

    def clear(self, query: _RT.Selector[Item] | None = None, /) -> Vault:
        """Remove all Items or remove filtered  by identifier"""

    def find(self, query: _RT.Selector[Item], /) -> Vault:
        """Provide 0..N items that match the item identifier"""

    def count(self, query: _RT.Selector[Item], /) -> int:
        """How many items match the item identifier?"""

    @_typing.overload
    def __getitem__(self, query: int) -> Item: ...
    @_typing.overload
    def __getitem__(self, query: _RT.Vaulting) -> Vault: ...
    @_typing.overload
    def __getitem__(self, query: K) -> Item: ...
    def __getitem__(self, query: _RT.Selector[Item]) -> Item | Vault:
        """Insert Selector and Extract Values from Vault"""

    def __setitem__(self, query: _RT.Selector[Item], value: _Any):
        """Insert Selector and Value to Update the Vault"""

    def __len__(self) -> int:
        """How many items are in the vault?"""

    def __contains__(self, target: Item) -> bool:
        """Is the target item already member?"""


class Register[Item, Vault: _RT.Vault, K: _T.Hash = _Any](
    RegisterCore[Item, Vault, K], _Protocol
):
    """Define the Shape of the General Iterable Register"""

    def __iter__(self) -> _T.Iter:
        """Provide values of all items"""

    def keys(self) -> _T.Iter[K]:
        """Provide identity keys of all items"""


class VaultPolicy(_PolicyEnum):
    """On Conflict Strategy - Index and Default start on Zero"""

    RAISE = _enum.auto()
    SKIP = _enum.auto()
    MERGE = _enum.auto()


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class ListRegister[Item, K: _T.Hash = _Any](
    Register[Item, list[Item], K], _Protocol
):
    """Establish the Register with a List of Items"""


class TupleRegister[Item](Register[Item, _T.Tuple[Item]], _Protocol):
    """Establish the Register with Tuples"""


class DictRegister[Item, K: _T.Hash](
    Register[Item, dict[K, Item], K], _Protocol
):
    """Establish the Register with a Dict of Items"""


#  LINE: -- Extensions -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class FuncRegister[Item: _T.Call](_Protocol):
    """Extend the Register for Functions (LATER: and Functors)"""

    def attach(self) -> _T.Call[[Item], Item]:
        """Register new member by Decorator"""


class MixinRegister[S](TupleRegister[_T.Mixin], _Protocol):
    # TODO: check forge.compose.SLOT
    """Provide a stable Container for Compositiions"""

    @property
    def mixins(self) -> tuple[S, ...]:
        """Provide the Stored Components ready for Mixing"""


#  LINE: -- ongoing bisect project -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class BisectRegister[Item, DTO: BisectDTO](
    Register[Item, list[Item]], _Protocol
):
    """Define the Register with sort-and-read bisect access"""

    dto: DTO


class BisectDTO[ThreshT: int | float](_Protocol):
    """Define the Shape of the BisectDTOs"""

    @property
    def threshold(self) -> ThreshT:
        """The value for the sorting"""

    @property
    def label(self) -> str:
        """Present the Item in 1 sentence"""

    def key(self) -> ThreshT:
        """Extract the sorting value from the Self-DTO"""


class BisectPolicyBase(_PolicyEnum):
    """Build Namespace for PolicyDescriptor"""


class InsertPolicy(BisectPolicyBase):
    # TODO: explain maybe in implementation
    """
    Dictate behavior for inserting threshold that already exists

    - ALLOW_LEFT: Place new duplicate BEFORE existing ones
    - ALLOW_RIGHT: Place new duplicate AFTER existing ones
    - OVERWRITE: Replace the existing data at the threshold (left)
    - RAISE: Throw ValueError on duplicated insertion
    """

    OVERRIDE = _enum.auto()
    RAISE = _enum.auto()
    ALLOW_LEFT = _enum.auto()
    # WARN: check again how to keep this safe
    ALLOW_RIGHT = _enum.auto()


class BoundaryPolicy(BisectPolicyBase):
    # TODO: explain maybe in implementation
    """
    Dictate mathematical boundaries during lookup

    - INCLUSIVE (>=) bisect_RTight: Evaluate to its own tier for exact match
    - EXCLUSIVE (>) bisect_left: Fall back to the previous tier for exact match
    """

    INCLUSIVE = _enum.auto()
    EXCLUSIVE = _enum.auto()


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class RegistryTypes(metaclass=_z.LockedClsMeta):
    """Collect all Types of the Registry Pipeline"""

    type Key = str
    type Index = int | slice
    type Selector[T] = (
        RegistryTypes.Key
        | RegistryTypes.Index
        | _T.Predicate[T]
        | tuple[_Any, ...]
        | _T.Hash
    )
    type Vaulting = slice | _T.Predicate | _T.Tuple

    type Vault = _T.Seq | _T.Map
    type TypedVault[T] = list[T] | _T.Tuple[T] | dict[_Any, T]


_RT = RegistryTypes
