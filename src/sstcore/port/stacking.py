"""
Define the Shape of the Stacking Pipeline

- Repeated Dot-Access on Callables to stack Modifications

                             DependencyLevel.sstcore.port.link[0:1]
"""

__all__: list[str] = [
    "StackingLayer",
    "StackingCore",
    # run
    "StackingState",
    "RunningStack",
    # definitions
    "LayerMode",
    "StackApplicator",
    "StackTypes",
]


# TODO: make all imports _private


# NEXT: explain *View
from collections.abc import ItemsView, KeysView, ValuesView
from enum import Enum, auto
from typing import Any, Protocol, Self, runtime_checkable

from .zero import _T, LockedClsMeta


class LayerMode(Enum):
    """Govern StackLayer Behaviour"""

    SINGLE = auto()
    MULTI = auto()
    COMBO = auto()


@runtime_checkable
class StackApplicator[**In, ValueT, Out](Protocol):
    """Generate Result from collected Stacks applied to Input"""

    def __call__(
        self,
        state: _ST.Accumulated[ValueT],
        *args: In.args,
        **kwargs: In.kwargs,
    ) -> Out:
        """Accept Dict with current Values"""


class StackingLayer[ValueT](Protocol):
    """Collect Attributes for 1 Stacking Table"""

    @property
    def name(self) -> str:
        """Given string Representation"""

    @property
    def mode(self) -> LayerMode:
        """LayerMode that defines stacked Narrowing"""

    def __contains__(self, target: ValueT, /) -> bool:
        """Is the Item Stacking Member? (Value/Callable->Value)"""

    def __getitem__(self, key: str) -> ValueT:
        """Provide the (Value/Callable->Value) with given Name"""

    def __len__(self) -> int:
        """How many (Value/Callable->Value)s?"""

    def __iter__(self) -> _T.StrIter:
        """Yield all (Value/Callable->Value)s"""

    def keys(self) -> KeysView[str]:
        """Provide all Names, able to identify values"""

    def values(self) -> ValuesView[ValueT]:
        """Provide all (Value/Callable->Value)s"""

    def items(self) -> ItemsView[str, ValueT]:
        """Provide all Paris of: (Name, (Value/Callable->Value))"""


class StackingCore[**In, ValueT, Out](StackingLayer[ValueT], Protocol):
    """The Executing Core - Connect Layers and Runtime State"""

    @property
    def layers(self) -> _ST.Map[StackingLayer[ValueT]]:  # LATER: field
        """Store Mapping with Source Layer"""

    def schema(self) -> dict[str, list[str]]:
        """Generate Layer Mapping as SSoT for Stub typing"""

    @property
    def source_map(self) -> _ST.Map[str]:  # LATER: field
        """Store Mapping linking Attributes back to Source Layer"""

    @property
    def call(self) -> StackApplicator[In, ValueT, Out]:  # LATER: field
        """Collect and Provide Application Function"""

    def merge_layer(self) -> _ST.LayerData[ValueT]:
        """Combine multiple StackLayer to Mapping for StackCore"""

    def __getattr__(self, name: str) -> RunningStack:
        """Launch Initial State for repeated Access"""


class StackingState[ValueT](Protocol):
    """Rebuild Immutable State on every hop"""

    @property
    def selected(self) -> dict[str, list[ValueT]]:
        """All already Stacked Values"""

    @property
    def locked_layers(self) -> frozenset[str]:
        """Exhausted Stacking Layers (1 for single or All for multi)"""

    @property
    def used_value_ids(self) -> frozenset[int]:
        """Exhausted Stacking Layer Attributes"""

    def evolve(self, layer: str, value: Any, mode: LayerMode) -> Self:
        """Create new State with updated Constraints"""


class RunningStack[**In, ValueT, Out](Protocol):
    """The Running Engine - Update State while hopping forward"""

    @property
    def state(self) -> StackingState[ValueT]:
        """Immutable current State"""

    def __getattr__(self, name: str) -> Self:
        """Provide Stack Attributes by Dot-Access"""

    def __call__(self, *args: In.args, **kwargs: In.kwargs) -> Out:
        """Apply the Accumulated Stacking Attributes"""


class StackTypes(metaclass=LockedClsMeta):
    """Types for Stacking Pipeline"""

    type Map[ValueT] = _T.Map[str, ValueT]
    type StackData[ValueT] = ValueT | _T.Factory[ValueT]
    type LayerData[ValueT] = StackTypes.Map[StackTypes.StackData[ValueT]]

    type Accumulated[ValueT] = dict[str, list[ValueT]]


_ST = StackTypes
