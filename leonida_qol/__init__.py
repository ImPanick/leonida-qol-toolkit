"""Portable offline QoL logic. No native game adapter is included."""

from .config import FeatureToggles, ToolkitConfig
from .core import Toolkit
from .errors import OutcomeUnknown, ToolkitError

__all__ = ["FeatureToggles", "ToolkitConfig", "Toolkit", "ToolkitError", "OutcomeUnknown"]
__version__ = "0.1.0"
