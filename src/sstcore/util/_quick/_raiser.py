"""
Fast Setup of Raiser Prints

- to be refactored...

"""

from ...port._error import SstError
from ...port.primitives import Var
from ...port.structures import GateRaiser

if __name__ == "__main__":
    from rich import print
    from rich.panel import Panel
    from rich.text import Text

    print("enum_member")
    print(f"{GateRaiser.enum_member}")
    print(f"{GateRaiser.enum_member.test_input}")
    print(f"{GateRaiser.enum_member.assemble_test()}")
    print()
    print("deco1")
    print(f"{GateRaiser.deco1}")
    print(f"{GateRaiser.deco1.test_input}")
    print(f"{GateRaiser.deco1.assemble_test()}")
    print()

    def _panel(text, style="cyan", /):
        print(Panel(text, style=style))

    def show(raiser_attr: Var):
        _panel(f"{raiser_attr.name}")
        print(f"--- {raiser_attr.value}")
        print(f"{raiser_attr.value!r}")
        print()
        print("Var")
        # for var in Kwargs.vars(raiser_attr.value):
        #     print(f"{var}")
        #     print()
        #     print(f"{var=}")
        #     print()
        #     print(var)

    def create_safe(error_attr):
        try:
            return error_attr.value.assemble_test()
        except Exception as error:
            _panel(f"CREATE FAIL: {error}", "b black on yellow")

    def launch_safe(sst_error):
        try:
            print("Start of:", sst_error)
            if isinstance(sst_error, BaseException):
                _panel("RAISE", "bold white on purple3")
                raise sst_error
            else:
                _panel(f"Nothing to raise: {sst_error}", "green")
                pass
        except Exception as error:
            if isinstance(error, SstError):
                _panel(f"Error: {sst_error}", "red")
                pass
            else:
                _panel(f"LAUNCH FAIL: {error}", "b black on yellow")
                pass
            print(f"{error}")
            print(f"{error=}")
            print(error)
        finally:
            print(Text(" " * 80, style="on blue", justify="full"))

    # print("deco1-manual", _d1 := GateRaiser.deco1(int, "hello"))
    # launch_safe(_d1)

    for error_attr in GateRaiser:
        show(error_attr)
        # if sst_error := create_safe(error_attr):
        #     launch_safe(sst_error)
