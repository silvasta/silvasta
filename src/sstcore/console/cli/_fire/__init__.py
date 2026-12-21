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

from ._ember import Ember
from ._fire import FireDTO, FireGate, FireSpec, FireTag, FireTypes
from ._inferno import Inferno, prepare_task
