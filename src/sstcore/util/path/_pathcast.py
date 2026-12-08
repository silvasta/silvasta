"""
Define the Input Space including Widening, Normalization and Validation

-
"""

__all__: list[str] = [
    "PathCaster",
    "PathSpec",
    "PathArg",
    "PathTypes",
]


from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Annotated, Self, TypeIs
from typing import Unpack as _U  # noqa:N814

from typing_extensions import TypedDict

from ...brick.call import ArgCast, ArgCaster, ArgCasting, CastInput
from ...error import PathGuardError, PathGuardReason
from ...port.empty import VOID, MayBe
from ...port.link import portlink
from ...port.primitives import LockedClsMeta
from ...port.structures import ArgSpec


class PathSpec(ArgSpec[Path], frozen=True):
    """Normalize and Validate input for PathGuard and Paths."""

    resolve: bool = False
    must_exists: bool = False
    ensure_parent: bool = False

    @classmethod
    def normalize(
        cls, target: MayBe[PathArg] = VOID, /, **tkw: _U[PathTypes.Input]
    ) -> Self:
        if target is VOID:
            path: Path = Path.cwd()
        else:
            match target:
                case cls():
                    spec: Self = target.evolve(**tkw)
                    path: Path = spec.target
                    tkw: PathTypes.Input = spec.to_dict()
                case Path():
                    path: Path = target
                case str():
                    path = Path(target)
                case _:
                    raise PathGuardError(PathGuardReason.INPUT, target, **tkw)

        if tkw.get("resolve", False):
            path: Path = path.resolve()

        return cls(target=path, **tkw)

    def validate(self) -> Path:
        path: Path = self.target
        if self.resolve:  # NEXT: move somehow into normalize? diverges...
            path: Path = path.resolve()
        if self.must_exists and not path.exists():
            raise PathGuardError(reason=PathGuardReason.MISSING, target=path)
        if self.ensure_parent:
            path.parent.mkdir(parents=True, exist_ok=True)
        return path


PathArg = PathSpec | Path | str


class PathTypes(metaclass=LockedClsMeta):
    """Collect and Define the Types for Paths"""

    Arg = PathArg
    # CHECK: type Arg? or keeping "full" type here?

    @staticmethod
    def is_singlepath(target: object, /) -> TypeIs[Path]:
        return isinstance(target, Path)

    @staticmethod
    def is_singlepatharg(target: object, /) -> TypeIs[PathArg]:
        return isinstance(target, PathArg)

    @staticmethod
    def is_multipath(target: object, /) -> TypeIs[Sequence[Path]]:
        return (
            isinstance(target, Sequence)
            and not isinstance(target, (str, bytes))
            and all(isinstance(path, Path) for path in target)
        )

    @staticmethod
    def is_multipatharg(target: object, /) -> TypeIs[Sequence[PathArg]]:
        return (
            isinstance(target, Sequence)
            and not isinstance(target, (str, bytes))
            and all(isinstance(path, PathArg) for path in target)
        )

    #  LINE: -- TypeAliasTypes -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    type SinglePath = PathArg
    # LATER: how to parametrize this ones times the ones below?
    type MultiPath = Iterable[PathArg]
    type PathStrategy = Callable[..., Path]

    #  LINE: -- Annotated -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    type TargetPath = Annotated[
        Path,
        PathCaster(),
    ]
    type SourcePath = Annotated[
        Path,
        PathCaster(must_exists=True),
    ]
    type ResolvedPath = Annotated[
        Path,
        PathCaster(resolve=True),
    ]
    type ResolvedSource = Annotated[
        Path,
        PathCaster(must_exists=True, resolve=True),
    ]
    type ParentEnsuredPath = Annotated[
        Path,
        PathCaster(ensure_parent=True),
    ]

    #  LINE: -- TypedKwargs -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    class Input(TypedDict, total=False):
        resolve: bool
        must_exists: bool
        ensure_parent: bool

    class CastInput(Input, CastInput[Path], total=False, closed=True):
        """Extend Path with Default Casting Input"""


#  LINE: -- Caster -- -- - -- -- - -- -- - -- -- - -- -- - -- --


@portlink(ArgCasting)
class PathCaster(ArgCaster[PathArg, Path]):
    _input_types = (PathSpec, Path, str)

    def __init__(self, **tkw: _U[PathTypes.CastInput]) -> None:
        super().__init__(**tkw)

    def cast(self, target: MayBe[PathArg], /) -> Path:
        return PathSpec.ok(target, **self.kwargs)


ArgCast.register(Path, PathCaster())
ArgCast.register(PathArg, PathCaster())
