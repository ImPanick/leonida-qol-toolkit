"""Known refusals are distinct from commands whose outcome cannot be known."""


class ToolkitError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


class OutcomeUnknown(RuntimeError):
    """A host may have committed a command. Never retry automatically."""
