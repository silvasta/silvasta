"""
Preset for fire.Fire

---
"""

__all__: list[str] = [
    "Inferno",
    "prepare_task",
    "Ember",
    "FireSpec",
    "FireDTO",
    "FireGate",
    "FireTag",
    "FireTypes",
]

from ._data import FireDTO, FireGate, FireSpec, FireTag, FireTypes
from ._ember import Ember
from ._engine import Inferno, prepare_task
