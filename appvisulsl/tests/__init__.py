import os

# The interface is tested without a screen, this must be set before using Toga
os.environ["TOGA_BACKEND"] = "toga_dummy"

# On Android, appvisulsl must be imported before pylsl
import appvisulsl  # noqa: E402, F401
