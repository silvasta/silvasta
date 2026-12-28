"""
Find and Match Package- and Module- with FileSystem Paths

                           DependencyLevel.sstcore.util.path[4.X.0]
"""

__all__: list[str] = [
    "ModuleCaster",
    "ModuleSpec",
    "ModuleArg",
    "ModuleTypes",
]

from typing import Annotated, Self
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ...brick.call import ArgCast, ArgCaster, ArgCasting, CastInput
from ...port.empty import VOID, MayBe
from ...port.link import portlink
from ...port.module import ModulePath
from ...port.primitives import LockedClsMeta
from ...port.structures import ArgSpec


class ModuleSpec(ArgSpec[ModulePath], frozen=True):
    """Normalize and validate input into a canonical ModulePath"""

    require_attr: bool = False
    allow_relative: bool = False
    resolve: bool = False
    module_exists: bool = False
    ensure_exists: bool = False

    @classmethod
    def from_path(
        cls,
        target: MayBe[ModuleArg] = VOID,
        /,
        **tkw: _U[ModuleTypes.Input],
    ) -> Self:
        if isinstance(target, (str, ModulePath)):
            return cls.normalize(target, **tkw)
        raise TypeError(
            f"Expected str or ModulePath, got {type(target).__name__}"
        )

    @classmethod
    def normalize[ScanT](
        cls,
        target: MayBe[ModuleArg | ScanT] = VOID,
        /,
        **tkw: _U[ModuleTypes.Input],
    ) -> Self:
        if target is VOID:
            raise ValueError("ModuleSpec Requires non-empty Target")

        _kw = tkw.get
        resolve: bool = _kw("resolve", False)
        relative: bool = _kw("allow_relative", resolve)

        match target:
            case cls():
                _spec: Self = target.evolve(**tkw)
                modulepath: ModulePath = _spec.target

            case ModulePath():
                modulepath: ModulePath = target

            case str():
                modulepath = ModulePath.parse(target, allow_relative=relative)

            case _:
                modulepath: ModulePath = ModulePath.identify(target)

        if resolve and modulepath.is_relative:
            _check = _kw("module_exists", False) or _kw("ensure_exists", False)
            modulepath = modulepath.resolve(ensure_exists=_check)

        return cls(target=modulepath, **tkw)

    def validate(self) -> ModulePath:
        """Execute syntactic and existence checks on the normalized ModulePath."""
        mp: ModulePath = self.target

        if not self.allow_relative and not self.resolve and mp.is_relative:
            raise ValueError(f"Relative module path not allowed: {mp}")

        if self.require_attr and not len(mp.quals):
            raise ValueError(
                f"Expected 'package.module:Attr' with explicit ':Attr', got {mp}"
            )

        if len(mp.quals) and "<locals>" in mp.qualname:
            raise ValueError(f"Local object {mp} is not globally importable")

        if self.module_exists and not mp.module_exists():
            raise ModuleNotFoundError(f"Module does not exist: {mp.module}")

        if self.ensure_exists and not mp.importable():
            raise ImportError(f"Module target cannot be imported: {mp}")

        return mp


ModuleArg = ModuleSpec | ModulePath | str


class ModuleTypes(metaclass=LockedClsMeta):
    """Collect and Define the Types for ModulePaths"""

    Arg = ModuleArg
    # CHECK: type Arg? or keeping "full" type here?

    #  LINE: -- Annotated -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    type TargetModule = Annotated[
        ModuleArg,
        ModuleCaster(),
    ]
    type ValidModule = Annotated[
        ModuleArg,
        ModuleCaster(module_exists=True),
    ]
    type SourceModule = Annotated[
        ModuleArg,
        ModuleCaster(require_attr=True, ensure_exists=True),
    ]

    #  LINE: -- TypedKwargs fragments -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class _Backup(TypedDict):
        backup: bool

    class _Dir(TypedDict):
        subfolder: str

    class _Package(TypedDict):
        package: str | None

    class _Input(TypedDict, total=False):
        require_attr: bool
        allow_relative: bool
        resolve: bool
        module_exists: bool
        ensure_exists: bool

    #  LINE: -- TypedKwargs Spec -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class CastInput(_Input, CastInput[ModulePath], total=False, closed=True):
        """Extend ModuleInput with Default Casting Input."""

    class Input(_Input, total=False, closed=True):
        """Define the Input of the ModuleSpec Kwargs"""

    #  LINE: -- TypedKwargs Stub -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class InitInput(_Backup, _Package, closed=True):
        """Create Path for __init__.pyi"""

    class DirInput(_Dir, _Package):
        """Accept Kwargs to make it easy for the others to forward here"""

    class FullInput(_Dir, _Backup, _Package, closed=True):
        """Single Stub file optional with subdir and prefix"""


#  LINE: -- Caster -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@portlink(ArgCasting)
class ModuleCaster(ArgCaster[ModuleArg, ModulePath]):
    _input_types = (ModuleSpec, ModulePath, str)

    def __init__(self, **tkw: _U[ModuleTypes.CastInput]):
        super().__init__(**tkw)

    def cast[T](self, target: MayBe[ModuleArg | T], /) -> ModulePath:
        return ModuleSpec.ok(target, **self.kwargs)


ArgCast.register(ModulePath, ModuleCaster())
ArgCast.register(ModuleArg, ModuleCaster())
