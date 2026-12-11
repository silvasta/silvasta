"""
Generate Simple Tree with Nodes that have Branches

- SimpleTreeNode: Provide basic layout
                                                       DependencyLevel[0]
"""

__all__: list[str] = [
    "SimpleTreeNode",
]


# TODO: check MroTree in brick.labor.mro


from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Self

from ...port.link import portlink
from ...port.tree import SimpleTree


@portlink(SimpleTree)
@dataclass(frozen=True)
class SimpleTreeNode:  # NEXT: generate SimpleTree
    name: str
    id: str | None = None
    branches: Sequence[Self] = field(default_factory=list)

    @property
    def display_label(self) -> str:
        return self.name

    @property
    def identifier(self):
        return self.id
