"""
Define the Shape of the Core Register

- 1 Interface for _Any type of Vaults -> enable independent data handling

                                    DependencyLevel.sstcore.port[2]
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

import collections.abc as _cabc
import enum as _enum
import typing as _typing
from typing import Any as _Any

from ._types import RegistryTypes
from ._types import Types as _T  # noqa:N814
from .solid import PolicyEnum as _PolicyEnum

_RT = RegistryTypes


class RegisterCore[Item, Vault: _RT.Vault, K: _cabc.Hashable = _Any](
    _typing.Protocol
):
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


class Register[Item, Vault: _RT.Vault, K: _cabc.Hashable = _Any](
    RegisterCore[Item, Vault, K], _typing.Protocol
):
    """Define the Shape of the General Iterable Register"""

    def __iter__(self) -> _cabc.Iterator[_Any]:
        """Provide values of all items"""

    def keys(self) -> _cabc.Iterator[K]:
        """Provide identity keys of all items"""


class VaultPolicy(_PolicyEnum):
    """On Conflict Strategy - Index and Default start on Zero"""

    RAISE = _enum.auto()
    SKIP = _enum.auto()
    MERGE = _enum.auto()


### -- - -- -- -- - -- -- -- - -- -- -- - -- -- -- - -- -- -- - -- -- --
### Level 1 Mixins
### -- - -- -- -- - -- -- -- - -- -- -- - -- -- -- - -- -- -- - -- -- --


class ListRegister[Item, K: _cabc.Hashable = _Any](
    Register[Item, list[Item], K], _typing.Protocol
):
    """Establish the Register with a List of Items"""


class TupleRegister[Item](Register[Item, _RT.Tuple[Item]], _typing.Protocol):
    """Establish the Register with Tuples"""


class DictRegister[Item, K: _cabc.Hashable](
    Register[Item, _RT.Dict[K, Item], K], _typing.Protocol
):
    """Establish the Register with a Dict of Items"""


#  LINE: -- Extensions -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class FuncRegister[Item: _cabc.Callable](_typing.Protocol):
    """Extend the Register for Functions (LATER: and Functors)"""

    # AI: so far no specific implementation, just the ErrorRegistry

    def attach(self) -> _cabc.Callable[[Item], Item]:
        """Register new member by Decorator"""


class MixinRegister[S: _T.Slot](TupleRegister[_T.Mixin], _typing.Protocol):
    """Provide a stable Container for Compositiions"""

    # TODO: check forge.compose.SLOT

    @property
    def mixins(self) -> tuple[S, ...]:
        """Provide the Stored Components ready for Mixing"""


#  LINE: -- ongoing bisect project -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class BisectRegister[Item, DTO: BisectDTO](
    Register[Item, list[Item]], _typing.Protocol
):
    """Define the Register with sort-and-read bisect access"""

    dto: DTO


class BisectDTO[ThreshT: int | float](_typing.Protocol):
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
