import pytest

from sstcore.port.primitives._raise import (
    RaiserField,
    RaiserMeta,
    RaiserParams,
    _clean_middle,
    _raiser_prefix,
    is_raiser,
)
from sstcore.port.primitives.tupled import Args, Kwargs, Params, Var
from sstcore.port.raising import SstError


class CustomSstError(SstError):
    pass


class WidgetError(SstError):
    pass


class WidgetRaiser(metaclass=RaiserMeta):
    _error = CustomSstError

    bad_value = RaiserField(
        ValueError, "Invalid value: {0}", test_input=("xyz",)
    )

    override_err = RaiserField(
        KeyError,
        "Missing key: {0}",
        sst_error=WidgetError,
    )

    @RaiserField.deco(TypeError, "Expected {expected}, got {got}")
    def type_mismatch(expected: str, got: object) -> RaiserParams:
        return RaiserParams.create(
            text_kwargs={"expected": expected, "got": type(got).__name__}
        )


class DefaultRaiser(metaclass=RaiserMeta):
    oops = RaiserField(RuntimeError, "Boom: {0}")


# -- RaiserParams (Regression Tests for Current Failure) ----------------------


class TestRaiserParams:
    def test_create_empty_yields_params_slots(self) -> None:
        rp = RaiserParams.create()
        assert isinstance(rp.text, Params)
        assert isinstance(rp.error, Params)
        assert not rp.text
        assert not rp.error

    def test_create_with_prefixed_kwargs(self) -> None:
        rp = RaiserParams.create(
            text_args=("a", "b"),
            error_args=("extra",),
            error_kwargs={"code": 404},
        )
        assert isinstance(rp.text, Params)
        assert isinstance(rp.error, Params)
        assert rp.text.args == Args(("a", "b"))
        assert rp.error.args == Args(("extra",))
        assert rp.error.kwargs.dict == {"code": 404}

    def test_error_slot_supports_star_and_double_star_unpacking(self) -> None:
        rp = RaiserParams.create(error_args=(1, 2), error_kwargs={"k": "v"})

        def sink(
            *args: object, **kwargs: object
        ) -> tuple[tuple[object, ...], dict[str, object]]:
            return args, kwargs

        assert sink(*rp.error, **rp.error) == ((1, 2), {"k": "v"})

    def test_evolve_updates_nested_params(self) -> None:
        rp = RaiserParams.create(text_args=("old",))
        updated = rp.evolve(text_args=("new",), error_kwargs={"flag": True})
        assert updated.text.args == Args(("new",))
        assert updated.error.kwargs.dict == {"flag": True}
        assert rp.text.args == Args(("old",))  # original unchanged


# -- Helpers & RaiserMeta -----------------------------------------------------


class TestRaiserMetaAndHelpers:
    def test_is_raiser(self) -> None:
        assert is_raiser(WidgetRaiser)
        assert not is_raiser(object)
        assert not is_raiser("not_a_raiser")

    def test_raiser_prefix_and_clean_middle(self) -> None:
        assert _raiser_prefix(WidgetRaiser) == "Widget"
        assert _clean_middle(CustomSstError, WidgetRaiser) == "Widget"
        # Stem already contains "Widget" -> no duplication
        assert _clean_middle(WidgetError, WidgetRaiser) == ""

    def test_iter_yields_public_callable_fields_as_vars(self) -> None:
        items = list(WidgetRaiser)
        names = [v.name for v in items]
        assert all(isinstance(v, Var) for v in items)
        assert set(names) == {"bad_value", "override_err", "type_mismatch"}
        assert all(isinstance(v.value, RaiserField) for v in items)


# -- RaiserField --------------------------------------------------------------


class TestRaiserField:
    def test_basic_error_assembly_and_inheritance(self) -> None:
        err = WidgetRaiser.bad_value(42)
        assert isinstance(err, ValueError)
        assert isinstance(err, CustomSstError)
        assert "[WidgetRaiser.bad_value]" in str(err)
        assert "42" in str(err)

    def test_sst_error_precedence(self) -> None:
        # 1. Explicit sst_error on field overrides Raiser._error
        assert WidgetRaiser.override_err.sst_error is WidgetError
        err = WidgetRaiser.override_err("k")
        assert isinstance(err, (KeyError, WidgetError))

        # 2. Falls back to Raiser._error
        assert WidgetRaiser.bad_value.sst_error is CustomSstError

        # 3. Falls back to default SstError
        assert DefaultRaiser.oops.sst_error is SstError

    def test_decorator_processor_assembly(self) -> None:
        err = WidgetRaiser.type_mismatch("str", 123)
        assert isinstance(err, (TypeError, CustomSstError))
        assert "Expected str, got int" in str(err)
        assert "[WidgetRaiser.type_mismatch]" in str(err)

    def test_assemble_test_uses_test_input(self) -> None:
        err = WidgetRaiser.bad_value.assemble_test()
        assert isinstance(err, (ValueError, CustomSstError))
        assert "xyz" in str(err)

    def test_format_rejects_both_args_and_kwargs(self) -> None:
        field = WidgetRaiser.bad_value
        mixed = Params((1,), {"a": 2})
        with pytest.raises(NotImplementedError):
            field._format(mixed)

    def test_default_error_setter_validation(self) -> None:
        field = RaiserField(ValueError, "{0}")
        field.__set_name__(DefaultRaiser, "tmp")

        field.default_error = CustomSstError
        assert field.default_error is CustomSstError

        field.default_error = WidgetError("instance")
        assert field.default_error is WidgetError

        with pytest.raises(TypeError):
            field.default_error = ValueError
