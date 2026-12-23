"""
Group PreSets as Classes and Merge them to Modules

- bundle loose preset data for the different port modules
- belongs to their corresponding port module, import from there, not from here!

                                  DependencyLevel.sstcore.port[0:2]
"""  # TODO:

__all__: list[str] = [
    "RaiserMeta",
    "RaiserField",
    "RaiserParams",
    "ErrorProducer",
    "ErrorProcessor",
    "is_raiser",
    #
    "PresetMeta",
]


import typing as _typing
from collections.abc import Callable, Iterable, Iterator
from typing import Any, Self

from .._types import Types as _T  # noqa: N814
from .._types import _LockedClsMeta
from ..empty import MayNot, MayNotCls
from ..raising import (
    SstError,
    _error_stem,
    _ErrorWeaver,
    _MixedError,
    is_ssterror,
    is_ssterror_cls,
)
from ._hashed import HashedTuple
from .format import NameParser
from .tupled import Args, Kwargs, Params, TupleBase, Var


class PresetMeta(_LockedClsMeta):  # IDEA: move into _hashed below HashedTuple?
    def __new__(mcls, name: str, bases: _T.Bases, namespace: _T.NameSpace):
        """
        Convert Mutable Structures and lock everything possible

        - set  -> frozenset
        - list -> tuple
        - dict -> frozendict
        """
        frozen_items: dict[str, Any] = {
            key: HashedTuple.hash(value)
            for key, value in namespace.items()
            if not key.startswith("_")  # LATER: by toggle? (AttrFilter)
        }
        namespace.update(frozen_items)
        namespace.setdefault("__slots__", ())
        return super().__new__(mcls, name, bases, namespace)


class RaiserMeta(_LockedClsMeta, type):
    """Equip Raiser classes with iteration and error formatting"""

    _name: str = "Error"
    _error: type[SstError] = SstError

    @property
    def raiser_error(cls) -> type[SstError]:
        return cls._error

    def _meta_and_cls_attrs(cls) -> dict[str, Any]:
        return {**type(cls).__dict__, **cls.__dict__}

    def __iter__(cls) -> Iterator[Var]:
        """Provide all Public Methods transformet into Var Tuple"""
        for name, value in cls._meta_and_cls_attrs().items():
            if not name.startswith("_") and callable(value):
                yield Var.gettr(cls, name)


def is_raiser(target: object, /) -> _typing.TypeIs[RaiserMeta]:
    """Is the Target a Class Instance of the RaiserMeta?"""
    return isinstance(target, RaiserMeta)


class ErrorProducer[**P, WE: SstError = SstError](_typing.Protocol):  # noqa:D101
    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> WE:
        """Fill the weaved Error with the final Params"""


class ErrorProcessor[**P](_typing.Protocol):  # noqa:D101
    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> RaiserParams:
        """Preparete the Params before Error Assembly"""


#  LINE: -- Raiser -- -- - -- -- - -- -- - -- -- - -- -- - -- --


