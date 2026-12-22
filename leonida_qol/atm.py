"""Precise, one-shot ATM requests. The host remains the economic authority."""
from __future__ import annotations

from .errors import OutcomeUnknown, ToolkitError
from .gate import Gate
from .intents import ATMIntent, IntentJournal, IntentState
from .models import Account, Capability, Direction, Focus, TransactionReceipt, TransactionRequest, integer
from .money import AmountFormat, parse_amount


def check_funds(account: Account, direction: Direction, units: int) -> None:
    account.rules.validate(units)
    if not isinstance(direction, Direction):
        raise ToolkitError("direction", "Select deposit or withdraw.")
    source, destination = (account.cash, account.bank) if direction is Direction.DEPOSIT else (account.bank, account.cash)
    if units > source:
        raise ToolkitError("funds", "Insufficient funds for this transaction.")
    if destination > account.capacity - units:
        raise ToolkitError("capacity", "Destination balance would exceed the host's limit.")


class ATMController:
    def __init__(self, gate: Gate, enabled: bool, journal: IntentJournal | None = None) -> None:
        self._gate, self._enabled = gate, enabled
        self._requests: dict[str, TransactionRequest] = {}
        self._states: dict[str, str] = {}
        self._receipts: dict[str, TransactionReceipt] = {}
        self._uncertain = False
        self._journal = journal

    @property
    def needs_reconciliation(self) -> bool:
        return self._uncertain or (self._journal is not None and self._journal.unresolved())

    def quote(self, text: str, direction: Direction, number_format: AmountFormat = AmountFormat.DOT) -> TransactionRequest:
        with self._gate.lock:
            if self.needs_reconciliation:
                raise ToolkitError("atm_uncertain", "A prior transaction has an unknown outcome; host reconciliation is required.")
            context = self._gate.context(self._enabled, Capability.ATM_EXACT, Focus.ATM)
            account = self._gate.runtime.account()
            units = parse_amount(text, account.rules, number_format)
            check_funds(account, direction, units)
            request = TransactionRequest(self._gate.next_id(), context, account.revision, direction, units)
            if self._journal is not None:
                self._journal.prepare(ATMIntent(request.operation_id, context.identity.profile, context.world, units, direction, account.rules.decimals))
                if self._journal.get(request.operation_id)[1] is not IntentState.DRAFT:
                    raise ToolkitError("intent_collision", "This operation ID is already reserved by a prior intent.")
            self._requests[request.operation_id] = request
            self._states[request.operation_id] = "quoted"
            self._gate.emit("atm.intent", request.operation_id, context, "draft")
            return request

    def cancel(self, operation_id: str) -> None:
        with self._gate.lock:
            if self._states.get(operation_id) != "quoted":
                raise ToolkitError("atm_state", "Only a pending quote can be cancelled.")
            if self._journal is not None:
                self._journal.transition(operation_id, IntentState.DRAFT, IntentState.CANCELLED)
            self._states[operation_id] = "cancelled"
            self._gate.emit("atm.intent", operation_id, self._requests[operation_id].context, "cancelled")

    def submit(self, operation_id: str) -> TransactionReceipt:
        with self._gate.lock:
            if operation_id in self._receipts:
                return self._receipts[operation_id]
            if self._journal is not None:
                try:
                    _, state, stored = self._journal.get(operation_id)
                except ToolkitError as exc:
                    if exc.code != "intent_missing":
                        raise
                else:
                    if state is IntentState.APPLIED and stored is not None:
                        return stored
            if self._states.get(operation_id) != "quoted":
                raise ToolkitError("atm_state", "Quote is missing, cancelled, failed, or already submitted.")
            if self.needs_reconciliation:
                raise ToolkitError("atm_uncertain", "Host reconciliation is required before another transaction.")
            self._gate.context(self._enabled, Capability.ATM_EXACT, Focus.ATM)
            request = self._requests[operation_id]
            if self._journal is not None:
                state = self._journal.get(operation_id)[1]
                if state is IntentState.DRAFT:
                    self._journal.transition(operation_id, IntentState.DRAFT, IntentState.CONFIRMED)
                self._journal.transition(operation_id, IntentState.CONFIRMED, IntentState.SUBMITTED)
            self._states[operation_id] = "submitted"
            try:
                receipt = self._gate.runtime.transact(request)
            except ToolkitError:
                self._states[operation_id] = "refused"
                if self._journal is not None:
                    try:
                        self._journal.transition(operation_id, IntentState.SUBMITTED, IntentState.REFUSED)
                    except Exception as exc:
                        self._uncertain = True
                        raise OutcomeUnknown("Host refused, but journal reconciliation is required.") from exc
                raise
            except Exception as exc:
                self._states[operation_id] = "uncertain"
                self._uncertain = True
                self._mark_unknown(operation_id)
                raise OutcomeUnknown("Transaction outcome is unknown; automatic retry is blocked.") from exc
            try:
                if not isinstance(receipt, TransactionReceipt) or (receipt.operation_id, receipt.units, receipt.direction) != (operation_id, request.units, request.direction):
                    raise OutcomeUnknown("Host returned an uncorrelated transaction receipt.")
                integer(receipt.units, "receipt units", 1)
                if not isinstance(receipt.direction, Direction):
                    raise OutcomeUnknown("Host returned an untyped transaction direction.")
                integer(receipt.cash, "receipt cash")
                integer(receipt.bank, "receipt bank")
                if self._journal is not None:
                    self._journal.transition(operation_id, IntentState.SUBMITTED, IntentState.APPLIED, receipt)
            except Exception as exc:
                self._states[operation_id] = "uncertain"
                self._uncertain = True
                self._mark_unknown(operation_id)
                raise OutcomeUnknown("Transaction outcome is unknown; automatic retry is blocked.") from exc
            self._states[operation_id] = "applied"
            self._receipts[operation_id] = receipt
            self._gate.emit("atm.intent", operation_id, request.context, "applied")
            return receipt

    def _mark_unknown(self, operation_id: str) -> None:
        if self._journal is not None:
            try:
                self._journal.transition(operation_id, IntentState.SUBMITTED, IntentState.UNCERTAIN)
            except Exception:
                pass  # The pre-submit durable row remains unresolved; never retry.
