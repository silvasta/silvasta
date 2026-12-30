import pytest

from sstcore.port.empty import VOID
from sstcore.port.primitives.flow._load import (
    Loader,
    LoaderInputs,
    is_nullary,
)
from sstcore.port.primitives.flow._typearg import ParamSource, ResultSource


# ---------------------------------------------------------------------------
# Loader state, readiness, loading & caching
# ---------------------------------------------------------------------------


class TestLoaderLifecycle:
    def test_empty_loader_state(self):
        loader = Loader()
        assert bool(loader) is False
        assert loader.is_ready is False
        assert loader.is_pending is False
        assert loader.icon == "👎️"
        assert loader.load() is VOID
        assert loader.call() is VOID

        with pytest.raises(LookupError, match="and not available"):
            _ = loader.value

        with pytest.raises(LookupError, match="and not available"):
            loader()

    def test_ready_but_unloaded_error_message(self):
        loader = Loader(lambda: 42)
        assert loader.is_ready is True
        assert loader.is_pending is True
        assert loader.icon == "👍️"

        with pytest.raises(LookupError, match="but is available"):
            _ = loader.value

    def test_call_loads_caches_and_counts(self):
        calls = []

        def compute(x: int, *, mult: int = 1) -> int:
            calls.append((x, mult))
            return x * mult

        loader = Loader(compute)
        assert loader(3, mult=4) == 12
        assert bool(loader) is True
        assert loader.is_pending is False
        assert loader.value == 12
        assert loader._counter == 1
        assert loader._total_counter == 1

        # Subsequent calls return cached value without invoking compute
        assert loader(99, mult=99) == 12
        assert len(calls) == 1
        assert loader._counter == 1

    def test_call_method_executes_without_mutating_state(self):
        loader = Loader(lambda x: x + 1)
        assert loader.call(5) == 6
        assert bool(loader) is False
        assert loader._counter == 0
        assert loader._total_counter == 0

    def test_none_and_falsy_values_are_valid_loaded_values(self):
        for val in (None, 0, False, "", []):
            loader = Loader(lambda v=val: v)
            assert loader() == val
            assert bool(loader) is True
            assert loader.value == val
            assert loader._counter == 1

    def test_default_none_is_ready_and_loads_none(self):
        loader = Loader(default=None)
        assert loader.is_ready is True
        assert loader() is None
        assert bool(loader) is True


class TestLoaderPreference:
    def test_prefer_func_uses_func_then_falls_back_to_default(self):
        loader = Loader(lambda: 10, default=20, prefer="func")
        assert loader() == 10
        assert loader._counter == 1

        # Func returning VOID falls back to default without incrementing counter
        void_loader = Loader(lambda: VOID, default=20, prefer="func")
        assert void_loader() == 20
        assert void_loader._counter == 0

    def test_prefer_default_uses_default_without_calling_func(self):
        called = False

        def fn():
            nonlocal called
            called = True
            return 10

        loader = Loader(fn, default=20, prefer="default")
        assert loader() == 20
        assert called is False
        assert loader._counter == 0

    def test_prefer_default_falls_back_to_func_when_default_void(self):
        loader = Loader(lambda: 10, prefer="default")
        assert loader() == 10
        assert loader._counter == 1


class TestLoaderMutationsAndFactories:
    def test_reset_clears_value_and_local_counter_keeps_total(self):
        n = 0

        def next_val():
            nonlocal n
            n += 1
            return n

        loader = Loader(next_val)
        assert loader() == 1
        assert loader.reset() == 1
        assert bool(loader) is False
        assert loader._counter == 0
        assert loader._total_counter == 1

        assert loader() == 2
        assert loader._counter == 1
        assert loader._total_counter == 2

    def test_bind_replaces_func_resets_and_returns_func(self):
        loader = Loader(lambda: 1)
        assert loader() == 1

        @loader.bind
        def replacement() -> int:
            return 2

        assert replacement() == 2
        assert bool(loader) is False
        assert loader() == 2

    def test_clone_copies_config_with_fresh_state(self):
        class _SubLoader(Loader):
            pass

        orig = _SubLoader(lambda: 7, default=0, prefer="func")
        assert orig() == 7

        cloned = orig.clone()
        assert isinstance(cloned, _SubLoader)
        assert cloned is not orig
        assert bool(cloned) is False
        assert cloned._counter == 0
        assert cloned._total_counter == 0
        assert cloned._default == 0
        assert cloned._prefer == "func"

    def test_update_modifies_in_place_and_returns_self(self):
        loader = Loader(lambda: 1)
        returned = loader.update(default=99, prefer="default")
        assert returned is loader
        assert loader() == 99

    def test_loading_from_func_and_from_existing_loader(self):
        from_fn = Loader.loading(lambda: 5, default=1)
        assert isinstance(from_fn, Loader)
        assert from_fn() == 5

        derived = Loader.loading(from_fn, default=9, prefer="default")
        assert derived is not from_fn
        assert bool(derived) is False
        assert derived() == 9
        # Original must remain unaffected
        assert from_fn.value == 5
        assert from_fn._default == 1
        assert from_fn._prefer == "func"

    def test_type_args_property(self):
        def f(x: int) -> str:
            return str(x)

        loader = Loader(f)
        ta = loader.type_args
        assert ta.params.source is ParamSource.FUNC
        assert ta.result.source is ResultSource.FUNC
        assert ta.result.value is str


class TestLoaderFormatting:
    def test_str_repr_and_rich(self):
        def f(x: int) -> str:
            return str(x)

        loader = Loader(f, default="fallback")
        assert "via func" in str(loader)
        assert "default='fallback'" in repr(loader)
        assert "prefer=func" in repr(loader)
        assert "counter=0/0" in repr(loader)

        rich_out = loader.__rich__()
        assert "Loader" in rich_out
        assert "👍️" in rich_out
        assert "via" in rich_out

    def test_color_setter_restored(self, monkeypatch):
        monkeypatch.setattr(Loader, "_color", Loader._color)
        loader = Loader()
        loader.color = "magenta"
        assert loader.color == "magenta"
        assert Loader().color == "magenta"


# ---------------------------------------------------------------------------
# is_nullary
# ---------------------------------------------------------------------------


class TestIsNullary:
    @pytest.mark.parametrize(
        "fn",
        [
            lambda: 1,
            lambda x=1: x,
            lambda *args, **kwargs: None,
            lambda x=1, /: x,
            lambda *, k=2: k,
        ],
    )
    def test_nullary_callables(self, fn):
        assert is_nullary(fn) is True

    @pytest.mark.parametrize(
        "fn",
        [
            None,
            123,
            lambda x: x,
            lambda x, y=1: x + y,
            lambda x, /: x,
        ],
    )
    def test_non_nullary_or_invalid(self, fn):
        assert is_nullary(fn) is False

    @pytest.mark.xfail(
        reason="BUG: is_nullary ignores required KEYWORD_ONLY parameters"
    )
    def test_required_kwonly_should_not_be_nullary(self):
        def needs_kw(*, x: int) -> int:
            return x

        assert is_nullary(needs_kw) is False


class TestLoaderInputs:
    def test_exposes_expected_types(self):
        assert hasattr(LoaderInputs, "Loading")
        assert hasattr(LoaderInputs, "Preference")
        assert hasattr(LoaderInputs, "Func")
        assert hasattr(LoaderInputs, "Extras")
        assert hasattr(LoaderInputs, "Loaded")
