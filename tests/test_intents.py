from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from leonida_qol import FeatureToggles, OutcomeUnknown, Toolkit, ToolkitConfig, ToolkitError
from leonida_qol.intents import ATMIntent, IntentJournal, IntentState
from leonida_qol.models import Direction, Focus, TransactionReceipt, WorldStamp
from leonida_qol.simulation import SimulationRuntime, SYNTHETIC_WORLD
from tests.support import Case


class IntentTests(Case):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.directory = Path(self.temporary.name) / "journal"
        self.intent = ATMIntent("intent-one", "local", WorldStamp(), 1_234, Direction.DEPOSIT, 2)

    def tearDown(self):
        self.temporary.cleanup()

    def test_exact_draft_confirmation_and_cancel_never_execute(self):
        with IntentJournal(self.directory) as journal:
            journal.prepare(self.intent)
            journal.transition(self.intent.intent_id, IntentState.DRAFT, IntentState.CONFIRMED)
            self.assertEqual(journal.get(self.intent.intent_id)[:2], (self.intent, IntentState.CONFIRMED))
            journal.transition(self.intent.intent_id, IntentState.CONFIRMED, IntentState.CANCELLED)
            self.assertFalse(journal.unresolved())

    def test_idempotent_prepare_and_collision(self):
        with IntentJournal(self.directory) as journal:
            journal.prepare(self.intent)
            journal.prepare(self.intent)
            self.assertEqual(len(journal.list()), 1)
            self.assert_code("intent_collision", journal.prepare, replace(self.intent, units=1_235))

    def test_illegal_transitions_and_stale_cas_refused(self):
        with IntentJournal(self.directory) as journal:
            journal.prepare(self.intent)
            self.assert_code("intent_transition", journal.transition, self.intent.intent_id, IntentState.DRAFT, IntentState.APPLIED)
            self.assert_code("intent_conflict", journal.transition, self.intent.intent_id, IntentState.CONFIRMED, IntentState.SUBMITTED)
            self.assertEqual(journal.get(self.intent.intent_id)[1], IntentState.DRAFT)

    def test_receipt_matches_exact_intent_and_roundtrip(self):
        with IntentJournal(self.directory) as journal:
            journal.prepare(self.intent)
            journal.transition(self.intent.intent_id, IntentState.DRAFT, IntentState.CONFIRMED)
            journal.transition(self.intent.intent_id, IntentState.CONFIRMED, IntentState.SUBMITTED)
            receipt = TransactionReceipt(self.intent.intent_id, self.intent.units, self.intent.direction, 100, 200)
            self.assert_code("intent_receipt", journal.transition, self.intent.intent_id, IntentState.SUBMITTED, IntentState.APPLIED, replace(receipt, units=1))
            journal.transition(self.intent.intent_id, IntentState.SUBMITTED, IntentState.APPLIED, receipt)
        with IntentJournal(self.directory) as journal:
            self.assertEqual(journal.get(self.intent.intent_id)[2], receipt)
            self.assertFalse(journal.unresolved())

    def test_submitted_survives_restart_as_unresolved(self):
        with IntentJournal(self.directory) as journal:
            journal.prepare(self.intent)
            journal.transition(self.intent.intent_id, IntentState.DRAFT, IntentState.CONFIRMED)
            journal.transition(self.intent.intent_id, IntentState.CONFIRMED, IntentState.SUBMITTED)
        with IntentJournal(self.directory) as journal:
            self.assertTrue(journal.unresolved())
            self.assertEqual(journal.get(self.intent.intent_id)[1], IntentState.SUBMITTED)

    def make_core(self, journal, host=None):
        host = host if host is not None else SimulationRuntime()
        host.set_context(focus=Focus.ATM)
        return host, Toolkit(host, ToolkitConfig(FeatureToggles(atm=True)), intent_journal=journal)

    def test_durable_success_replay_after_core_restart_no_host_call(self):
        with IntentJournal(self.directory) as journal:
            host, core = self.make_core(journal)
            quote = core.atm.quote("12.34", Direction.DEPOSIT)
            receipt = core.atm.submit(quote.operation_id)
            core.close()
        with IntentJournal(self.directory) as journal:
            _, reopened = self.make_core(journal, host)
            self.assertEqual(reopened.atm.submit(quote.operation_id), receipt)
            self.assertEqual(host.transact_calls, 1)

    def test_lost_host_response_persists_and_blocks_restart(self):
        with IntentJournal(self.directory) as journal:
            host, core = self.make_core(journal)
            quote = core.atm.quote("1.00", Direction.DEPOSIT)
            host.fail_after_transaction = True
            with self.assertRaises(OutcomeUnknown):
                core.atm.submit(quote.operation_id)
            self.assertEqual(journal.get(quote.operation_id)[1], IntentState.UNCERTAIN)
        with IntentJournal(self.directory) as journal:
            _, reopened = self.make_core(journal, host)
            self.assert_code("atm_uncertain", reopened.atm.quote, "1.00", Direction.DEPOSIT)
            self.assertEqual(host.transact_calls, 1)

    def test_presubmit_disk_refusal_causes_zero_host_effects(self):
        with IntentJournal(self.directory) as journal:
            host, core = self.make_core(journal)
            quote = core.atm.quote("1.00", Direction.DEPOSIT)
            journal.connection.execute("PRAGMA query_only=ON")
            self.assert_code("intent_write", core.atm.submit, quote.operation_id)
            self.assertEqual(host.transact_calls, 0)
            journal.connection.execute("PRAGMA query_only=OFF")
            core.atm.submit(quote.operation_id)
            self.assertEqual(host.transact_calls, 1)

    def test_postcommit_journal_failure_is_unknown_and_not_retried(self):
        class FailedCommitJournal(IntentJournal):
            def transition(self, intent_id, expected, target, receipt=None):
                if target is IntentState.APPLIED:
                    raise ToolkitError("synthetic_disk_full", "Cannot record committed receipt")
                return super().transition(intent_id, expected, target, receipt)
        with FailedCommitJournal(self.directory) as journal:
            host, core = self.make_core(journal)
            quote = core.atm.quote("1.00", Direction.DEPOSIT)
            with self.assertRaises(OutcomeUnknown):
                core.atm.submit(quote.operation_id)
            self.assertTrue(journal.unresolved())
            self.assert_code("atm_state", core.atm.submit, quote.operation_id)
            self.assertEqual(host.transact_calls, 1)

    def test_known_host_refusal_recorded_before_effects(self):
        with IntentJournal(self.directory) as journal:
            host, core = self.make_core(journal)
            quote = core.atm.quote("1.00", Direction.DEPOSIT)
            host.set_context(scene_epoch=1)
            self.assert_code("stale_context", core.atm.submit, quote.operation_id)
            self.assertEqual(journal.get(quote.operation_id)[1], IntentState.REFUSED)
            self.assertEqual(host.account().cash, 100_000)
            self.assertFalse(journal.unresolved())

    def test_concurrent_confirmation_one_host_submission(self):
        with IntentJournal(self.directory) as journal:
            host, core = self.make_core(journal)
            quote = core.atm.quote("1.00", Direction.DEPOSIT)
            with ThreadPoolExecutor(2) as executor:
                receipts = list(executor.map(core.atm.submit, [quote.operation_id] * 2))
            self.assertEqual(receipts[0], receipts[1])
            self.assertEqual(host.transact_calls, 1)

    def test_immutable_binding_world_profile_and_exact_units(self):
        with IntentJournal(self.directory) as journal:
            host, core = self.make_core(journal)
            quote = core.atm.quote("1.23", Direction.WITHDRAW)
            intent = journal.get(quote.operation_id)[0]
            self.assertEqual((intent.world, intent.profile, intent.units), (SYNTHETIC_WORLD, host.snapshot().identity.profile, 123))

    def test_corrupt_unknown_schema_or_state_preserved(self):
        self.directory.mkdir()
        path = self.directory / "intents.sqlite3"
        path.write_bytes(b"bad database")
        self.assert_code("intent_storage", IntentJournal, self.directory)
        self.assertEqual(path.read_bytes(), b"bad database")
        path.unlink()
        with IntentJournal(self.directory) as journal:
            journal.prepare(self.intent)
            with journal.connection:
                journal.connection.execute("UPDATE intents SET state='invented'")
        before = path.read_bytes()
        self.assert_code("intent_read", IntentJournal, self.directory)
        self.assertEqual(path.read_bytes(), before)

    def test_capacity_bounds_and_invalid_units(self):
        with IntentJournal(self.directory) as journal:
            journal.LIMIT = 1
            journal.prepare(self.intent)
            self.assert_code("intent_limit", journal.prepare, replace(self.intent, intent_id="another"))
        for value in (0, -1, True, 1.23):
            with self.assertRaises(ToolkitError):
                replace(self.intent, units=value)

    def test_two_journal_connections_cas_conflict(self):
        with IntentJournal(self.directory) as first, IntentJournal(self.directory) as second:
            first.prepare(self.intent)
            first.transition(self.intent.intent_id, IntentState.DRAFT, IntentState.CONFIRMED)
            self.assert_code("intent_conflict", second.transition, self.intent.intent_id, IntentState.DRAFT, IntentState.CANCELLED)
