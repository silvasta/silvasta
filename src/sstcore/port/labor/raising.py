"""
Raiser

                     DependencyLevel.sstcore.port.primitives[0.1:4]
"""  # TODO:

__all__: list[str] = [
    "RaiserMeta",
    "RaiserField",
    "RaiserParams",
    "ErrorProducer",
    "ErrorProcessor",
    "is_raiser",
]


import typing as _typing
from collections.abc import Callable, Iterable, Iterator
from typing import Any, Self
from typing import Unpack as _U  # noqa: N814

from typing_extensions import TypedDict

from ..zero import VOID, LockedClsMeta, May
from ..zero import Types as _T  # noqa: N814
from .error import _EP, SstError, _error_stem, is_ssterror, is_ssterror_cls
from .format import NameParser
from .tupled import Args, Kwargs, Params, TupleBase, Var

type MayCls[Some] = type[Some] | VOID | None  # TODO:


class RaiserMeta(LockedClsMeta, type):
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


class RaiserParamsFields(TypedDict, total=False, closed=True):
    text: Params
    error: Params
    text_args: Args[Any] | Iterable[Any]
    text_kwargs: Kwargs[Any] | _T.Map[str, Any]
    error_args: Args[Any] | Iterable[Any]
    error_kwargs: Kwargs[Any] | _T.MutMap[str, Any]


def raiser_params_evolve(**_: _U[RaiserParamsFields]): ...


class _RaiserParamsData(_typing.NamedTuple):
    text: Params
    error: Params


class RaiserParams(_RaiserParamsData, TupleBase):  # TODO: check HeavyTupleMix
    """Handle incoming Params for Message and for Exception"""

    create, evolve = TupleBase.typed(raiser_params_evolve)


#  LINE: -- Field - the main worker -- -- - -- -- - -- -- - -- -- - -- -- - -- --


type MakeRaiserParams[**P] = Callable[P, RaiserParams]


class RaiserField[**P, SE: SstError = SstError, BE: Exception = Exception]:
    """Wire error name, owner class, and provide message template"""

    # TASK: decorators for different configuration
    # - handling the params
    # - the entire formatting
    # - something else
    _default_error: type[SstError] = SstError

    @classmethod
    def deco[**P2, BE2: Exception, SE2: SstError = SstError](
        cls,
        builtin_error: type[BE2],
        template: str,
        /,
        test_input: _T.Tuple[object] = (),
        **tkw: _U[_EP.ErrorCls],
    ) -> _T.Call[[MakeRaiserParams[P2]], RaiserField[P2, SE2, BE2]]:
        # CHECK: bracket or not?
        # ) -> _T.Call[[MakeRaiserParams[P2]], RaiserField[P2, SE2, BE2]]:
        def _bind(
            func: Callable[P2, RaiserParams], /
        ) -> RaiserField[P2, SE2, BE2]:
            return RaiserField(
                builtin_error, template, test_input, processor=func, **tkw
            )

        return _bind

    def __init__(
        self,
        builtin_error: type[BE],
        template: str,
        /,
        test_input: _T.Tuple[object] = (),
        **tkw: _U[_EP.Extras],
    ):
        """Fill all tools, processor intended for multiple purposes"""
        self.builtin_error: type[BE] = builtin_error
        self.name_parser = NameParser(pattern=template)  # LATER: cls attribute?
        self.test_input: _T.Tuple[object] = test_input  # LATER: validate?
        self.processor: May[ErrorProcessor[P]] = tkw.get("processor")
        self._sst_error: May[type[SE]] = tkw.get("sst_error")
        self.name: str = ""  # ensure always available

    def __str__(self):
        return f"{self.owner.__name__}.{self.name}"

    def __repr__(self):
        return f"{self}[{Kwargs.vars(self):nv}]"  # PARAM: FORMAT

    def __set_name__(self, owner: type, name: str) -> None:
        """Extract data from owner(=Raiser) including Error and bind it"""
        self.owner: type = owner
        self.name: str = name

        def _weave_with_owner_data(
            error: MayCls[BE], /
        ) -> type[_EP.Mixed[SE, BE]]:
            return self.sst_error.weave(  # ty:ignore FIX: why?
                builtin=error,
                middle=_clean_middle(self.sst_error, owner),
                module=owner.__module__,
            )

        self.weave: _EP.Weaver[SE, BE] = _weave_with_owner_data
        self.mixed_error: type[_EP.Mixed[SE, BE]] = self.weave(
            self.builtin_error
        )

    @_typing.overload
    def __get__(self, unit: None, _raiser: type) -> Self: ...
    @_typing.overload
    def __get__(
        self, unit: object, _raiser: type
    ) -> ErrorProducer[P, _EP.Mixed[SE, BE]]: ...
    def __get__(
        self, unit: May, _raiser: type
    ) -> ErrorProducer[P, _EP.Mixed[SE, BE]] | Self:
        """Basically No-Op as Unit is always None (when used with Raiser)"""
        return self if unit is None else self._pipeline_assemble

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> _EP.Mixed[SE, BE]:
        """Assemble the woven SstError instance"""
        return self._pipeline_assemble(*args, **kwargs)

    def assemble_test(self, **error_kwargs) -> _EP.Mixed[SE, BE]:
        return self._pipeline_assemble(*self.test_input, **error_kwargs)

    def _pipeline_assemble(self, *args, **kwargs) -> _EP.Mixed[SE, BE]:
        """Route Payloud trough Process and Format"""
        params: RaiserParams = self._process(Params(Args(args), Kwargs(kwargs)))
        text: str = self._format(params=params.text)
        message: str = self._redact(text)
        return self.mixed_error(message, *params.error, **params.error)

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
    def raiser_error(self) -> MayCls[SstError]:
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


