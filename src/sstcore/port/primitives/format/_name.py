"""
Format and Parse Names in both directions

- NamePattern: pure compilation + core format/extract

- FormatNormalizer: Convert List|Tuple to Dict and sanitize items
- ExtractNormalizer: Convert Path to str and sanitze increments

- BidirectionalName: Dispatch input as unified External Access Point 󰣏

- NameParser: Facade and Final Assembly 󰣏

                     DependencyLevel.sstcore.port.structures[0.1:1]
"""

__all__: list[str] = [
    "NamePattern",
    "FormatNormalizer",
    "ExtractNormalizer",
    "BidirectionalName",
    "MissingDispatchTypeError",
    "NameParser",
]

# TASK: Parametrization

import re
import string
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar, overload

from ... import naming
from ..._types import Types as _T  # noqa:N814
from ..._zero import portlink1
from ...raising import SstPortError
from ._fmt import rich_colorize

type Keys = tuple[str, ...]  # IDEA: move reflect.clsname here!!


class NameView:  # NOTE: only internally used, do Not place in __all__
    pattern: str
    keys: _T.Tuple[str]

    _color: ClassVar[str] = "cyan"

    @property
    def color(self) -> str:
        return self._color

    @color.setter
    def color(self, color: str, /) -> None:
        type(self)._color = color

    @property
    def _short(self) -> str:
        return f"{len(self.keys)}:"

    def __str__(self):
        return f"{type(self).__name__}[{self._short}]"

    def __repr__(self):
        _name = s[0:-1] if (s := f"{self}").endswith("]") else ""
        _keys = ", ".join(self.keys)
        return f"{_name} | '{self.pattern}' -> {{{_keys}}}]"

    def __rich__(self):
        """Final goal: all keys in pattern same color as extracted"""
        _name = rich_colorize(type(self).__name__, self.color)
        _keys = ", ".join(rich_colorize(k, self.color) for k in self.keys)
        return f"{_name}[{self._short} | '{self.pattern}' -> {{{_keys}}}]"


@portlink1(naming.NamingPattern)
class NamePattern(NameView):
    def __init__(self, pattern: str, **_kwargs: Any) -> None:
        self.update(pattern)

    def update(self, pattern: str) -> None:
        self._regex, self.keys = self.compile(pattern)
        self.pattern: str = pattern

    @staticmethod
    def compile(pattern: str, /) -> tuple[re.Pattern, Keys]:

        keys: list[str] = []
        regex_parts: list[str] = ["^"]
        parsed: Iterable = string.Formatter().parse(pattern)

        for literal_text, field_name, _format_spec, _conversion in parsed:
            # CHECK: formatspec!?
            if literal_text:
                regex_parts.append(re.escape(literal_text))
            if field_name is not None:
                keys.append(field_name)
                regex_parts.append(f"(?P<{field_name}>.+?)")
        regex_parts.append("$")

        return re.compile("".join(regex_parts)), tuple(keys)

    def render(self, keys: dict[str, str]) -> str:
        if missing := set(self.keys) - set(keys.keys()):
            raise ValueError(f"{self} Missing keys: {missing}")
        return self.pattern.format(**keys)

    def extract(self, name: str) -> dict[str, str]:
        if match := self._regex.match(name):
            return match.groupdict()
        raise ValueError(f"No match for {self}: {name}")


@portlink1(naming.FormatNormalize)
class FormatNormalizer(NamePattern):
    def __init__(
        self,
        pattern: str,
        datetime_format: str = "%Y-%m-%d_%H-%M-%S",
        **kwargs,
    ):
        self.datetime_format: str = datetime_format
        super().__init__(pattern, **kwargs)

    def normalize_keys(
        self, target: dict[str, str | datetime] | list[Any] | tuple[Any, ...]
    ) -> dict[str, str]:
        """Convert datetimes with predefined format"""

        keys: dict[str, str | datetime] = (
            target
            if isinstance(target, dict)
            else {key: target[i] for i, key in enumerate(self.keys)}
        )
        return {
            key: (
                f"{val:{self.datetime_format}}"
                if isinstance(val, datetime)
                # LATER: make this like configurable
                else f"{val.__name__}"
                if isinstance(val, type)
                else val
            )
            for key, val in keys.items()
        }

    def render(self, keys: dict | list | tuple) -> str:
        keys: dict[str, str] = self.normalize_keys(keys)
        return super().render(keys)


@portlink1(naming.ExtractNormalize)
class ExtractNormalizer(NamePattern):
    def __init__(
        self,
        pattern: str,
        strip_extension: bool = False,
        strip_increments: bool = False,
        **kwargs: Any,
    ):
        self.strip_extension: bool = strip_extension
        self.strip_increments: bool = strip_increments
        super().__init__(pattern, **kwargs)

    def normalize_name(self, target: Path | str) -> str:
        """Normalize type and strip PathGuard increments"""
        name: str = (  # resolve Path to string
            target
            if not isinstance(target, Path)
            else (target.stem if self.strip_extension else target.name)
        )
        return (  # remove Increment *_3.md when flag is set
            name
            if not self.strip_increments
            else re.sub(pattern=r"_\d+(?=\.|$)", repl="", string=name)
        )

    def extract(self, name: Path | str) -> dict[str, str]:
        clean_string: str = self.normalize_name(name)
        return super().extract(clean_string)


@portlink1(naming.BidirectNaming)
class BidirectionalName(NamePattern):
    """Route the Calls trough the right channel"""

    @overload
    def safe(self, target: Path | str, /) -> dict[str, str] | None: ...
    @overload
    def safe(self, target: dict | list | tuple, /) -> str | None: ...
    def safe(self, target: Any, /) -> dict[str, str] | str | None:
        try:
            return self(target)
        except ValueError, MissingDispatchTypeError:
            return None

    @overload
    def __call__(self, target: Path | str, /) -> dict[str, str]: ...
    @overload
    def __call__(self, target: dict | list | tuple, /) -> str: ...
    def __call__(self, target: Any, /) -> dict[str, str] | str:
        match target:
            case Path() | str():
                return self.extract(target)
            case dict() | list() | tuple():
                return self.render(target)
        raise MissingDispatchTypeError(target)


class MissingDispatchTypeError[T](SstPortError, TypeError):
    # TASK: use TypeVar[T] for better message!
    def __init__(self, target: Any, *args: Any, types: tuple[type, ...] = ()):
        self.target = target
        self.available_types: tuple[type, ...] = types
        msg = f"No Dispatch available for {target}[{type(target).__name__}]"  # use T
        super().__init__(msg, *(target, *args))


@portlink1(naming.NameParsing)
class NameParser(BidirectionalName, FormatNormalizer, ExtractNormalizer):
    """
    󰣏 Toggle Keyword and String Representation 󰣏

    - Unite the Format and Extract Pipeline
    - Start as new Root for many Parsed Names
    """
