"""
Define the Configuration and Control Mechanics of PortLink

                           DependencyLevel.sstcore.port.link[0.4:2]
"""

__all__: list[str] = [
    "Tap",
    "LinkConfig",
    "LinkChannel",
]

import typing as _typing
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass, field, replace
from functools import wraps
from typing import Any, Self
from typing import Unpack as _U  # noqa:N814

from .._presets import LinkPresets as _LP  # noqa:N814
from .._types import Types as _T  # noqa:N814
from .._zero import portlink1 as _portlink1
from ..empty import MayNot
from ..primitives import Args, CliChannel, Params, ScopeChannel
from . import _define as _def
from . import _func as _f
from . import _render
from ._define import LinkInputs as _LI  # noqa:N814
from ._define import PortEmit, PortPrinter

FLAG_TOGGLE = (  # PARAM: use for channel selection
    # "layouts",
    # "produce",
    # "safe_typer",
    # "dto",
    # "engine",
    "any",
    # "ember",
    # "inferno",
)
META_TOGGLE = (  # PARAM: use for backend selection
    "rich",
    "log",
    # "printer",
    "init",
    # "merge",
    # "report",
    "stack",
)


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
@_portlink1(_def.LinkConfiguring)
class LinkConfig:
    merge: _def.DocMerging
    flag_channel: LinkChannel = FLAG_CHANNEL
    meta_channel: CliChannel = META_CHANNEL
    theme: _def.DefaultTheme = field(default_factory=_def.DefaultTheme)
    dunders: frozenset[str] = frozenset(_LP.DUNDERS)

    # __post_init__ with env_var flags
    apply_merge: MayNot[bool] = None  # TODO: bool -> field-> set
    trace_init: MayNot[bool] = None  # TODO: bool -> field-> set
    use_rich: MayNot[bool] = None  # TODO: bool -> field-> set
    use_loguru: MayNot[bool] = None  # TODO: bool -> field-> set
    use_printer: MayNot[bool] = None  # TODO: bool -> field-> set
    report: int = 0
    # NEXT: something like this:
    # apply_merge: bool = field(init=False)
    # trace_init: bool = field(init=False)
    # use_rich: bool = field(init=False)
    # use_loguru: bool = field(init=False)
    # use_printer: bool = field(init=False)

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

    def __bool__(self) -> bool:
        """Is any putput stream active?"""
        return bool(self.use_rich or self.use_loguru or self.use_printer)

    @property
    def limit(self) -> int:  # TODO: find proper numbers, and Configuration
        return 6 if "stack" in self.meta_channel else 1

    def update_theme(self, **colors: _U[_def.RenderTheme]) -> Self:
        return replace(self, theme=replace(self.theme, **colors))

    def evolve(self, **kwargs: _U[_LI.Config]) -> Self:
        """Spawn a new isolated LinkConfig with updated fields"""
        return replace(self, **kwargs)

    def surface(self, protocol: type) -> Iterator[str]:
        """Use '' for the Cls itself to generate Protocol attrs"""
        yield from ("", *_typing.get_protocol_members(protocol))


@_portlink1(_def.LinkSupport)
class Tap:
    """Minimal debug probe for port, brick, and forge bring-up."""

    def __init__(self, config: LinkConfig, /):
        self.replace(config)
        # NEXT: self.frame(config.limit, sender=self, scope="Setup")
        _x = _f.format_frames(5)

    def frame(self, limit: int = 8, /, **tkw: _U[_LI.FormatFrame]) -> None:
        """Emit the last `limit` call frames through the active Tap pipeline"""
        if self:
            trace: str = _f.format_frames(limit, compose=True, **tkw)
            self.emit(
                f"\n{trace}", sender=tkw.get("sender"), scope=tkw.get("scope")
            )

    def replace(self, config: LinkConfig) -> Self:
        """Swap the underlying frozen LinkConfig and re-bind emit/printer"""
        self.config: LinkConfig = config
        self.emit: PortEmit = _f.prepare_emit(config)
        self.printer: PortPrinter = _render.load_printer(config.use_printer)
        _render.ensure_loguru_sink(active=bool(config.use_loguru))
        return self

    def configure(self, **changes: _U[_LI.Config]) -> Self:
        """Derive new LinkConfig with changes and update Tap in-place"""
        return self.replace(self.config.evolve(**changes))

    def evolve(self, **changes: _U[_LI.Config]) -> Self:
        """Create an isolated new Tap with a evolved LinkConfig"""
        return type(self)(self.config.evolve(**changes))

    def __str__(self) -> str:
        lines: list[str] = [
            f"{self.config.flag_channel}",
            f"{self.config.meta_channel}",
        ]
        return f"{type(self).__name__}[{'|'.join(lines)}]"

    def __repr__(self) -> str:
        return f"TapInfo{Args.slots(self.config):in}"

    def __bool__(self) -> bool:
        """Is the Flag Channel and any output stream active)"""
        return bool(self.config.flag_channel and bool(self.config))

    def __call__(self, *args: Any, sender: Any = None, **kwargs: Any) -> None:
        self.emit(*args, sender=sender, **kwargs)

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
        self, cls: MayNot[type[C]] = None, /, *, methods: _T.StrSeq = ()
    ) -> type[C] | Callable[[type[C]], type[C]]:
        """Inject self._debug() and wrap target methods"""

        def _decorator(_cls: type[C]) -> type[C]:
            if not _f.inject_active_debug(self, _cls):
                return _cls
            for method in _f.dict_hits(_cls, methods, self.config.trace_init):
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
