"""
Define the Shape of Exceptions

- SstCoreError: The Root
                                                       DependencyLevel[0]
"""

__all__: list[str] = [
    "SstCoreError",
]


from ..brick import reflect
from ..brick.color.box import Colors
from ..port.color import Color
from ..port.event._dto import _ET, LogDTO, PanelDTO
from ..port.event._param import FrameSpec
from ..port.primitives import Params
from ..port.raising import SstError

c = Colors()


class SstCoreError(SstError):
    """Define the View and Behaviour of Custom Errors"""

    def __init__(self, *args, **kwargs) -> None:
        """Text the final Message and Capture all Arg/Kwargs"""
        # TODO: maybe earlier?
        super().__init__(*args, **kwargs)
        self.params: Params = Params(self._args, self._kwargs)

    def __log__(self) -> LogDTO:
        """Provide Structured Data for Log"""
        return LogDTO(
            message=f"{self}" or self.name,
            level="ERROR",
            metrics={"args": self.params.args, "kwargs": self.params.kwargs},
            extra={"error_type": self.name},
        )

    def __cli__(self) -> PanelDTO:
        """Provide Data Transfer Object for Command Line Interface"""

        # LATER: better table creation, similar to dict-like approach:
        # - title: text starting at predefined length
        # - use f-string with length cut, maybe by longest title or default
        # - difficulty: sorting! derived errors want to modify order

        lines: list[_ET.CliSpec] = [
            f"{c.r(self.name)} {self.summary()}",  # ignore empty space
            f"{c.c('args')}    {f'{self.params.args:b}' or 'nothing attached'}",
            # NEXT: check format specs
            f"{c.c('kwargs')}  {f'{self.params.kwargs:b}' or 'nothing attached'}",
            *("" if self._causing_error else []),  # \newline or nothing
            *(self._causing_error if self._causing_error else []),
        ]

        return PanelDTO(  # NEXT: use DtoFactory
            content=tuple(self._modify_scroll(lines)),
            frame=FrameSpec(topic=self.__rich__(), topic_color=Color.RED),
        )

    def _modify_scroll(self, lines: list[_ET.CliSpec]) -> list[_ET.CliSpec]:
        """Customize Lines displayed inside CLI Panel"""
        return lines

    @property
    def _short(self) -> str:
        """Set Optional Content for Header Line in CLI Panel"""
        return ""  # WARN: hole for empty? maybe use None

    @property
    def _causing_error(self) -> list[_ET.CliSpec]:
        """Panel Lines"""
        scroll_for_error_that_caused_this_error: list[_ET.CliSpec] = []
        if reraised_error := (self.__cause__ or self.__context__):
            scroll_for_error_that_caused_this_error += [
                f"{c.r('ReRaised')} {c.r(reflect.clsname(reraised_error))}",
                f"{reraised_error}",
            ]
        return scroll_for_error_that_caused_this_error

    def summary(self, *_args, max_len=60, **_kwargs) -> str:
        """Cut header line to ensure max length"""
        header_len: int = len(self.name) - 1 - len(self._short)
        if (to_long := max_len - header_len) < 0:
            # TASK: check ..format.text
            # LATER:: create entire header? use f-string < max_len
            # something like: header = f"{f'{self.name} {self._short}': < 60}"
            return f"{self._short[: (to_long - 3)]}..."
        return self._short

    # --- Views

    def __repr__(self):
        """Provide Structured Data flattened to string"""
        attributes: list[str] = [f"args={self.args!r}"]
        attributes.extend(
            f"{k}={v!r}" for k, v in vars(self).items() if not k.startswith("_")
        )
        return f"{self.name}({', '.join(attributes)})"

    def __rich__(self) -> str:
        """Provide colorized Name"""
        # TASK: check ..format.text
        # LATER:: create entire header? use f-string < max_len
        # something like: header = f"{f'{self.name} {self._short}': < 60}"
        return f"{self.name[:-5]}{c.red('Error')}"
