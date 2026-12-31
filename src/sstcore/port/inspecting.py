"""
Define the Shape and Rules of the Input/Output Cast and Inspect

                                  DependencyLevel.sstcore.port[0:7]
"""

__all__: list[str] = [
    "LspViolation",
    "SigVariable",
    "SigSpecting",
    "InspectParams",
    "Binding",
]


import collections.abc as _cabc
import enum as _enum
import inspect as _inspect
import typing as _typing
from inspect import _empty as EMPTY  # noqa:N812
from typing import Any as _Any
from typing import Self as _Self

from typing_extensions import TypedDict as _TypedDict

from . import solid as _solid
from .color import Color as _Color
from .labor.module import ModulePath as _ModulePath
from .labor.primitives import PresetMeta
from .labor.primitives.tupled import ExplainedTuple as _ExplainedTuple
from .labor.structures import EnumField
from .solid import ExplainedIntFlag as _ExplainedIntFlag
from .zero import LockedClsMeta
from .zero import _predicate as _z
from .zero._announce import _DataClass
from .zero.empty import MayNot as _MayNot


class LspViolation(_ExplainedIntFlag):
    """Categorize different Levels of LSP Violations"""

    explain = EnumField[_ExplainedTuple].imports(
        path=_ModulePath.parse(
            "sstcore.brick.call.lsp._explain:explain_lsp_violation",
        ),
        fallback=_ExplainedTuple.combine,
        cache_fallback=True,
    )

    ZERO = 0

    # Positional
    POS_ONLY_RENAMED = _enum.auto()
    DROPPED_VAR_POS = _enum.auto()
    REDUCED_MAX_POS = _enum.auto()
    INCREASED_MIN_POS = _enum.auto()

    # Keyword / Binding Vectors
    DROPPED_VAR_KW = _enum.auto()
    LOST_KW_ACCESS = _enum.auto()
    LOST_POS_ACCESS = _enum.auto()
    DROPPED_KW_NAME = _enum.auto()
    ADDED_REQUIRED_KW = _enum.auto()
    POS_KW_COLLISION = _enum.auto()

    # Parameter Types (Contravariance)
    ADDED_PARAM_CONSTRAINT = _enum.auto()
    NARROWED_PARAM_TYPE = _enum.auto()
    DISJOINT_PARAM_TYPE = _enum.auto()

    # Return Types (Covariance)
    WIDENED_RETURN_SUPERSET = _enum.auto()
    OVERLAPPING_RETURN_UNION = _enum.auto()
    DISJOINT_RETURN_TYPE = _enum.auto()

    # Execution Semantics
    SYNC_ASYNC_MISMATCH = _enum.auto()
    GENERATOR_MISMATCH = _enum.auto()
    DESCRIPTOR_BINDING_SHIFT = _enum.auto()

    HOOK_PLUGIN = (
        POS_ONLY_RENAMED
        | DROPPED_VAR_POS
        | DROPPED_VAR_KW
        | ADDED_PARAM_CONSTRAINT
        | POS_KW_COLLISION
    )

    SINK_CALLBACK = (
        POS_ONLY_RENAMED
        | DROPPED_VAR_POS
        | REDUCED_MAX_POS
        | DROPPED_VAR_KW
        | DROPPED_KW_NAME
        | WIDENED_RETURN_SUPERSET
        | OVERLAPPING_RETURN_UNION
        | DISJOINT_RETURN_TYPE
    )

    MORPHING_INCLUSIVE = (  # Original return type remains
        POS_ONLY_RENAMED | ADDED_PARAM_CONSTRAINT | WIDENED_RETURN_SUPERSET
    )

    MORPHING_ANY_RETURN = (  # Full transformation
        MORPHING_INCLUSIVE | OVERLAPPING_RETURN_UNION | DISJOINT_RETURN_TYPE
    )

    SAFE = POS_ONLY_RENAMED | ADDED_PARAM_CONSTRAINT
    SPECIALIZED = SAFE | NARROWED_PARAM_TYPE