def _clean_middle(custom: type[SstError], owner: type, /) -> str:
    """Return owner prefix unless the custom error stem already includes it"""
    prefix: str = _raiser_prefix(owner)
    stem: str = _error_stem(custom)
    if not prefix or prefix.casefold() in stem.casefold():
        return ""
    return prefix


# NEXT: check slim version
# class RaiserField[**P, SE: SstError = SstError, BE: Exception = Exception]:
#     def __init__(
#         self,
#         builtin: type[BE],
#         factory: MsgFactory[P],
#         /,
#         *,
#         test_input: tuple[object, ...] = (),
#         sst_error: MayCls[SE] = None,
#     ) -> None:
#         self.builtin_error: type[BE] = builtin
#         self.factory: MsgFactory[P] = factory
#         self.test_input: tuple[object, ...] = test_input
#         self._sst_error: MayCls[SE] = sst_error
#         self.owner: type = type(self)
#         self.name: str = ""
#
#     def __set_name__(self, owner: type, name: str) -> None:
#         self.owner = owner
#         self.name = name
#         self.mixed_error: type[_EP.Mixed[SE, BE]] = self.sst_error.weave(
#             self.builtin_error,
#             middle=_clean_middle(self.sst_error, owner),
#             module=owner.__module__,
#         )
#
#     def __call__(self, *args: P.args, **kwargs: P.kwargs) -> _EP.Mixed[SE, BE]:
#         msg: Msg = self.factory(*args, **kwargs)
#         return self.mixed_error(self._redact(msg))
#
#     @classmethod
#     def on[BE2: Exception, SE2: SstError = SstError](
#         cls,
#         builtin: type[BE2],
#         /,
#         *,
#         test_input: tuple[object, ...] = (),
#         sst_error: MayCls[SE2] = None,
#     ) -> Callable[[MsgFactory[P]], RaiserField[P, SE2, BE2]]:
#         def _bind[**P2](fn: MsgFactory[P2], /) -> RaiserField[P2, SE2, BE2]:
#             return cls(builtin, fn, test_input=test_input, sst_error=sst_error)
#         return _bind