class RaiserField[**P, SE: SstError = SstError, BE: Exception = Exception]:
    """Wire error name, owner class, and provide message template"""

    _default_error: type[SstError] = SstError

    class _Extras(_typing.TypedDict):  # TODO:
        processor: MayNot[Callable[P, Any]]
        sst_error: MayNotCls[SE]

    @classmethod
    def deco[**P2, BE2: Exception, SE2: SstError = SstError](
        cls,
        builtin_error: type[BE2],
        template: str,
        /,
        test_input: tuple[object, ...] = (),
        *,
        sst_error: MayNotCls[SE2] = None,
    ) -> Callable[[Callable[P2, RaiserParams]], RaiserField[P2, SE2, BE2]]:
        # TODO: decorators for different configuration
        # - either handling the params, the entire formatting, something else
        def _bind(
            func: Callable[P2, RaiserParams], /
        ) -> RaiserField[P2, SE2, BE2]:
            return RaiserField(
                builtin_error,
                template,
                test_input,
                processor=func,
                sst_error=sst_error,
            )

        return _bind

    def __init__(
        self,
        builtin_error: type[BE],
        template: str,
        /,
        test_input: tuple[object, ...] = (),
        *,
        processor: MayNot[Callable[P, Any]] = None,
        sst_error: MayNotCls[SE] = None,
    ):
        """Fill all tools, processor intended for multiple purposes"""

        self.builtin_error: type[BE] = builtin_error

        # AI: possible to drop, but absolutely not desired, luckily the Params is required as well, format/name <= tuple <=Raiser, so splitting this module is probably best
        self.name_parser = NameParser(pattern=template)  # LATER: cls attribute

        self.test_input: tuple[object, ...] = test_input  # LATER: validate

        self.processor: MayNot[ErrorProcessor[P]] = processor
        self._sst_error: MayNotCls[SE] = sst_error

        self.name: str = ""  # ensure always available

    def __str__(self):  # noqa:D105
        return f"{self.owner.__name__}.{self.name}"

    def __repr__(self):  # noqa:D105
        return f"{self}[{Kwargs.vars(self):nv}]"  # PARAM: FORMAT

    def __set_name__(self, owner: type, name: str) -> None:
        """Extract data from owner(=Raiser) including Error and bind it"""
        self.owner: type = owner
        self.name: str = name

        def _weave_with_owner_data(
            error: MayNotCls[BE],  # CHECK: when useful?
            /,
        ) -> type[_MixedError[SE, BE]]:
            return self.sst_error.weave(
                builtin=error,
                # middle=owner.__name__,#NEXT: confirm
                middle=_clean_middle(self.sst_error, owner),
                module=owner.__module__,
            )

        self.weave: _ErrorWeaver[SE, BE] = _weave_with_owner_data
        self.mixed_error: type[_MixedError[SE, BE]] = self.weave(
            self.builtin_error
        )

    @_typing.overload
    def __get__(self, unit: None, _raiser: type) -> Self: ...
    @_typing.overload
    def __get__(
        self, unit: object, _raiser: type
    ) -> ErrorProducer[P, _MixedError[SE, BE]]: ...
    def __get__(
        self, unit: MayNot, _raiser: type
    ) -> ErrorProducer[P, _MixedError[SE, BE]] | Self:
        """Basically No-Op as Unit is always None (when used with Raiser)"""
        return self if unit is None else self._pipeline_assemble

    def __call__(
        self, *args: P.args, **kwargs: P.kwargs
    ) -> _MixedError[SE, BE]:
        """Assemble the woven SstError instance"""
        return self._pipeline_assemble(*args, **kwargs)

    def assemble_test(self, **error_kwargs) -> _MixedError[SE, BE]:
        return self._pipeline_assemble(*self.test_input, **error_kwargs)

    def _pipeline_assemble(self, *args, **kwargs) -> _MixedError[SE, BE]:
        """Route Payloud trough Process and Format"""
        params = Params(Args(args), Kwargs(kwargs))
        _demo_of_absorb_params = Params.absorb(*args, **kwargs)
        prepared: RaiserParams = self._process(params)

        text: str = self._format(params=prepared.text)
        message: str = self._redact(text)

        return self.mixed_error(message, *prepared.error, **prepared.error)

    def _redact(self, text: str) -> str:
        """Create the final Layout"""
        return f"[{self}] {text}".strip()

    def _format(self, params: Params) -> str:
        """Create the message Text"""
        if params.args and params.kwargs:
            raise NotImplementedError("Insert either args or kwargs")
        return self.name_parser(
            params.args.tuple if params.args else params.kwargs.dict
        )

    def _process(self, params: Params) -> RaiserParams:
        """Split, sort and assemble the incoming params"""
        if self.processor is None:
            return RaiserParams.create(
                text_args=params.args,
                error_kwargs=params.kwargs,
            )
        return params.feed(self.processor)

    @property
    def sst_error(self) -> type[SE]:
        """Use SstError injected in Init, extracted from Raiser or Default"""
        return (
            self._sst_error
            if self._sst_error is not None
            else self.raiser_error
            if self.raiser_error is not None
            else self.default_error  # ty:ignore (cast SstError -> SE)
        )

    @property
    def raiser_error(self) -> MayNotCls[SstError]:
        """Access the SstError mounted on the Raiser"""
        if is_raiser(self.owner):
            return self.owner.raiser_error

    @property
    def default_error(self) -> type[SstError]:
        """Ensure at least one Error is available + Subhook to overwrite"""
        return self._default_error

    @default_error.setter
    def default_error(self, error: SE | type[SE]) -> None:
        """Ensure at least one Error is available + Subhook to overwrite"""
        match error:
            case _ if is_ssterror_cls(error):
                self._default_error: type[SE] = error
            case _ if is_ssterror(error):
                self._default_error: type[SE] = type(error)
            case _:
                raise TypeError(f"[{self}] Invalid Assignment: {error=}")


def _raiser_prefix(raiser: type, /) -> str:
    """Extract Raiser Name Part"""
    return raiser.__name__.removesuffix("Raiser")


# NEXT: check how this looks
def _clean_middle(custom: type[SstError], owner: type, /) -> str:
    """Return owner prefix unless the custom error stem already includes it"""
    prefix: str = _raiser_prefix(owner)
    stem: str = _error_stem(custom)
    if not prefix or prefix.casefold() in stem.casefold():
        return ""
    return prefix


@TupleBase.mix  # WARN: confirm how TupleBase.create absorbs the data
class RaiserParams(_typing.NamedTuple):  # AI: impossible to drop...
    """Handle incoming Params for Message and for Exception"""

    text: Params
    error: Params

    if _typing.TYPE_CHECKING:

        @classmethod
        def create(
            cls,
            text: MayNot[Params] = None,
            error: MayNot[Params] = None,
            *,  # TODO: tkw?
            text_args: MayNot[Iterable[Any] | Args[Any]] = None,
            text_kwargs: MayNot[_T.StrMap | Kwargs[Any]] = None,
            error_args: MayNot[Iterable[Any] | Args[Any]] = None,
            error_kwargs: MayNot[_T.StrMap | Kwargs[Any]] = None,
        ) -> Self: ...
