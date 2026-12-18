"""
Create Interface for quick Selection from List, Dict or Tuple

-
"""

__all__: list[str] = [
    "ColoredIcon",
    "Entries",
    "ItemView",
    "LabelFormatter",
    "ListSelectorApp",
    "SelectableIcon",
    "SelectableItem",
    "SelectorEntry",
    "SelectorItems",
]

from collections.abc import Callable, Iterable, Iterator, Mapping
from typing import Any, NamedTuple, Self, TypeIs
from typing import Unpack as _U  # noqa:N814

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header, Label, ListItem, ListView
from typing_extensions import TypedDict

from ...brick import reflect
from ...port.empty import MayNot
from ...port.primitives import ClsField
from ...port.represent import Stringable

# TASK: check what can be generalized

#  LINE: -- Input and Types -- -- - -- -- - -- -- - -- -- - -- -- - -- --

type LabelFormatter[T] = Callable[[T], str]
type SelectorItems[T] = Mapping[T, str] | Iterable[T]
type Entries[T] = list[SelectorEntry[T]]


class _TaskInput(TypedDict, total=False):
    multi_select: bool


class _FormatterInput[T](TypedDict, total=False):
    formatter: LabelFormatter[T]


class ColoredIcon(NamedTuple):
    icon: str
    style: str


#  LINE: -- Bricks -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class SelectableIcon:
    YES = ColoredIcon(icon="◉", style="bold green")
    NO = ColoredIcon(icon="◯", style="dim")

    @classmethod
    def match(cls, selected: bool) -> str:
        return _rich_colorize(*(cls.YES if selected else cls.NO))


def _rich_colorize(target, color="bold cyan", /):  # LATER: move to more general
    return f"[{color}]{target}[/]" if color else target


class SelectableItem(ListItem):
    """Format Label for display and provide selcted Index"""

    def __init__(self, label: str, index: int) -> None:
        # AI: here is maybe an issue with the bare label,index
        super().__init__()
        self.label: str = label
        self.index: int = index
        self.is_selected: bool = False

    def set_status(self, selected: bool, /) -> Self:
        if self.is_selected == selected:
            return self
        self.is_selected = selected
        if self.is_mounted:
            self.update_display()
        return self

    def toggle(self) -> Self:
        return self.set_status(not self.is_selected)

    def set_on(self) -> Self:
        return self.set_status(True)

    def set_off(self) -> Self:
        return self.set_status(False)

    def compose(self) -> ComposeResult:
        yield Label(self.format_label())

    def format_label(self) -> str:
        """Format Label text based on selection state"""
        # AI: although the SelectableIcon is what looks wrong...
        return f"{SelectableIcon.match(self.is_selected)} {self.label}"

    def update_display(self) -> None:
        """Refresh Label text based on selection state"""
        self.query_one(Label).update(self.format_label())


class ItemView[I: ListItem = SelectableItem](NamedTuple):
    data: ListView
    item: MayNot[ListItem]

    def __bool__(self):
        return self.narrows(self.item)

    @property
    def ensured(self) -> I:
        """Enforce Narrowed Type Lookup"""
        if self.narrows(self.item):
            return self.item
        raise LookupError(f"Failed {type(self.item)}: {self!r}")

    def siblings(self) -> Iterator[I]:
        """Yield all other ListView items that fulfill Type"""
        for child in self.data.children:
            if self.narrows(child) and child is not self.item:
                yield child

    @classmethod
    def snap(cls, app: App, /) -> Self:
        """Snapshot current App state as ItemView"""
        data: ListView = app.query_one(ListView)
        child: MayNot[ListItem] = data.highlighted_child
        item: MayNot[I] = child if cls.narrows(child) else None
        return cls(data, item)

    @staticmethod
    def narrows(target, /) -> TypeIs[I]:
        """Subhook for Setting custom ListItem"""
        return isinstance(target, SelectableItem)


class _SelectorEntryData[T](NamedTuple):
    """Define Members and unlock __new__"""

    target: T
    label: str


