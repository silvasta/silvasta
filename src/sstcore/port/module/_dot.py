"""
Support Handling of Python package.module:Object Paths

- DotPath: 'string.separated.with.dots'

                           DependencyLevel.sstcore.port.module[0.2:XXX]
"""

__all__: list[str] = [
    "DotStr",
    "DotPath",
]


from typing import ClassVar
from typing import Self as _Self
from typing import Unpack as _U  # noqa:N814

from .._types import _T
from ..primitives.format import (
    FormatBase,
    FormatGate,
    FormatSpec,
    _fmt,
    render_format_spec,
)
from ._define import _MI, DOT_GATE, ModuleRaiser

type DotStr = DotPath | str


class DotPath(FormatBase, str):
    """Validate dotted Python identifier path (like pkg.mod or .sub.mod)"""

    __slots__ = ()
    icon: ClassVar[str] = "·"
    sep: ClassVar[str] = ", "
    format_gate: ClassVar[FormatGate] = DOT_GATE

    def __new__(cls, target: str, /, **tkw: _U[_MI.RelativeOk]) -> _Self:
        """Confirm input and create ...valid.dot.path (leading dots on flag)"""
        if target and not cls.accepts(target, **tkw):
            raise ModuleRaiser.invalid_dot(target)
        return super().__new__(cls, target)

    def __truediv__(self, sub: str) -> _Self:
        """Concat [DotPath("my.path") / "extra.path"] -> [my.path.extra.path]"""
        if not self.accepts(sub, allow_relative=False):
            raise ModuleRaiser.invalid_segment(self, repr(sub))
        concat: str = f"{self}.{sub}" if self else sub
        return type(self)(concat, allow_relative=self.is_relative)

    @staticmethod
    def accepts(target: str, /, *, allow_relative=False) -> bool:
        """Is the Target a legal dotted Python identifier Path?"""
        if path := target.lstrip(".") if allow_relative else target:
            return all(_fmt.string_ok(part) for part in path.split("."))
        return False

    def __repr__(self) -> str:
        """Distinguish DotPath from plain str in logs and tracebacks."""
        return self.__format__("c")  # -> DotPath[· | a.b.c]
        # Alternative if you prefer eval-able repr:
        # return f"{type(self).__name__}({super().__repr__()})"

    def __format__(self, spec: str, /) -> str:
        """Route valid FormatGate specs to primitives.format; fallback to str."""
        if spec and self.format_gate.accepts(spec):
            return render_format_spec(self, spec)
        return super().__format__(spec)

    def format_body(self, spec: FormatSpec, /) -> str | _T.StrIter:
        """Support :v metadata, :t leaf segment, and ;sep segment joining."""
        if spec.verbose:
            yield repr(str(self))
            if self.is_relative:
                yield f"depth={self.depth}"
            yield f"parts={len(tuple(self.parts))}"
            return
        if spec.title:
            return tuple(self.parts)[-1] if self else ""
        if spec.sep is not None:
            return f"{'.' * self.depth}{spec.sep.join(self.parts)}"
        return str(self)

    @property
    def parts(self) -> _T.Iter[str]:
        """Identifier segments with leading dots stripped"""
        if path := self.lstrip("."):
            yield from path.split(".")

    @property
    def depth(self) -> int:
        """Relative Degree: Number of leading dots (0 for absolute paths)"""
        return len(self) - len(self.lstrip("."))

    @property
    def is_relative(self) -> bool:  # noqa:D102
        return self.startswith(".")

    @property
    def is_absolute(self) -> bool:  # noqa:D102
        return not self.startswith(".")

    #  LINE: -- Constructor -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    @classmethod
    def abs(cls, target, /) -> _Self:
        """Create DotPath with absolute Path enforced"""
        return cls(target, allow_relative=False)

    @classmethod
    def rel(cls, target, /) -> _Self:
        """Create DotPath with relative Path allowed"""
        return cls(target, allow_relative=True)

    @classmethod
    def merge(cls, *dotparts: str) -> _Self:
        """Create DotPath from dot stripped segments (e.g. suffixes)"""
        return cls(".".join(s.strip(".") for s in dotparts))

    @classmethod
    def empty(cls) -> _Self:
        """Create DotPath without any segment"""
        return cls("")

    @classmethod
    def double_dot(
        cls, target: str, /, **tkw: _U[_MI.RelativeOk]
    ) -> _MI.Double[_Self]:
        """Split to [module:qualname] or [module:""] or for invalid: ["":""]"""

        _module, _separator, _qualname = target.strip().partition(":")
        if not cls.accepts(_module, **tkw):
            return cls.empty(), cls.empty()

        if _separator:
            if not cls.accepts(_qualname, allow_relative=False):
                return cls.empty(), cls.empty()
            return cls(_module, **tkw), cls.abs(_qualname)

        return cls(_module, **tkw), cls.empty()
