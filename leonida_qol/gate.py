"""One bounded operation namespace and lock per toolkit instance."""
from __future__ import annotations

from threading import RLock
from uuid import uuid4

from .errors import ToolkitError
from .models import Capability, Context, Focus, identifier
from .runtime import Runtime
from .safety import require_capability, require_safe


class Gate:
    MAX_OPERATIONS = 256

    def __init__(self, runtime: Runtime, instance_id: str | None = None) -> None:
        self.runtime = runtime
        self.lock = RLock()
        self.closed = False
        self.in_notification = False
        self._instance_id = identifier(instance_id if instance_id is not None else uuid4().hex)
        if len(self._instance_id) > 64:
            raise ToolkitError("instance_id", "Toolkit instance IDs are limited to 64 characters.")
        self._counter = 0

    def context(self, enabled: bool, capability: Capability, focus: Focus) -> Context:
        if self.closed:
            raise ToolkitError("closed", "Toolkit has been closed.")
        if self.in_notification:
            raise ToolkitError("notification_reentry", "Time-jump observers cannot submit new host actions.")
        if not enabled:
            raise ToolkitError("disabled", "Feature is disabled.")
        require_capability(self.runtime.manifest, capability)
        snapshot = self.runtime.snapshot()
        require_safe(snapshot, focus)
        return snapshot

    def next_id(self) -> str:
        if self._counter >= self.MAX_OPERATIONS:
            raise ToolkitError("operation_limit", "Session operation limit reached; close this toolkit instance.")
        self._counter += 1
        return f"qol:{self._instance_id}:{self._counter}"
