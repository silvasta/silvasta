"""
Define the Configuration and Control Mechanics of PortLink

                           DependencyLevel.sstcore.port.link[0.4:1]
"""

__all__: list[str] = [
    "Tap",
    "LinkConfig",
    "LinkChannel",
]

import typing as _typing
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import asdict, dataclass, field, replace
from functools import wraps
from typing import Any, Self, Unpack

from .._presets import LinkPresets as _LP  # noqa:N814
from ..primitives import CliChannel, Params, ScopeChannel
from ..primitives._zero import portlink1 as _portlink1
from . import _define as _def
from . import _render
from ._define import LinkInput, PortEmit, PortPrinter

#  PARAM: -- Manual Toggles -- -- - -- -- - -- -- - -- -- - -- -- - -- --


FLAG_TOGGLE = (
    # "layouts",
    # "produce",
    # "safe_typer",
    # "dto",
    "engine",
    "ember",
)
META_TOGGLE = (
    "rich",
    # "log",
    # "printer",
    "init",  # WARN: fails for some strange reason
    # "merge",
    # "report",
)

#  LINE: -- Channel -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class LinkChannel(ScopeChannel):
    __slots__ = ()

    @property
    def allow_link(self) -> bool:
        return not self.isdisjoint(_LP.LINK_FLAGS)

    @classmethod
    def format(cls, target: str, /) -> str:
        return target.strip().lstrip("_").lower()

    def is_guarded(self, key: str, /) -> bool:
        return not self.allow_link and (
            "port.link" in key or key in _LP.LINK_FLAGS
        )


FLAG_CHANNEL = LinkChannel(
    env_var="LINK_FLAGS",
    default=FLAG_TOGGLE,
    exclude=_LP.META_FLAGS,
)
META_CHANNEL = CliChannel(
    env_var="LINK_CONFIG",
    default=META_TOGGLE,
    include=_LP.META_FLAGS,
)


@dataclass(frozen=True, slots=True)
class LinkConfig:
    merge: _def.DocMerging
    flag_channel: LinkChannel = FLAG_CHANNEL
    meta_channel: CliChannel = META_CHANNEL
    theme: _def.DefaultTheme = field(default_factory=_def.DefaultTheme)
    dunders: frozenset[str] = frozenset(_LP.DUNDERS)

    # __post_init__ with env_var flags
    apply_merge: bool | None = None
    trace_init: bool | None = None
    use_rich: bool | None = None
    use_loguru: bool | None = None
    use_printer: bool | None = None
    report: int = 0

    def __post_init__(self) -> None:
        meta: CliChannel = self.meta_channel

        if self.apply_merge is None:
            object.__setattr__(self, "apply_merge", "merge" in meta)
        if self.report == 0 and "report" in meta:
            object.__setattr__(self, "report", 2)
        if self.trace_init is None:
            object.__setattr__(self, "trace_init", "init" in meta)
        if self.use_rich is None:
            object.__setattr__(self, "use_rich", "rich" in meta)
        if self.use_loguru is None:
            object.__setattr__(self, "use_loguru", "log" in meta)
        if self.use_printer is None:
            object.__setattr__(
                self, "use_printer", "printer" in meta or self.report > 0
            )

    def __contains__(self, target: Any) -> bool:
        """Scope membership only! inspect meta flags via meta_channel"""
        return target in self.flag_channel

    def update_theme(self, **colors: Unpack[_def.RenderTheme]) -> Self:
        return replace(self, theme=replace(self.theme, **colors))

    def evolve(self, **kwargs: Unpack[LinkInput]) -> Self:
        """Spawn a new isolated LinkConfig with updated fields"""
        return replace(self, **kwargs)

    def surface(self, protocol: type) -> Iterator[str]:
        """Use '' for the Cls itself to generate Protocol attrs"""
        yield from ("", *_typing.get_protocol_members(protocol))


def _dict_hits(
    cls: type, attrs: Iterable[str], init: bool | None = False, /
) -> list[Callable]:
    """Extract matching callables if present directly from cls.__dict__"""

    methods: list = [cls.__dict__[a] for a in attrs if a in cls.__dict__]

    if init and (_init_ := _dict_hits(cls, _LP.INIT, False)):
        methods.append(_init_[0])  # prefers __post_init__ if exists

    return methods


def _who(target: Any, /) -> str:
    """Format a readable sender label for instances, classes, or strings."""
    if target is None:
        return ""
    if isinstance(target, str):
        return target
    if isinstance(target, type):
        return target.__name__
    return str(target)


