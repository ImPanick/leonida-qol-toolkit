"""Durable exact offline ATM intents. Never a balance database or native save."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import json
from pathlib import Path
import sqlite3
from threading import RLock

from .errors import ToolkitError
from .jsonio import decode
from .models import Direction, TransactionReceipt, WorldStamp, identifier, integer
from .paths import database_path


class IntentState(str, Enum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    SUBMITTED = "submitted"
    APPLIED = "applied"
    REFUSED = "refused"
    CANCELLED = "cancelled"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class ATMIntent:
    intent_id: str
    profile: str
    world: WorldStamp
    units: int
    direction: Direction
    decimals: int
    schema_version: int = 1

    def __post_init__(self) -> None:
        identifier(self.intent_id)
        identifier(self.profile)
        integer(self.units, "intent units", 1)
        integer(self.decimals, "intent decimals", 0, 4)
        if not isinstance(self.world, WorldStamp) or not isinstance(self.direction, Direction):
            raise ToolkitError("intent", "Typed intent world and direction required.")
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ToolkitError("intent_version", "Unknown intent schema.")


def parse_intent(value: object) -> ATMIntent:
    fields = {"intent_id", "profile", "world", "units", "direction", "decimals", "schema_version"}
    if not isinstance(value, dict) or set(value) != fields or not isinstance(value["world"], dict):
        raise ToolkitError("intent_schema", "Invalid stored intent shape.")
    try:
        return ATMIntent(value["intent_id"], value["profile"], WorldStamp(**value["world"]), value["units"],
                         Direction(value["direction"]), value["decimals"], value["schema_version"])
    except (TypeError, ValueError) as exc:
        if isinstance(exc, ToolkitError):
            raise
        raise ToolkitError("intent_schema", "Invalid stored intent values.") from exc


class IntentJournal:
    LIMIT = 1_000

    def __init__(self, directory: Path, *, timeout: float = 1.0) -> None:
        self._lock = RLock()
        self._connection: sqlite3.Connection | None = None
        try:
            self.path, created = database_path(directory, "intents.sqlite3")
            connection = sqlite3.connect(self.path, timeout=timeout, check_same_thread=False)
            self._connection = connection
            connection.execute("PRAGMA trusted_schema=OFF")
            connection.execute("PRAGMA synchronous=FULL")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if created:
                with connection:
                    connection.execute("BEGIN IMMEDIATE")
                    connection.execute("CREATE TABLE intents (intent_id TEXT PRIMARY KEY, payload TEXT NOT NULL, state TEXT NOT NULL, receipt TEXT)")
                    connection.execute("PRAGMA user_version=1")
            elif version != 1:
                raise ToolkitError("intent_storage_version", "Unsupported intent journal version; file preserved.")
            columns = tuple(row[1] for row in connection.execute("PRAGMA table_info(intents)"))
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if columns != ("intent_id", "payload", "state", "receipt") or tables != {"intents"}:
                raise ToolkitError("intent_storage_schema", "Unknown intent journal schema.")
            if connection.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger','view') LIMIT 1").fetchone():
                raise ToolkitError("intent_storage_schema", "Unexpected journal triggers/views.")
            if connection.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ToolkitError("intent_storage_corrupt", "Intent journal failed integrity check.")
            self.list()
        except (OSError, sqlite3.Error, ToolkitError) as exc:
            self.close()
            if isinstance(exc, ToolkitError):
                raise
            raise ToolkitError("intent_storage", f"Cannot open intent journal: {exc}") from exc

    @property
    def connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise ToolkitError("intent_closed", "Intent journal is closed.")
        return self._connection

    def prepare(self, intent: ATMIntent) -> None:
        if not isinstance(intent, ATMIntent):
            raise ToolkitError("intent", "A typed intent is required.")
        payload = json.dumps(asdict(intent), sort_keys=True)
        with self._lock:
            try:
                with self.connection:
                    self.connection.execute("BEGIN IMMEDIATE")
                    previous = self.connection.execute("SELECT payload FROM intents WHERE intent_id=?", (intent.intent_id,)).fetchone()
                    if previous:
                        if previous[0] != payload:
                            raise ToolkitError("intent_collision", "Intent ID has different immutable contents.")
                        return
                    if self.connection.execute("SELECT COUNT(*) FROM intents").fetchone()[0] >= self.LIMIT:
                        raise ToolkitError("intent_limit", "Journal reached its 1,000-intent bound; preserve an archive before starting another journal.")
                    self.connection.execute("INSERT INTO intents VALUES (?,?,?,NULL)", (intent.intent_id, payload, IntentState.DRAFT.value))
            except sqlite3.Error as exc:
                raise ToolkitError("intent_write", f"Intent transaction failed: {exc}") from exc

    def get(self, intent_id: str) -> tuple[ATMIntent, IntentState, TransactionReceipt | None]:
        identifier(intent_id)
        with self._lock:
            try:
                row = self.connection.execute("SELECT payload,state,receipt FROM intents WHERE intent_id=?", (intent_id,)).fetchone()
                if row is None:
                    raise ToolkitError("intent_missing", "Intent ID does not exist.")
                intent = parse_intent(decode(row[0], maximum_bytes=8_192))
                if intent.intent_id != intent_id:
                    raise ToolkitError("intent_corrupt", "Stored intent ID differs from its row key.")
                state = IntentState(row[1])
                receipt = None
                if row[2] is not None:
                    data = decode(row[2], maximum_bytes=8_192)
                    if not isinstance(data, dict) or set(data) != {"operation_id", "units", "direction", "cash", "bank"}:
                        raise ToolkitError("intent_corrupt", "Malformed stored receipt.")
                    receipt = TransactionReceipt(data["operation_id"], data["units"], Direction(data["direction"]), data["cash"], data["bank"])
                    self._validate_receipt(intent, receipt)
                if (state is IntentState.APPLIED) != (receipt is not None):
                    raise ToolkitError("intent_corrupt", "Receipt/state invariant is broken.")
                return intent, state, receipt
            except (sqlite3.Error, ValueError, TypeError) as exc:
                if isinstance(exc, ToolkitError):
                    raise
                raise ToolkitError("intent_read", f"Cannot read intent: {exc}") from exc

    @staticmethod
    def _validate_receipt(intent: ATMIntent, receipt: TransactionReceipt) -> None:
        if not isinstance(receipt, TransactionReceipt) or (receipt.operation_id, receipt.units, receipt.direction) != (intent.intent_id, intent.units, intent.direction):
            raise ToolkitError("intent_receipt", "Receipt does not match the exact intent.")
        integer(receipt.units, "receipt units", 1)
        if not isinstance(receipt.direction, Direction):
            raise ToolkitError("intent_receipt", "Receipt direction must be typed.")
        integer(receipt.cash, "receipt cash")
        integer(receipt.bank, "receipt bank")

    def transition(self, intent_id: str, expected: IntentState, target: IntentState, receipt: TransactionReceipt | None = None) -> None:
        legal = {IntentState.DRAFT: {IntentState.CONFIRMED, IntentState.CANCELLED},
                 IntentState.CONFIRMED: {IntentState.SUBMITTED, IntentState.CANCELLED},
                 IntentState.SUBMITTED: {IntentState.APPLIED, IntentState.REFUSED, IntentState.UNCERTAIN}}
        if not isinstance(expected, IntentState) or not isinstance(target, IntentState) or target not in legal.get(expected, set()):
            raise ToolkitError("intent_transition", "Illegal intent state transition.")
        with self._lock:
            try:
                with self.connection:
                    self.connection.execute("BEGIN IMMEDIATE")
                    intent, state, _ = self.get(intent_id)
                    if state is not expected:
                        raise ToolkitError("intent_conflict", "Intent state changed; operation refused.")
                    if target is IntentState.APPLIED:
                        self._validate_receipt(intent, receipt)
                    elif receipt is not None:
                        raise ToolkitError("intent_receipt", "Only applied intents may store a receipt.")
                    payload = json.dumps(asdict(receipt)) if receipt is not None else None
                    self.connection.execute("UPDATE intents SET state=?,receipt=? WHERE intent_id=? AND state=?",
                                            (target.value, payload, intent_id, expected.value))
            except sqlite3.Error as exc:
                raise ToolkitError("intent_write", f"Intent transition failed: {exc}") from exc

    def list(self) -> tuple[tuple[ATMIntent, IntentState, TransactionReceipt | None], ...]:
        with self._lock:
            try:
                rows = self.connection.execute("SELECT intent_id FROM intents ORDER BY intent_id LIMIT ?", (self.LIMIT + 1,)).fetchall()
                if len(rows) > self.LIMIT:
                    raise ToolkitError("intent_limit", "Journal exceeds its supported capacity.")
                return tuple(self.get(row[0]) for row in rows)
            except sqlite3.Error as exc:
                raise ToolkitError("intent_read", f"Cannot list intents: {exc}") from exc

    def unresolved(self) -> bool:
        with self._lock:
            try:
                states = tuple(state.value for state in IntentState)
                placeholders = ",".join("?" for _ in states)
                invalid = self.connection.execute(f"SELECT 1 FROM intents WHERE state NOT IN ({placeholders}) LIMIT 1", states).fetchone()
                if invalid:
                    raise ToolkitError("intent_corrupt", "Journal contains an unknown intent state.")
                return self.connection.execute("SELECT 1 FROM intents WHERE state IN (?,?) LIMIT 1",
                                               (IntentState.SUBMITTED.value, IntentState.UNCERTAIN.value)).fetchone() is not None
            except sqlite3.Error as exc:
                raise ToolkitError("intent_read", f"Cannot inspect unresolved intents: {exc}") from exc

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def __enter__(self) -> IntentJournal:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
