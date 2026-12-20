"""
...

---
"""

__all__: list[str] = [
    "Inferno",
    "prepare_task",
]

import shlex
import sys
from collections.abc import Iterator
from typing import Any, ClassVar, Unpack, overload

import fire

from ....brick import reflect
from ....brick.field import GateField, SpecField
from ....port._types import Types as _T  # noqa:N814
from ....port.empty import MayNot
from ....port.inspecting import Binding
from ....port.inspecting import InspectParams as _IP  # noqa:N814
from ....port.link import portlink
from ._data import FireDTO, FireGate, FireSpec, FireTag
from ._data import FireTypes as _FT  # noqa:N814

INIT = "__init__"


def _mountable(target: object) -> bool:  # MOVE:
    return isinstance(target, FireDTO) or callable(target)


class Inferno(type):
    """MetaCls: Install Setup for wrapping fire.Fire"""

    tasks: GateField[FireGate] = GateField.bound(FireGate)
    spec: SpecField[FireSpec] = SpecField(FireSpec)
    ignore: ClassVar[FireTag] = FireTag()
    command: ClassVar[FireTag] = FireTag()
    _commands: frozenset[str]

    @property
    def ignored(cls) -> frozenset[str]:
        """All ignored / excluded attribute names on this CLI"""
        return frozenset(cls.spec.exclude)

    @property
    def commands(cls) -> frozenset[str]:
        """Built-in CLI commands visible in help but excluded from task loops."""
        return frozenset(cmd for cmd in cls._commands if cls.spec.filter(cmd))

    @overload
    def __call__(cls, **kwargs: Unpack[_FT.CliInput]) -> Any: ...
    @overload
    def __call__(cls, *tasks: _IP.Bindable | FireDTO) -> Inferno: ...
    @portlink.tap.watch
    def __call__(
        cls, *tasks: _IP.Bindable | FireDTO, **kwargs: Unpack[_FT.CliInput]
    ) -> Any:
        if tasks:
            bad: list[Any] = [t for t in tasks if not _mountable(t)]
            if bad or kwargs:
                raise TypeError(
                    f"Expected Callable or FireDTO, got {tasks=}, {kwargs=}"
                )
            mounted: Inferno = type(
                f"{cls.__name__}CLI",
                (cls,),
                {"__doc__": cls.__doc__},
            )
            return mounted.prepare(*tasks)
        return super().__call__(**kwargs)

    def __new__(
        mcls,
        name: str,
        bases: _T.Bases,
        namespace: _T.NameSpace,
        spec: MayNot[FireSpec] = None,
        **ckw: Unpack[_FT.MetaInput],
    ) -> Inferno:
        """Todo"""

        prune = bool(ckw.pop("prune", False))
        _spec: FireSpec = (
            (spec.evolve(**ckw) if ckw else spec)
            if spec is not None
            else base_spec.evolve(**ckw)
            if (base_spec := mcls._find_spec(bases)) is not None
            else FireSpec(**ckw)
        )
        _spec.exclude.update(mcls.ignore.collect(namespace))
        if prune:
            namespace: _T.NameSpace = _spec.prune(namespace)

        commands: frozenset[str] = frozenset(
            command
            for command in mcls._find_commands(bases, namespace)
            if _spec.filter(command)
        )
        if INIT in namespace and callable(namespace[INIT]):
            namespace[INIT] = reflect.sig.project(namespace[INIT])

        cls: Inferno = super().__new__(mcls, name, bases, namespace)
        mcls.spec.install(cls, _spec)
        cls._commands = commands

        for key, dto in mcls._find_dtos(bases, namespace, commands):
            if _spec.filter(key) and key not in cls.tasks:
                cls.tasks[key] = dto

        for key, attr in cls._find_bindable(namespace, commands):
            if _spec.filter(key):
                unpacked: _IP.Bindable = reflect.sig.project(attr)
                if unpacked is not attr:
                    setattr(cls, key, unpacked)
                cls.tasks[key] = FireDTO.create(unpacked, name=key, bind=True)

        portlink.tap("--- enigine.Inferno.__new__")
        portlink.tap(f"{cls.tasks=}")
        portlink.tap(f"{cls.ignore=}")
        portlink.tap(f"{cls.command=}")
        return cls

    #  LINE: -- Introspection -- -- - -- -- - -- -- - -- -- - -- --

    @classmethod
    def _find_bindable(
        cls, namespace: _T.NameSpace, commands: _T.Set
    ) -> Iterator[tuple[str, _IP.Bindable]]:
        """Provide NameSpace attributes not in Commands and Bindable"""
        for key, attr in namespace.items():
            if key not in commands:
                if reflect.sig.binding(attr, in_class=True) is not None:
                    yield key, attr

    @classmethod
    def _find_dtos(
        cls, bases: _T.Bases, namespace: _T.NameSpace, commands: _T.Set
    ) -> Iterator[tuple[str, FireDTO]]:
        """Provide unseen DTOs of all Bases that derive from Inferno"""
        for base in reversed(bases):
            if isinstance(base, cls):
                for key, dto in base.tasks.items():
                    if key not in namespace and key not in commands:
                        yield key, dto

    @classmethod
    def _find_spec(cls, bases: _T.Bases) -> MayNot[FireSpec]:
        """Provide first found Spec from Bases that derive from Inferno"""
        return next(
            (base.spec for base in bases if isinstance(base, cls)), None
        )

    @classmethod
    def _find_commands(
        cls, bases: _T.Bases, namespace: _T.NameSpace
    ) -> set[str]:
        """Gather the own tagged and from bases inherited Commands"""
        own_commands: set[str] = cls.command.collect(namespace)
        inherited_commands: set[str] = {
            cmd
            for base in bases
            if isinstance(base, cls)
            for cmd in base._commands
        }
        return inherited_commands | own_commands

    #  LINE: -- Methods on cli -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    @portlink.tap.watch
    def prepare(cls, *tasks: _IP.Bindable | FireDTO) -> Inferno:
        """Mount external functions/callables onto this CLI as staticmethods"""
        for task in tasks:
            name: str = (
                task.name
                if isinstance(task, FireDTO)
                else reflect.funcname(task)
            )
            cls[name] = task
        return cls

    def _build_ember(cls) -> Inferno:
        """Generate an ephemeral Fire-ready subclass with clean help rendering."""
        ember_namespace: _T.NameSpace = {
            "__doc__": cls.__doc__,
            # "__str__": object.__str__,#NEXT:
        }
        return type(cls.__name__, (cls,), ember_namespace)

    def _fire_default_commands(cls) -> None:
        match command := cls.spec.default:
            case "pick":
                cls().pick()
            case "all":
                cls().all()
            case "safe":
                cls(safe=True).all()
            case "help":
                fire.Fire(cls._build_ember()(), command=["--help"])
            case _:
                raise RuntimeError(f"Unknown: {command=}\n\n Shutdown: {cls!r}")

    def fire(cls, command: list[str] | str | None = None) -> None:
        """Launch the CLI; empty argv runs the DEFAULT action"""
        args: list[str] = (
            list(sys.argv[1:])
            if command is None
            else shlex.split(command)
            if isinstance(command, str)
            else list(command)
        )
        if args:
            ember: Inferno = cls._build_ember()
            fire.Fire(ember(), command=args)
        else:
            cls._fire_default_commands()

    #  LINE: -- Dunders -- -- - -- -- - -- -- - -- -- - -- -- - -- --

    def __str__(cls):
        return f"{cls.__name__}[{len(cls)}]"

    def __repr__(cls):
        tasks: str = "\n".join(f"{' ' * 4}{task}" for task in cls)
        return f"{cls}[{f'\n{tasks}\n' if tasks else '...'}]"

    def __dir__(cls) -> list[str]:
        """Show Values for CLI Menu"""
        return sorted(cls._visible_names())

    def _visible_names(cls) -> set[str]:
        """Exact set of members exposed to Fire's help screen"""
        visible: set[str] = cls.tasks.keys() | cls._commands  # CHECK:
        return {name for name in visible if cls.spec.filter(name)}

    def __contains__(cls, target: object) -> bool:
        """Is the Target a registered Name, DTO or Function?"""
        if isinstance(target, str):
            return target in cls.tasks
        if isinstance(target, FireDTO):
            return cls.tasks.get(target.name) == target
        if callable(target):
            raw: Any = reflect.sig.unwrap(target, wrappers=True)
            return any(
                reflect.sig.unwrap(dto.call, wrappers=True) is raw
                for dto in cls.tasks.values()
            )
        return False

    def __len__(cls) -> int:
        """How many Cls Task are available?"""
        return len(cls.tasks)

    def __iter__(cls) -> Iterator[FireDTO]:
        """Provide all registered FireDTOs"""
        return iter(cls.tasks.values())

    def __getitem__(cls, key: str) -> FireDTO:
        return cls.tasks[key]

    def __setitem__(cls, key: str, target: _IP.Bindable | FireDTO) -> None:
        attr, dto = prepare_task(key, target)
        cls.tasks[key] = dto
        setattr(cls, key, attr)


@portlink.tap.watch
def prepare_task(
    name: str, target: _IP.Bindable | FireDTO, /
) -> tuple[_IP.Bindable, FireDTO]:
    """Unpack and wrap a bindable or FireDTO into (class_attr, FireDTO)"""

    if isinstance(target, FireDTO):
        attr: _IP.Bindable = (
            staticmethod(target.func)
            if target.binding is Binding.FUNC
            else target.call
        )
        return attr, target

    unpacked: _IP.Bindable = reflect.sig.project(target)
    match unpacked:
        case staticmethod() | classmethod() | property():
            _attr = unpacked
        case _:
            _attr = staticmethod(unpacked)

    return _attr, FireDTO.create(_attr, name=name, bind=False)
