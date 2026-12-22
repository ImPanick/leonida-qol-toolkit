"""Runtime boundary. Implementations must enforce atomic validation, not just reads.

There is no native implementation in this distribution. See docs/runtime-contract.md.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from .models import (
    Account, Context, Manifest, Outfit, OutfitLease, OutfitPreview,
    RestRequest, RestoreResult, TimeJump, TransactionReceipt, TransactionRequest, Wardrobe,
)


@runtime_checkable
class Runtime(Protocol):
    @property
    def manifest(self) -> Manifest: ...

    def snapshot(self) -> Context: ...

    def account(self) -> Account: ...

    def transact(self, request: TransactionRequest) -> TransactionReceipt: ...

    def capture_outfit(self, expected: Context) -> Outfit: ...

    def wardrobe(self, expected: Context) -> Wardrobe: ...

    def apply_outfit(self, preview: OutfitPreview) -> OutfitLease: ...

    def restore_outfit(self, lease: OutfitLease) -> RestoreResult: ...

    def release_outfit(self, lease: OutfitLease) -> None: ...

    def advance_time(self, request: RestRequest) -> TimeJump: ...