class SelectorEntry[T: Stringable](_SelectorEntryData[T]):
    def __new__(cls, target: T, item: T, /) -> Self:
        """Ensure active formatter is applied to label"""
        return tuple.__new__(cls, (target, cls.formatter[cls](item)))

    @ClsField[LabelFormatter[T]]
    def formatter(item: T) -> str:  # noqa:N805 - no self binding
        return (
            item if isinstance(item, str) else reflect.objname(item, f"{item}")
        )

    @classmethod
    def mapped(cls, items: Mapping[T, Any]) -> list[Self]:
        return [cls(key, label) for key, label in items.items()]

    @classmethod
    def iterated(cls, items: Iterable[T]) -> list[Self]:
        return [cls(item, item) for item in items]

    @classmethod
    def collect(
        cls, items: SelectorItems[T], **tkw: _U[_FormatterInput]
    ) -> list[Self]:
        if not isinstance(items, (str, bytes)):
            if formatter := tkw.get("formatter"):
                # CHECK: if desired before usage in multiple selector calls: overwrites for entire class
                cls.formatter[cls] = formatter
            match items:
                case Mapping():
                    return cls.mapped(items)
                case Iterable():
                    return cls.iterated(items)
        raise TypeError(f"Expected Collection of Items, not {type(items)=}")


class ListSelectorApp[T](App[list[T]]):
    """Display flat List in transient app and return Selected Items"""

    BINDINGS = [
        Binding("j", "cursor_down", "Down"),
        Binding("k", "cursor_up", "Up"),
        Binding("space", "toggle_select", "Select Item"),
        Binding("enter", "submit", "Submit Selection"),
        Binding("escape", "quit_without_selection", "Cancel"),
        Binding("q", "quit_without_selection", "Quit"),
    ]

    class Input[F](_TaskInput, _FormatterInput[F], total=False, closed=True):
        """Define the Kwargs for Init"""

    def __init__(self, items: SelectorItems[T], **tkw: _U[Input]):
        """
        Normalize Input to Dict like: [Key = ID] and [Value = Label]

        - Lists and Sets use 1 Item for Both: ID and label

        """
        super().__init__()
        self.multi_select: bool = tkw.get("multi_select", False)
        self.selected_idx: dict[int, None] = {}  # LATER: allow custom sorting
        # AI: just forward kwargs, SelectorEntry.collect knows what to extract
        self.entries: Entries[T] = SelectorEntry.collect(items, **tkw)

    def toggle_single_item_status(self, view: ItemView) -> None:
        """Set Item selection status and unset all others"""
        self.selected_idx.clear()
        for child in view.siblings():
            child.set_off()
        self.toggle_multi_item_status(view)

    def toggle_multi_item_status(self, view: ItemView) -> None:
        """Invert Item selection status, update indicies"""
        if view.ensured.toggle().is_selected:
            self.selected_idx[view.ensured.index] = None
        else:
            self.selected_idx.pop(view.ensured.index, None)

    def fetch_indexed(self) -> list[T]:
        """Apply Selection of Labels to get Targets"""
        return [self[idx] for idx in self.selected_idx]

    def __getitem__(self, index: int) -> T:
        """Provide the Target of the Entry for the Index"""
        return self.entries[index].target

    def fetch_at_curser(self) -> list[T]:
        """Use Item under Cursor as fallback if No Selection"""
        return (
            [self[view.ensured.index]] if (view := ItemView.snap(self)) else []
        )

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        rows: list[SelectableItem] = [
            SelectableItem(label=label, index=idx)
            for idx, (_, label) in enumerate(self.entries)
        ]
        yield ListView(*rows, id="selection_list")
        yield Footer()

    #  LINE: -- Actions -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def on_mount(self) -> None:
        self.title: str = [
            "Select Item [Single-Select]",
            "Select Items [Multi-Select]",
        ][int(self.multi_select)]

    def on_list_view_selected(self, _event: ListView.Selected) -> None:
        """Fired natively by ListView when Enter is pressed."""
        self.action_submit()

    def action_cursor_down(self) -> None:
        """Vim 'j': Route down navigation to the ListView."""
        self.query_one(ListView).action_cursor_down()

    def action_cursor_up(self) -> None:
        """Vim 'k': Route up navigation to the ListView."""
        self.query_one(ListView).action_cursor_up()

    def action_toggle_select(self) -> None:
        """Spacebar: Toggle the selection state of the highlighted item."""
        if view := ItemView.snap(self):
            if self.multi_select:
                self.toggle_multi_item_status(view)
            else:
                self.toggle_single_item_status(view)

    def action_submit(self) -> None:
        """Key Enter: Finish Selection and provide Result"""
        self.exit(self.fetch_indexed() or self.fetch_at_curser())

    def action_quit_without_selection(self) -> None:
        """Escape/q: Close without result"""
        self.exit(result=[])
