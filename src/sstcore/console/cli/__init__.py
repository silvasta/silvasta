"""
Prepare the Commands and Views for the Terminal Interface

...
"""

from ._scroll import safe_typer

__all__: list[str] = [
    "safe_typer",
    # TODO: PrintOption
]
