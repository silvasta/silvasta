"""
Utils

                           DependencyLevel.sstcore.port.link[0.4:0]
"""

__all__: list[str] = [
    "dict_hits",
    "format_frames",
    "inject_active_debug",
    "noop",
    "prepare_emit",
    "who",
]

from collections.abc import Callable, Iterable
from types import FrameType
from typing import Any, Literal, overload
from typing import Unpack as _U  # noqa:N814

from .._types import Types as _T  # noqa:N814
from ..primitives import Collector, FrameWalker, Timeout
from . import _render
from ._define import LinkConfiguring, LinkSupport, PortEmit
from ._define import LinkInputs as _LI  # noqa:N814
from ._define import LinkPresets as _LP  # noqa:N814


def noop(*_: Any, **__: Any) -> None:
    """Zero-cost sink when debug is disabled"""


def prepare_emit(config: LinkConfiguring) -> PortEmit:
    if not config.flag_channel or not (config.use_rich or config.use_loguru):
        return noop

    def _emit(*args, sender: Any = None, scope: Any = None, **kwargs) -> None:
        """Active emission pipeline: Filter sender against config.channels!"""
        target: Any = sender if scope is None else scope
        if target is not None and target not in config.flag_channel:
            return

        if config.use_rich:
            _render.run_rich(sender, *args, **kwargs)

        if config.use_loguru:
            _render.run_loguru(*args, sender=who(sender), **kwargs)

    return _emit


def dict_hits(
    cls: type, attrs: Iterable[str], init: bool | None = False, /
) -> list[Callable]:
    """Extract matching callables if present directly from cls.__dict__"""

    methods: list = [cls.__dict__[a] for a in attrs if a in cls.__dict__]

    if init and (_init_ := dict_hits(cls, _LP.INIT, False)):
        methods.append(_init_[0])  # prefers __post_init__ if exists

    return methods


def who(target: Any, /) -> str:  # CHECK: used?
    """Format a readable sender label for instances, classes, or strings."""
    if target is None:
        return "MaySender"
    if isinstance(target, str):
        return target
    if isinstance(target, type):
        return target.__name__
    return str(target)


def inject_active_debug(tap: LinkSupport, cls: type) -> bool:
    def _debug(self, *args, **kwargs):
        """Inject this to cls"""
        tap.emit(*args, sender=self, **kwargs)

    active: bool = bool(tap) and tap.watches(cls)
    if not hasattr(cls, "_debug"):
        cls._debug = _debug if active else noop  # ty:ignore
    return active


#  LINE: -- Frame Walker -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class TraceFrameWalker(FrameWalker):
    frames: Collector[str] = Collector[str](limit=8)
    markers: Collector[str] = Collector[str](
        until=lambda mods: bool(mods and mods[-1].startswith("pytest")),
        immediate=True,
    )
    budget = Timeout(seconds=0.05)


def _skip_internal(skip_internal: bool, **_) -> _T.Bool[str]:
    if skip_internal or not (pkg := __package__ or ""):
        return lambda _: False
    prefixed: str = f"{pkg}." if pkg else ""
    return lambda mod: mod == pkg or bool(mod.startswith(prefixed))


def _skip_frozen(skip_frozen: bool, **_) -> _T.Bool[FrameType]:
    if skip_frozen:
        return lambda _: False
    return lambda frame: frame.f_code.co_filename.startswith("<frozen ")


def _render_frame(mod: str, frame: FrameType, /) -> str:
    return f"{mod}.{frame.f_code.co_name}:{frame.f_lineno}"


def _compose_frames(frames: list[str], reverse: bool = True, **_) -> str:
    return "\n".join(
        f"  {i}. {step}"
        for i, step in enumerate(reversed(frames) if reverse else frames, 1)
    )


@overload
def format_frames(  # noqa:D418
    limit: int = 8,
    *,
    compose: Literal[False] = False,
    **tkw: _U[_LI.FormatFrame],
) -> list[str]:
    """Get the List with Single rendered Frames"""


@overload
def format_frames(  # noqa:D418
    limit: int = 8, *, compose: Literal[True] = True, **tkw: _U[_LI.FormatFrame]
) -> str:
    """Get the composed Frames as one String"""


def format_frames(
    limit: int = 8, *, compose: bool = True, **tkw: _U[_LI.FormatFrame]
) -> str | list[str]:
    """Walk the call stack and provide the multi-line trace"""
    skip_internal: _T.Bool[str] = _skip_internal(**tkw)
    skip_frozen: _T.Bool[FrameType] = _skip_frozen(**tkw)

    with TraceFrameWalker(limit=limit, depth=tkw.get("depth", 2)) as walk:
        for frame, mod in walk:
            walk.markers.add(mod)
            if not skip_internal(mod) and not skip_frozen(frame):
                walk.frames.add(_render_frame(mod, frame))
    items: list[str] = walk.frames.items

    return _compose_frames(items, **tkw) if compose else items
