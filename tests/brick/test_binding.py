import functools
import inspect

import pytest

from sstcore.brick import reflect
from sstcore.brick.call.lsp._sigspec import SigSpec
from sstcore.port.inspecting import Binding


def _plain_func(x: int) -> int:
    return x


def _decorator(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        return fn(*args, **kwargs)

    return wrapper


class _Sample:
    @staticmethod
    def sm(x: int) -> int:
        return x

    @classmethod
    def cm(cls, x: int) -> int:
        return x

    def m(self, x: int) -> int:
        return x

    def no_args(self) -> None:
        return None

    @_decorator
    def wrapped_m(self, x: int) -> int:
        return x

    @property
    def prop(self) -> int:
        return 1


_OBJ = _Sample()


def _param_names(spec: SigSpec) -> tuple[str, ...]:
    """Collect positional/both parameter names from a SigSpec."""
    return tuple(p.name for p in (*spec.pos, *spec.both))


@pytest.mark.parametrize(
    ("target", "expected_binding", "expected_raw_params"),
    [
        pytest.param(_plain_func, Binding.FUNC, ("x",), id="plain-func"),
        pytest.param(
            _Sample.__dict__["sm"],
            Binding.STATIC,
            ("x",),
            id="staticmethod-descriptor",
        ),
        pytest.param(
            _Sample.__dict__["cm"],
            Binding.CLASS,
            ("cls", "x"),
            id="classmethod-descriptor",
        ),
        pytest.param(
            _Sample.cm, Binding.METHOD, ("cls", "x"), id="bound-classmethod"
        ),
        pytest.param(_OBJ.m, Binding.METHOD, ("self", "x"), id="bound-method"),
        pytest.param(
            _Sample.__dict__["prop"],
            Binding.PROP,
            ("self",),
            id="property-descriptor",
        ),
        pytest.param(
            _OBJ.wrapped_m,
            Binding.METHOD,
            ("self", "x"),
            id="decorated-bound-method",
        ),
    ],
)
def test_unwrap_bound_and_wrappers(
    target, expected_binding, expected_raw_params
):
    assert reflect.sig.binding(target, strict=True) is expected_binding
    unwrapped = reflect.sig.unwrap(target, bound=True, wrappers=True)
    assert tuple(inspect.signature(unwrapped).parameters) == expected_raw_params


@pytest.mark.parametrize(
    ("target", "bind_to_self", "expected_params"),
    [
        # plain function
        pytest.param(_plain_func, False, ("x",), id="func-unbound"),
        pytest.param(_plain_func, True, (), id="func-bound"),
        # staticmethod descriptor
        pytest.param(
            _Sample.__dict__["sm"], False, ("x",), id="static-unbound"
        ),
        pytest.param(_Sample.__dict__["sm"], True, ("x",), id="static-bound"),
        # classmethod descriptor
        pytest.param(
            _Sample.__dict__["cm"], False, ("cls", "x"), id="class-desc-unbound"
        ),
        pytest.param(
            _Sample.__dict__["cm"], True, ("x",), id="class-desc-bound"
        ),
        # bound classmethod
        pytest.param(_Sample.cm, False, ("x",), id="bound-cm-unbound"),
        pytest.param(_Sample.cm, True, ("x",), id="bound-cm-bound"),
        # bound instance method
        pytest.param(_OBJ.m, False, ("x",), id="bound-method-unbound"),
        pytest.param(_OBJ.m, True, ("x",), id="bound-method-bound"),
        # property descriptor
        pytest.param(
            _Sample.__dict__["prop"], False, ("self",), id="prop-unbound"
        ),
        pytest.param(_Sample.__dict__["prop"], True, (), id="prop-bound"),
        # regression: decorated bound method + zero-arg bound method (no double-strip)
        pytest.param(
            _OBJ.wrapped_m, False, ("x",), id="decorated-bound-method"
        ),
        pytest.param(_OBJ.no_args, False, (), id="zero-arg-bound-method"),
    ],
)
def test_sigspec_detect_binding_matrix(target, bind_to_self, expected_params):
    spec = SigSpec.detect(target, bind_to_self=bind_to_self)
    assert _param_names(spec) == expected_params
