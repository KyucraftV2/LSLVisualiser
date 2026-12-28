import ctypes.util
import os
import sys

if hasattr(sys, "getandroidapilevel") and "PYLSL_LIB" not in os.environ:
    # pylsl doesn't know where to find liblsl on Android, it must be set before importing pylsl
    os.environ["PYLSL_LIB"] = ctypes.util.find_library("lsl") or ""
