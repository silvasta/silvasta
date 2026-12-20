"""
Prepare the Commands and Views for the Terminal Interface

- Fire: Derive from Ember to launch Functions with Inferno
"""

from . import _fire
from ._fire import *

__all__: list[str] = [
    *_fire.__all__,
]
