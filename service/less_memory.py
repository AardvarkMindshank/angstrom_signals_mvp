"""🧠 Keeps the data service inside Render's 512 MB (30 Dec 2026: George's readings took it over).

pandas-ta imports numba, a compiler, for a few small loops: about 100 to 200 MB held for as long as the service runs, and no faster on the few
thousand candles we read. light() puts a stand-in where numba would be, so the same Python runs uncompiled; every indicator the app takes from it comes out
the same to the last digit (tests/test_less_memory.py). Only the service does this, before anything imports pandas-ta. trim() hands freed memory back to the system."""
from __future__ import annotations

import ctypes
import gc
import sys
import types


def light() -> bool:
    """False when numba is already loaded: too late to save anything."""
    if "numba" in sys.modules:
        return False

    def plain(*args, **options):
        return args[0] if len(args) == 1 and callable(args[0]) and not options else lambda f: f

    m = types.ModuleType("numba")
    m.njit = m.jit = plain
    m.__version__ = "0"
    sys.modules["numba"] = m
    try:
        ctypes.CDLL("libc.so.6").mallopt(-8, 2)             # M_ARENA_MAX: threads share two memory pools instead of keeping one each
    except (OSError, AttributeError):
        pass
    return True


def trim() -> None:
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):                       # not Linux
        pass