def _inject_active_debug(tap: Tap, cls: type) -> bool:
    # MOVE:
    def _debug(self, *args, **kwargs):
        """Inject this to cls"""
        tap.emit(*args, sender=self, **kwargs)

    active: bool = bool(tap) and tap.watches(cls)
    if not hasattr(cls, "_debug"):
        cls._debug = _debug if active else noop  # ty:ignore
    return active


def prepare_emit(config: LinkConfig) -> PortEmit:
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
            _render.run_loguru(*args, sender=_who(sender), **kwargs)

    return _emit


def noop(*_: Any, **__: Any) -> None:
    """Zero-cost sink when debug is disabled"""


@_portlink1(_def.LinkSupport)
class Tap:
    """Minimal debug probe for port, brick, and forge bring-up."""

    def __init__(self, config: LinkConfig, /):
        self.replace(config)

    def replace(self, config: LinkConfig) -> Self:
        """Swap the underlying frozen LinkConfig and re-bind emit/printer"""
        self.config: LinkConfig = config
        self.emit: PortEmit = prepare_emit(config)
        self.printer: PortPrinter = (
            _render.load_printer()
            if config.use_printer
            else _render.NOOP_PRINTER
        )
        if config.use_loguru:
            _render.ensure_loguru_sink()
        return self

    def configure(self, **changes: Unpack[LinkInput]) -> Self:
        """Derive new LinkConfig with changes and update Tap in-place"""
        return self.replace(self.config.evolve(**changes))

    def evolve(self, **changes: Unpack[LinkInput]) -> Self:
        # NEXT: adapt LinkInput
        """Create an isolated new Tap with a evolved LinkConfig"""
        return type(self)(self.config.evolve(**changes))

    def __str__(self) -> str:
        return f"{type(self).__name__}[Active: {self.config.flag_channel},{self.config.meta_channel}]"

    def __repr__(self) -> str:
        return f"{self}[{self.config!r}]"

    def __bool__(self) -> bool:
        return bool(  # LATER: check meta_channel
            self.config.flag_channel
            and (
                self.config.use_rich
                or self.config.use_loguru
                or self.config.use_printer
            )
        )

    def __call__(self, *args: Any, sender: Any = None, **kwargs: Any) -> None:
        self.emit(*args, sender=sender, **kwargs)  # LATER: something better?

    @property
    def merge(self) -> _def.DocMerging:
        return self.config.merge

    @property
    def dunders(self) -> frozenset[str]:
        return self.config.dunders

    def watches(self, target: Any, /) -> bool:
        return target in self.config.flag_channel

    def show_result(
        self, docs: _def.SortedDocs, /, *, target: Any = None
    ) -> None:
        if self.config.report < 1:
            return
        if target is not None and not self.watches(target):
            return
        self.printer.show_sort_result(
            docs, level=self.config.report, **asdict(self.config.theme)
        )

    @_typing.overload
    def trace[C](self, cls: type[C], /) -> type[C]: ...
    @_typing.overload
    def trace[C](
        self, /, *, methods: Sequence[str] = ()
    ) -> Callable[[type[C]], type[C]]: ...

    def trace[C](
        self, cls: type[C] | None = None, /, *, methods: Sequence[str] = ()
    ) -> type[C] | Callable[[type[C]], type[C]]:
        """Inject self._debug() and wrap target methods"""

        def _decorator(_cls: type[C]) -> type[C]:
            if not _inject_active_debug(self, _cls):
                return _cls
            for method in _dict_hits(_cls, methods, self.config.trace_init):
                setattr(_cls, method.__name__, self.watch(method))  # ty:ignore
            return _cls

        return _decorator(cls) if cls is not None else _decorator

    def watch[**P, R](self, func: Callable[P, R], /) -> Callable[P, R]:
        """Bind Function or Method at Startup (zero-cost no-op when disabled)"""
        if not self.watches(func):
            return func

        func_name: str = getattr(func, "__name__", "<callable>")
        func_key: str = LinkChannel.key(func)
        is_method: bool = "." in getattr(func, "__qualname__", "")
        is_init: bool = func_name in _LP.INIT

        @wraps(func)
        def _traced(*args: P.args, **kwargs: P.kwargs) -> R:
            result: R = func(*args, **kwargs)  # before _unpack!

            _sender, _args = (
                (f"{args[0]}.{func_name}", args[1:])
                if is_method and args
                else (func_key, args)
            )
            self.emit(f"{Params(_args, kwargs):n}", sender=_sender, scope=func)
            outcome = args[0] if (is_init and args) else result
            self.emit(f"-> {outcome!r}", sender=_sender, scope=func)

            return result

        return _traced
