"""Portable offline QoL logic. Native plugin and legacy Lua add-on are separate distributions."""

from .config import FeatureToggles, ToolkitConfig
from .core import Toolkit
from .errors import OutcomeUnknown, ToolkitError

__all__ = ["FeatureToggles", "ToolkitConfig", "Toolkit", "ToolkitError", "OutcomeUnknown"]
__version__ = "0.4.0"
