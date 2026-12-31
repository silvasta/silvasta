"""
The Main Parts for Application

- FormatMixin: ...
- addfmt: class-decorator

            DependencyLevel.sstcore.port.primitives.format[0.1.0:4]
"""

__all__: list[str] = [
    "FormatMixin",
    "addfmt",
]


from collections.abc import Callable
from typing import Any, ClassVar, overload
from typing import Unpack as _U  # noqa:N814

from ...empty import MayNot
from ._define import FormatBase, FormatFrame
from ._func import _RenderInput, render_format_spec
from ._spec import FORMAT_GATE, FormatGate, FormatSpec


class FormatMixin(FormatBase):
    """Shared __format__ Mixin: Implement joins() or format_body()"""

    __slots__ = ()

    icon: Any = "◈"
    sep: Any = ", "
    format_gate: ClassVar[FormatGate] = FORMAT_GATE
    format_frame: ClassVar[MayNot[FormatFrame]] = None

    @property
    def joined(self) -> str:
        """Render bare joined content (equivalent to `f'{self:b}'`)."""
        return self.__format__("b")

    def __str__(self) -> str:
        return self.__format__("")

    def __format__(self, spec: str, /) -> str:
        return render_format_spec(self, spec)


class FmtInput(_RenderInput, total=False, closed=True):
    icon: str
    sep: str
    str_spec: str
    repr_spec: str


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

    def format_inject(target: C, /) -> C:
        _vars = vars(target)

        _temp_workaround(target)

        if "icon" in tkw:
            target.icon = tkw["icon"]  # ty:ignore

        if "sep" in tkw:
            setattr(target, "sep", tkw["sep"])  # noqa:B010

        if "gate" in tkw or not hasattr(target, "format_gate"):
            target.format_gate = tkw.get("gate", FORMAT_GATE)  # ty:ignore

        if "frame" in tkw and "format_frame" not in _vars:
            setattr(target, "format_frame", tkw["frame"])  # noqa:B010

        if "__format__" not in _vars:
            target.__format__ = render_format_spec  # ty:ignore

        if "str_spec" in tkw and "__str__" not in _vars:
            target.__str__ = FormatSpec.dunder("__str__", tkw["str_spec"])  # ty:ignore

        if "repr_spec" in tkw and "__repr__" not in _vars:
            target.__repr__ = FormatSpec.dunder("__repr__", tkw["repr_spec"])  # ty:ignore

        return target

    return format_inject if cls is None else format_inject(cls)


def _temp_workaround(target):  # REMOVE: when resolved
    # NOTE: installed after some fails for Enums on _is_formattable_
    try:
        target._is_formattable_ = True
    except Exception as error:  # IDEA: make entire pipeline here more safe?
        from loguru import logger

        logger.error(
            f"Failed to inject: target._is_formattable_ for {type(target)}::{target!r}, {error=}"
        )
