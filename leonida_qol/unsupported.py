"""Explicit absent-host implementation: no game lookup, file I/O or fallback."""
from __future__ import annotations

from .errors import ToolkitError
from .handling_models import HandlingBaseline, HandlingLease, HandlingPreview
from .models import (
    Account, Context, Focus, HostKind, Identity, Manifest, Mode, Outfit, OutfitLease,
    OutfitPreview, RestRequest, RestoreResult, TimeJump, TransactionReceipt, TransactionRequest, Wardrobe,
)


class UnsupportedRuntime:
    @property
    def manifest(self) -> Manifest:
        return Manifest("no-native-adapter", HostKind.UNSUPPORTED, frozenset())

    def snapshot(self) -> Context:
        return Context(Identity("unattached-session", "unattached-profile", "unattached-character", 0),
                       0, 0, 0, 0, Mode.UNKNOWN, Focus.OTHER)

    @staticmethod
    def _refuse() -> None:
        raise ToolkitError("unsupported_host", "No native runtime is included or attached.")

    def account(self) -> Account:
        self._refuse()
        raise AssertionError("unreachable")

    def transact(self, request: TransactionRequest) -> TransactionReceipt:
        self._refuse()
        raise AssertionError("unreachable")

    def capture_outfit(self, expected: Context) -> Outfit:
        self._refuse()
        raise AssertionError("unreachable")

    def wardrobe(self, expected: Context) -> Wardrobe:
        self._refuse()
        raise AssertionError("unreachable")

    def apply_outfit(self, preview: OutfitPreview) -> OutfitLease:
        self._refuse()
        raise AssertionError("unreachable")

    def restore_outfit(self, lease: OutfitLease) -> RestoreResult:
        self._refuse()
        raise AssertionError("unreachable")

    def release_outfit(self, lease: OutfitLease) -> None:
        self._refuse()

    def advance_time(self, request: RestRequest) -> TimeJump:
        self._refuse()
        raise AssertionError("unreachable")

    def read_handling(self, expected: Context) -> HandlingBaseline:
        self._refuse()
        raise AssertionError("unreachable")

    def apply_handling(self, preview: HandlingPreview) -> HandlingLease:
        self._refuse()
        raise AssertionError("unreachable")

    def restore_handling(self, lease: HandlingLease) -> RestoreResult:
        self._refuse()
        raise AssertionError("unreachable")
