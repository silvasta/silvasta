"""
The Main Parts for Application

- FormatMixin: ...
- addfmt: class-decorator

"""

__all__: list[str] = [
    "addfmt",
    "FormatMixin",
]


from collections.abc import Callable
from typing import Any, ClassVar, overload
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ._func import FormatBase, render
from ._spec import FORMAT_GATE, FormatFrame, FormatGate


class FormatMixin(FormatBase):
    """Shared __format__ Mixin: subclasses implemente joins() or format_body()"""

    __slots__ = ()

    icon: Any = "◈"
    sep: Any = ", "
    format_gate: ClassVar[FormatGate] = FORMAT_GATE
    format_frame: ClassVar[FormatFrame | None] = None

    @property
    def joined(self) -> str:
        """Render bare joined content (equivalent to `f'{self:b}'`)."""
        return self.__format__("b")

    def __str__(self) -> str:
        return self.__format__("")

    def __format__(self, spec: str, /) -> str:
        return render(self, spec)


def _bind_format_dunder(name: str, default_spec: str) -> Callable[[Any], str]:
    def _method(self: Any) -> str:
        return self.__format__(default_spec)

    _method.__name__ = name
    _method.__qualname__ = name
    return _method


class FmtInput(TypedDict, total=False, closed=True):
    icon: str
    sep: str
    gate: FormatGate
    frame: FormatFrame
    str_spec: str | None
    repr_spec: str | None


@overload
def addfmt[C: type](cls: C, /) -> C: ...
@overload
def addfmt[C: type](
    cls: None = None, /, **tkw: _U[FmtInput]
) -> Callable[[C], C]: ...


def addfmt[C: type](
    cls: C | None = None, /, **tkw: _U[FmtInput]
) -> C | Callable[[C], C]:
    """Attach universal __format__ to class without altering its MRO"""
    icon: str | None = tkw.get("icon")
    sep: str | None = tkw.get("sep")
    gate: FormatGate = tkw.get("gate", FORMAT_GATE)
    frame: FormatFrame | None = tkw.get("frame")
    str_spec: str | None = tkw.get("str_spec", "")
    repr_spec: str | None = tkw.get("repr_spec")

    def inject(target: C) -> C:
        _vars = vars(target)

        _temp_workaround(target)

        if icon is not None:
            target.icon = icon  # ty:ignore

        if sep is not None:
            setattr(target, "sep", sep)  # noqa:B010

        if "format_gate" not in _vars:
            target.format_gate = gate  # ty:ignore

        if frame is not None and "format_frame" not in _vars:
            setattr(target, "format_frame", frame)  # noqa:B010

        if "__format__" not in _vars:
            target.__format__ = render  # ty:ignore

        if str_spec is not None and "__str__" not in _vars:
            setattr(target, "__str__", _bind_format_dunder("__str__", str_spec))  # noqa:B010

        if repr_spec is not None and "__repr__" not in _vars:
            target.__repr__ = _bind_format_dunder("__repr__", repr_spec)  # ty:ignore

        return target

    return inject if cls is None else inject(cls)


def _temp_workaround(target):  # REMOVE: when resolved
    # NOTE: installed after some fails for Enums on _is_formattable_
    try:
        target._is_formattable_ = True
    except Exception as error:  # IDEA: make entire pipeline here more safe?
        from loguru import logger

        logger.error(
            f"Failed to inject: target._is_formattable_ for {type(target)}::{target!r}, {error=}"
        )
