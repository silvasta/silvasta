"""
Predefined Walkers to Iterate over Targets

              DependencyLevel.sstcore.port.primitives.flow[0.1.1:2]
"""

__all__: list[str] = [
    "FrameWalker",
    "SlotWalker",
]


from string.templatelib import Interpolation, Template
from typing import NamedTuple
import sys
import typing as _typing
from types import FrameType
from typing import Any
from typing import Unpack as _U  # noqa:N814

from ..._types import Types as _T  # noqa:N814
from ...empty import MayNot
from ..format import FormatSpec, _fmt
from ._stop import Collector, UntilInput
from ._walk import Walker


class FrameWalker(Walker[tuple[FrameType, str]]):
    """Provide and Collect System Frames"""

    OFFSET = 2
    frames: Collector[str] = Collector[str](limit=None)

    @_typing.overload
    def __init__(self, depth: int = 2, *, limit: MayNot[int]):
        """Interrupt by number of collected Items"""

    @_typing.overload
    def __init__(self, depth: int = 2, *, until: _T.Bool[list[str]]):
        """Interrupt with custom Predicate acting on Bucket Items"""

    @_typing.overload
    def __init__(self, depth: int = 2):
        """Use only the Flag for Immediate Interrupt"""

    # TODO: excludes?
    def __init__(self, depth: int = 2, **tkw: _U[UntilInput]):
        """Set Frame Limit by Number, None for unbound or use default on Cls"""
        super().__init__()
        self._depth: int = depth
        # LATER: excludes? already here?
        self.frames.configure(**tkw)

    def _format_details(self, _spec: FormatSpec) -> _T.Yield[str]:
        yield f"depth={self._depth}"

    def stream(self) -> _T.Yield[tuple[FrameType, str]]:
        """Iterate upwards in call stack and provide (frame, module_name)"""
        frame: FrameType = sys._getframe(self._depth + self.OFFSET)
        try:
            while frame is not None:
                yield frame, frame.f_globals.get("__name__", "<unknown>")
                frame: MayNot[FrameType] = frame.f_back
        finally:
            del frame


class SlotWalker(Walker[tuple[type, str]]):
    """Walk __slots__ across target MRO and provide (owner_cls, slot_name)"""

    def __init__(self, target: object, *, include_unset: bool = False) -> None:
        super().__init__()
        self._target = target
        self._include_unset = include_unset

    @staticmethod
    def _get_slots(cls: type) -> _T.StrIter:
        raw: Any = cls.__dict__.get("__slots__", ())
        return (raw,) if isinstance(raw, str) else raw

    def _format_details(self, spec: FormatSpec) -> _T.Yield[str]:
        yield f"target={_fmt.stringed(self._target, verbose=spec.verbose)}"
        if self._include_unset:
            yield "include_unset=True"

    def names(self) -> _T.Yield[str]:
        for _, name in self:
            yield name

    def items(self) -> _T.Yield[tuple[str, Any]]:
        for _, name in self:
            yield name, getattr(self._target, name)  # LATER: default?

    def stream(self) -> _T.Yield[tuple[type, str]]:
        seen: set[str] = set()
        for cls in type(self._target).__mro__:
            for slot in self._get_slots(cls):
                if slot in ("__dict__", "__weakref__"):
                    continue
                if slot.startswith("__") and not slot.endswith("__"):
                    slot = f"_{cls.__name__.lstrip('_')}{slot}"
                if slot not in seen and (
                    self._include_unset or hasattr(self._target, slot)
                ):
                    seen.add(slot)
                    yield cls, slot


#  LINE: -- XXX -- -- - -- -- - -- -- - -- -- - -- -- - -- --


from ..format._tstring2 import (
    TEMPLATE_POLICY,
    TemplatePolicy,
    addfmt,
    format_interpolation,
)
from ._stop import Collector  # noqa: E402
from ._walk import Walker


@addfmt(icon="⧖", sep=" -> ", str_spec="", repr_spec="v")
class TemplateStep(NamedTuple):
    """Evaluated segment yielded by TemplateWalker."""

    rendered: str
    raw: str | Interpolation

    @property
    def is_interpolated(self) -> bool:
        return isinstance(self.raw, Interpolation)

    def format_body(self, spec: FormatSpec):
        kind = "EXPR" if self.is_interpolated else "TEXT"
        yield f"{kind}({self.rendered!r})"
        if spec.verbose and isinstance(self.raw, Interpolation):
            yield f"expr={self.raw.expression!r}"


# TODO: check the features


class TemplateWalker(Walker[TemplateStep]):
    """
    Walk a PEP 750 Template, evaluating parts via TemplatePolicy and collecting

    interpolations into a Bucket (ready for Rich styled assembly in brick.format).
    """

    interpolations: Collector[Interpolation] = Collector(limit=None)

    def __init__(
        self,
        template: Template,
        /,
        *,
        policy: TemplatePolicy = TEMPLATE_POLICY,
        **tkw: _U[UntilInput[Interpolation]],
    ) -> None:
        super().__init__()
        self._template = template
        self.policy = policy
        if tkw:
            self.interpolations.configure(**tkw)

    def _format_details(self, _spec: FormatSpec):
        yield f"values={len(self._template.values)}"
        yield f"policy={self.policy:b}"

    def stream(self):
        for part in self._template:
            if isinstance(part, Interpolation):
                self.interpolations.add(part)
                rendered = format_interpolation(part, policy=self.policy)
                yield TemplateStep(rendered, part)
            else:
                yield TemplateStep(part, part)

    def render(self) -> str:
        """Consume walker and join rendered text segments."""
        return "".join(step.rendered for step in self)
