"""
Run Flags on ExplainedTuple

-
"""

# NEXT: combine with ._sigspecting

from sstcore.port.inspecting import LspViolation

flag = LspViolation.POS_ONLY_RENAMED
print(f"{flag}")
print(f"{flag:b}")
print(f"{flag:d}")
print(f"{flag:t}")
print(f"{flag:e}")
print(f"{flag:it}")
print()
print(f"{flag:n}")
print()

preset = LspViolation.HOOK_PLUGIN
print(f"{preset:t}")
print()

combo = LspViolation.POS_ONLY_RENAMED | LspViolation.DROPPED_VAR_POS
print(f"{combo:t}")
print(f"{combo:tn}")
print(f"{combo:n}")
print()

x = ~LspViolation.ZERO
print(f"XXX::: {x}")
