"""
Setup Minimal Components to Assemble decorating Descriptors

                                                 DependencyLevel[2]
"""

__all__: list[str] = [
    "FieldDecorator",
    "DecoratedField",
    "CallableField",
]

from collections.abc import Callable
from types import MethodType
from typing import Any, Concatenate, Self
from typing import Unpack as _U  # noqa:N814

from ...port import attach
from ...port.empty import VOID, MayNot
from ...port.link import portlink
from .. import reflect
from ._base import BaseField, DeleteField, ReadField, ReadOnlyField
from ._extend import ValidField

type SelfBound[**In, Out] = Callable[Concatenate[Any, In], Out]
type MayBind[**In, Out] = SelfBound[In, Out] | Callable[In, Out]


@portlink(attach.DecoDescriptor)
class FieldDecorator[**In, Out](BaseField):
    """
    Decorate Method with or without Args

    Important:
    - Later on split between acting on method and manipulating method!
      - one is to modify the behaviour of the callable
      - the other is to modify the callable itself
    """

    def __init__(self, func: MayNot[MayBind[In, Out]] = None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if func is None:
            self.target_func: MayNot[MayBind[In, Out]] = None
        else:
            self.bind_target_func(func)

    def __call__(self, func: SelfBound[In, Out]) -> Self:
        """Invoke when used as hybrid decorator with args, like: @Field(args)"""
        self.bind_target_func(func)
        return self

    def bind_target_func(self, func: MayBind[In, Out]) -> None:
        """Assign Function or Method to Field"""
        if not callable(func):
            raise self.raiser.Function(self, value=func)

        self.target_func: MayBind[In, Out] = func
        default_doc = f"Function bound by: {reflect.clsname(self)}"
        self.__doc__: str = reflect.attr.doc(func, default=default_doc)

        if not hasattr(self, "public_name"):
            self.__set_name__(VOID, reflect.funcname(func))


@portlink(attach.DecoDescriptor)
class DecoratedField[RawT, OutT = RawT](
    ReadOnlyField,
    ReadField[OutT],
    FieldDecorator[[Any], RawT],
):
    """Apply Modification or Validation on Target Method"""

    target_func: MayNot[SelfBound[[], RawT]]

    def _invoke(self, unit: object) -> RawT:
        if self.target_func is None:
            raise self.raiser.Function(self, unit, "Missing target_func")
        return self.target_func(unit)  # CHECK:

    def transform(self, _unit: object, raw: RawT, /) -> OutT:
        """Subhhok to validate, cast, or ensure the result"""
        return raw  # ty:ignore

    def read(self, unit: object) -> OutT:
        return self.transform(unit, self._invoke(unit))


@portlink(attach.DecoDescriptor)
class CallableField[**In, Out](
    FieldDecorator[In, Out],
    ValidField[Callable[In, Out]],
    ReadField[Callable[In, Out]],
    DeleteField,
):
    class Input(BaseField.Input, total=False):  # ty:ignore # FIX:
        bind_to_self: bool

    def __init__(
        self, func: MayNot[MayBind[In, Out]] = None, /, **tkw: _U[Input]
    ) -> None:
        self.bind_to_self: bool = tkw.pop("bind_to_self", True)
        super().__init__(func, **tkw)

    def validate(self, unit: object, value: Callable, /) -> Callable[In, Out]:
        if not callable(value):
            raise self.raiser.Function(self, unit, value=value)
        return super().validate(unit, value)

    def read(self, unit: object) -> Callable[In, Out]:
        if self._has_val(unit):
            return self._get_val(unit)
        if self.target_func is None:
            raise self.raiser.Function(self, unit, "Missing Target Func")
        return (
            MethodType(self.target_func, unit)  # ty:ignore
            if self.bind_to_self
            else self.target_func
        )