class Visibility(_enum.IntFlag):  # TODO: sync with IntFlagView and _format
    """Govern Subset of Attribute Visibility States"""

    NONE = 0
    PUBLIC = _enum.auto()
    PRIVATE = _enum.auto()
    DUNDER = _enum.auto()
    HIDDEN = PRIVATE | DUNDER
    ALL = PUBLIC | PRIVATE | DUNDER

    @classmethod
    def classify(cls, name: str, /) -> Visibility:
        """Map Visibility according to _Attribute __Name__"""
        if _z.is_dunder(name):
            return cls.DUNDER
        if _z.is_private(name):
            return cls.PRIVATE
        return cls.PUBLIC

    @classmethod
    def combine(
        cls, public: bool, private: bool = False, dunder: bool = False, /
    ) -> Visibility:
        return cls(
            public * cls.PUBLIC | private * cls.PRIVATE | dunder * cls.DUNDER
        )

    @classmethod
    def resolve(cls, vis: int, /) -> Visibility:
        """Cast Int to Visibility or show clear Error"""
        if 0 <= vis <= (max := 2 ** len(cls) - 1):
            return cls(vis)
        raise ValueError(f"Bad Flag Number: {vis}, {max=} ({cls.__members__})")


class Binding(_solid.EnumZero):
    """Govern Levels of Function Bindings"""

    FUNC = _enum.auto()
    METHOD = _enum.auto()
    PROP = _enum.auto()
    CLASS = _enum.auto()
    STATIC = _enum.auto()

    @property
    def color(self) -> _Color:  # LATER: EnumField
        return {
            self.FUNC: _Color.ORANGE,
            self.METHOD: _Color.AZURE,
            self.PROP: _Color.YELLOW,
            self.CLASS: _Color.FOREST,
            self.STATIC: _Color.BLUE,
        }[self]

    def accepts(self, owner: object, /) -> bool:
        """Is the target a reasonable bind parameter?"""
        match self:
            case self.STATIC | self.FUNC:
                return False
            case self.CLASS:
                return True
            case self.PROP | self.METHOD:
                return not isinstance(owner, type)
        raise _solid.EnumError(self, "Failed Dispatch in Match")


class SigVariable(_typing.Protocol):
    """Define the relevant Signature Parameter Attributes"""

    @property
    def name(self) -> str:
        """Which Name was given to the Variable?"""

    @property
    def kind(self) -> _inspect._ParameterKind:
        """Positional, Keyword, both, *arg or **kwarg?"""

    @property
    def default(self) -> _Any:
        """Which Default was assigned to the Variable?"""

    @property
    def annotation(self) -> _Any:
        """Which Type was Annotated to the Variable?"""

    #  LINE: -- besides fix values -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    @property
    def has_default(self) -> bool:
        """Is a default value assinged?"""

    @property
    def has_annotation(self) -> bool:
        """Is the variable annotated?"""

    def evolve(
        self,
        *,
        name: _MayNot[str] = None,
        kind: _MayNot[_inspect._ParameterKind] = None,
        default: _Any = EMPTY,
        annotation: _Any = EMPTY,
    ) -> _Self:
        """Copy with Attribute overwrites"""

    @classmethod
    def detect(
        cls,
        param: _inspect.Parameter,
        default: _Any = EMPTY,
        annotation: _Any = EMPTY,
    ) -> _Self:
        """Create from inspect.Parameter with optional overrides"""


