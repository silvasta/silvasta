"""Collect Template for Panel Boxes"""

__all__: list[str] = [
    #
    "ROUND",
    "OPEN",
    "UP",
    "DOWN",
    "MINI",
    "MINI_UP",
    "MINI_DOWN",
    "CORNER",
    #
    "BOX_MAP",
    "load_box_table",
]


from rich.box import ROUNDED as _ROUNDED
from rich.box import Box as _Box

from ...port.event._param import Boxes

#  LINE: -- Regular -- -- - -- -- - -- -- - -- -- - -- -- - -- --


CORNER = _Box(
    "╋━┳╋\n"  # 1. Top border (cross corners, heavy T column divider)
    "┃ ┃┃\n"  # 2. Header walls & column divider
    "┣━╋┫\n"  # 3. Header divider (heavy T edges, heavy cross intersection)
    "┃ ┃┃\n"  # 4. Body walls & column divider
    "┣━╋┫\n"  # 5. Body row divider (used when show_lines=True)
    "┣━╋┫\n"  # 6. Footer divider
    "┃ ┃┃\n"  # 7. Footer walls & column divider
    "╋━┻╋\n"  # 8. Bottom border (cross corners, heavy inverted-T divider)
)
MIXED_CORNER = _Box(
    "╆━━╅\n"  # 1. Top border
    "┃  ┃\n"  # 2. Header walls
    "┃  ┃\n"  # 3. Header divider
    "┃  ┃\n"  # 4. Body walls
    "┃  ┃\n"  # 5. Body row divider
    "┃  ┃\n"  # 6. Footer divider
    "┃  ┃\n"  # 7. Footer walls
    "╄━━╃\n"  # 8. Bottom border
)

THIN_CORNER = _Box(
    ""
    "┼──┼\n"  # 1. Top border (Crosses at corners, solid horizontal)
    "│  │\n"  # 2. Header walls (Solid vertical)
    "│  │\n"  # 3. Header divider
    "│  │\n"  # 4. Body walls
    "│  │\n"  # 5. Body row divide
    "│  │\n"  # 6. Footer divider
    "│  │\n"  # 7. Footer walls
    "┼──┼\n"  # 8. Bottom border (Crosses at corners, solid horizontal)
)

ROUND: _Box = _ROUNDED


#  LINE: -- OPEN -- -- - -- -- - -- -- - -- -- - -- -- - -- --


OPEN = _Box(
    ""
    "────\n"  # 1. Top border
    "    \n"  # 2. Header walls
    "    \n"  # 3. Header divider
    "    \n"  # 4. Body walls
    "    \n"  # 5. Body row divider
    "    \n"  # 6. Footer divider
    "    \n"  # 7. Footer walls
    "────\n"  # 8. Bottom border
)

UP = _Box(
    ""
    "────\n"  # 1. Top border
    "    \n"  # 2. Header walls
    "    \n"  # 3. Header divider
    "    \n"  # 4. Body walls
    "    \n"  # 5. Body row divider
    "    \n"  # 6. Footer divider
    "    \n"  # 7. Footer walls
    "    \n"  # 8. Bottom border
)

DOWN = _Box(
    ""
    "    \n"  # 1. Top border
    "    \n"  # 2. Header walls
    "    \n"  # 3. Header divider
    "    \n"  # 4. Body walls
    "    \n"  # 5. Body row divider
    "    \n"  # 6. Footer divider
    "    \n"  # 7. Footer walls
    "────\n"  # 8. Bottom border
)


#  LINE: -- Mini -- -- - -- -- - -- -- - -- -- - -- -- - -- --


MINI = _Box(
    ""
    " ─  \n"  # 1. Top border
    "    \n"  # 2. Header walls
    "    \n"  # 3. Header divider
    "    \n"  # 4. Body walls
    "    \n"  # 5. Body row divide
    "    \n"  # 6. Footer divider
    "    \n"  # 7. Footer walls
    " ─  \n"  # 8. Bottom border
)

MINI_UP = _Box(
    ""
    " ─  \n"  # 1. Top border
    "    \n"  # 2. Header walls
    "    \n"  # 3. Header divider
    "    \n"  # 4. Body walls
    "    \n"  # 5. Body row divide
    "    \n"  # 6. Footer divider
    "    \n"  # 7. Footer walls
    "    \n"  # 8. Bottom border
)

MINI_DOWN = _Box(
    ""
    "    \n"  # 1. Top border
    "    \n"  # 2. Header walls
    "    \n"  # 3. Header divider
    "    \n"  # 4. Body walls
    "    \n"  # 5. Body row divide
    "    \n"  # 6. Footer divider
    "    \n"  # 7. Footer walls
    " ─  \n"  # 8. Bottom border
)

BOX_MAP: dict[Boxes, _Box] = {
    Boxes.CORNER: CORNER,
    Boxes.ROUND: ROUND,
    Boxes.OPEN: OPEN,
    Boxes.UP: UP,
    Boxes.DOWN: DOWN,
    Boxes.MINI: MINI,
    Boxes.MINI_UP: MINI_UP,
    Boxes.MINI_DOWN: MINI_DOWN,
}


def load_box_table() -> dict[Boxes, _Box]:
    return BOX_MAP