class SigSpecting(_DataClass, _typing.Protocol):
    """Define the read-only signature contract equipped with LSP evaluation"""

    #  LINE: -- Frozen Attributes -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    @property
    def pos(self) -> tuple[SigVariable, ...]:
        """Positional-only parameters (before `/`)"""

    @property
    def both(self) -> tuple[SigVariable, ...]:
        """Standard parameters accepted positionally or by keyword"""

    @property
    def args(self) -> tuple[SigVariable, ...]:
        """Variadic positional parameter (`*args`), empty or length 1"""

    @property
    def key(self) -> tuple[SigVariable, ...]:
        """Keyword-only parameters (after `*` or `*args`)"""

    @property
    def kwargs(self) -> tuple[SigVariable, ...]:
        """Variadic keyword parameter (`**kwargs`), empty or length 1"""

    @property
    def result(self) -> _Any:
        """Normalized return type annotation, or `VOID` if unannotated"""

    @property
    def is_async(self) -> bool:
        """Whether the callable is an async coroutine or async generator"""

    @property
    def is_generator(self) -> bool:
        """Whether the callable yields values (sync or async generator)"""

    @property
    def binding(self) -> Binding:
        """Detected callable binding (function, method, classmethod, static)"""

    #  LINE: -- LSP Façade -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def allows(
        self, other: _Self, tolerance: _MayNot[LspViolation] = None
    ) -> bool:
        """Check whether other may substitute self under tolerance"""

    def diff(self, other: _Self, *, ignore: LspViolation = ...) -> LspViolation:
        """Compute all LSP violations when replacing self with other"""

    #  LINE: -- Calculated Attrs (subset required by DI) -- -- - -- -- - -- -- -

    @property
    def positionals(self) -> tuple[SigVariable, ...]:
        """All parameters addressable by position in index order"""

    @property
    def keyword_map(self) -> _cabc.Mapping[str, SigVariable]:
        """All parameters addressable by keyword name"""

    @property
    def both_indices(self) -> _cabc.Mapping[str, int]:
        """Positional index lookup for positional-or-keyword parameters"""

    @property
    def min_pos_only(self) -> int:
        """Count of required positional-only parameters"""

    #  LINE: -- Algebraic and Comparison Operators -- -- - -- -- - -- --

    def __sub__(self, other: _Self) -> _Self:
        """Compute structural capability difference (left - right)"""

    def __and__(self, other: _Self) -> _Self:
        """Compute structural capability intersection (left & right)"""

    def __or__(self, other: _Self) -> _Self:
        """Compute structural capability union (left | right)"""

    def __rshift__(self, other: _Self | _cabc.Callable) -> LspViolation:
        """Evaluate LSP violations when replacing self with other"""

    def __lshift__(self, other: _Self | _cabc.Callable) -> LspViolation:
        """Evaluate LSP violations when replacing other with self"""

    def __contains__(self, other: object) -> bool:
        """Return whether other is a valid replacement under tolerance"""

    def __ge__(self, other: _Self | _cabc.Callable) -> bool:
        """Does self allow other as a substitute? (self >= other)"""

    def __le__(self, other: _Self | _cabc.Callable) -> bool:
        """Is self a valid substitute for other? (self <= other)"""

    def __gt__(self, other: _Self | _cabc.Callable) -> bool:
        """Does self strictly allow other (asymmetric preorder)?"""

    def __lt__(self, other: _Self | _cabc.Callable) -> bool:
        """Is self a strict substitute for other (asymmetric preorder)?"""

    #  LINE: -- Transformations and Inspection -- -- - -- -- - -- --

    def bind(self, *, bind_to_self: bool = False) -> _Self:
        """Return new Instance with leading receiver (self/cls bound)"""

    def evolve(self, **tkw: _typing.Unpack[InspectParams.EvolveSig]) -> _Self:
        """Copy the Spec to a new configuration with the same SigVars."""

    @classmethod
    def detect(
        cls,
        target: InspectParams.Bindable,
        /,
        **tkw: _typing.Unpack[InspectParams.DetectSig],
    ) -> _Self:
        """Inspect a callable and build a normalized SigSpec"""


class AnnotationPresets(metaclass=PresetMeta):
    """
    Collect all Presets for the Typed Annotations:

    - Definition: port.annotate
    - Production: brick.call|reflect
    - Manufacture: forge.typed|any
    """

    DUNDERS: set[str] = {
        "__init__",
        "__new__",
        "__dict__",
        "__weakref__",
        "__doc__",
        "__module__",
        "__annotations__",
        "__subclasshook__",
    }
    CALLING: set[str] = {
        "__call__",
        "__getitem__",
    }  # RENAME: Call/Calling...
    CALL: set[str] = CALLING | {
        "__enter__",
        "__exit__",
        "__iter__",
    }
    PROTO_DUNDERS: set[str] = CALL | {
        "__next__",
        "__await__",
        "__aiter__",
        "__anext__",
    }
    PROTO_SUNDERS: set[str] = {
        "_is_protocol",
        "_is_runtime_protocol",
    }


class AnnotationInputs(metaclass=LockedClsMeta):
    """Define the Parameter for the Annotations"""

    type Vis = Visibility | int  # TODO: fill more..


class InspectParams(metaclass=LockedClsMeta):
    """Define the Parameter for the Inspections"""

    type Bindable = _cabc.Callable | staticmethod | classmethod | property

    class EvolveSig(_TypedDict, total=False, closed=True):
        """Define the Kwargs for Evolving Sigspecting"""

        is_async: bool
        is_generator: bool
        binding: Binding
        tolerance: LspViolation

    class DetectSig(_TypedDict, total=False, closed=True):
        """Define the Kwargs for Detecting Sigspecting"""

        bind_to_self: bool
        tolerance: LspViolation
        include_extras: bool
