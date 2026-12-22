from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from leonida_qol import FeatureToggles, OutcomeUnknown, Toolkit, ToolkitConfig, ToolkitError
from leonida_qol.models import Account, Direction, Focus, HostKind, Manifest, MAX_UNITS, Mode, MoneyRules
from leonida_qol.runtime import Runtime
from leonida_qol.simulation import SimulationRuntime
from leonida_qol.unsupported import UnsupportedRuntime
from tests.support import Case, enabled


class ATMTests(Case):
    def setUp(self):
        self.host, self.toolkit = enabled()
        self.host.set_context(focus=Focus.ATM)

    def test_balances_conserved_and_repeat_submit_is_readonly(self):
        before = self.host.account()
        quote = self.toolkit.atm.quote("12.34", Direction.DEPOSIT)
        receipt = self.toolkit.atm.submit(quote.operation_id)
        self.assertEqual(receipt.units, 1_234)
        self.assertEqual((receipt.cash, receipt.bank), (before.cash - 1_234, before.bank + 1_234))
        self.assertEqual(receipt.cash + receipt.bank, before.cash + before.bank)
        self.assertEqual(self.toolkit.atm.submit(quote.operation_id), receipt)
        self.assertEqual(self.host.transact_calls, 1)

    def test_withdraw_never_creates_money(self):
        before = self.host.account()
        quote = self.toolkit.atm.quote("1.00", Direction.WITHDRAW)
        receipt = self.toolkit.atm.submit(quote.operation_id)
        self.assertEqual((receipt.cash, receipt.bank), (before.cash + 100, before.bank - 100))

    def test_cancel_cannot_submit(self):
        quote = self.toolkit.atm.quote("1.00", Direction.DEPOSIT)
        self.toolkit.atm.cancel(quote.operation_id)
        self.assert_code("atm_state", self.toolkit.atm.submit, quote.operation_id)
        self.assertEqual(self.host.transact_calls, 0)

    def test_concurrent_confirm_submits_once(self):
        quote = self.toolkit.atm.quote("2.00", Direction.DEPOSIT)
        with ThreadPoolExecutor(2) as executor:
            receipts = list(executor.map(self.toolkit.atm.submit, [quote.operation_id] * 2))
        self.assertEqual(receipts[0], receipts[1])
        self.assertEqual(self.host.transact_calls, 1)

    def test_insufficient_funds_and_capacity(self):
        self.host.set_account(Account(1, 1, 0, MoneyRules()))
        self.assert_code("funds", self.toolkit.atm.quote, "0.02", Direction.DEPOSIT)
        self.host.set_account(Account(100, MAX_UNITS, 0, MoneyRules()))
        self.assert_code("capacity", self.toolkit.atm.quote, "1.00", Direction.DEPOSIT)
        self.assertEqual(self.host.transact_calls, 0)

    def test_new_balance_invalidates_quote(self):
        quote = self.toolkit.atm.quote("1.00", Direction.WITHDRAW)
        self.host.set_account(Account(0, 0, 0, MoneyRules()))
        self.assert_code("stale_context", self.toolkit.atm.submit, quote.operation_id)
        self.assertEqual(self.host.account().cash, 0)

    def test_focus_and_scene_changes_require_new_quote(self):
        quote = self.toolkit.atm.quote("1.00", Direction.DEPOSIT)
        self.host.set_context(focus=Focus.OTHER)
        self.assert_code("focus", self.toolkit.atm.submit, quote.operation_id)
        self.host.set_context(focus=Focus.ATM, scene_epoch=1)
        self.assert_code("stale_context", self.toolkit.atm.submit, quote.operation_id)
        self.assert_code("atm_state", self.toolkit.atm.submit, quote.operation_id)

    def test_all_unsafe_contexts_refuse_before_submission(self):
        for change in ({"mission": True}, {"cutscene": True}, {"threatened": True}, {"pursuit": True}, {"paused": True},
                       {"alive": False}, {"mode": Mode.UNKNOWN}, {"mode": Mode.ONLINE}, {"mission": None}):
            with self.subTest(change=change):
                host, core = enabled()
                host.set_context(focus=Focus.ATM, **change)
                with self.assertRaises(ToolkitError):
                    core.atm.quote("1", Direction.DEPOSIT)
                self.assertEqual(host.transact_calls, 0)

    def test_host_checks_context_atomically_after_core_read(self):
        class RaceHost(SimulationRuntime):
            def transact(self, request):
                self.set_context(mission=True)
                return super().transact(request)
        host, core = enabled(RaceHost())
        host.set_context(focus=Focus.ATM)
        quote = core.atm.quote("1.00", Direction.DEPOSIT)
        self.assert_code("mission", core.atm.submit, quote.operation_id)
        self.assertEqual(host.account().cash, 100_000)

    def test_unknown_outcome_blocks_all_further_transactions(self):
        quote = self.toolkit.atm.quote("1.00", Direction.DEPOSIT)
        other = self.toolkit.atm.quote("2.00", Direction.DEPOSIT)
        self.host.fail_after_transaction = True
        with self.assertRaises(OutcomeUnknown):
            self.toolkit.atm.submit(quote.operation_id)
        self.assert_code("atm_state", self.toolkit.atm.submit, quote.operation_id)
        self.assert_code("atm_uncertain", self.toolkit.atm.submit, other.operation_id)
        self.assert_code("atm_uncertain", self.toolkit.atm.quote, "1.00", Direction.DEPOSIT)
        self.assertEqual(self.host.transact_calls, 1)
        self.assertEqual(self.host.account().cash, 99_900)
        self.assertTrue(self.toolkit.status()["reconciliation_required"]["atm"])

    def test_bad_receipt_after_commit_is_unknown_not_known_refusal(self):
        class BadReceiptHost(SimulationRuntime):
            def transact(self, request):
                return replace(super().transact(request), cash=-1)
        host, core = enabled(BadReceiptHost())
        host.set_context(focus=Focus.ATM)
        quote = core.atm.quote("1.00", Direction.DEPOSIT)
        with self.assertRaises(OutcomeUnknown):
            core.atm.submit(quote.operation_id)
        self.assert_code("atm_uncertain", core.atm.quote, "1.00", Direction.DEPOSIT)
        self.assertEqual(host.transact_calls, 1)

    def test_boolean_or_untyped_receipt_is_unknown(self):
        class BadReceiptHost(SimulationRuntime):
            def transact(self, request):
                return replace(super().transact(request), units=True)
        host, core = enabled(BadReceiptHost())
        host.set_context(focus=Focus.ATM)
        quote = core.atm.quote("0.01", Direction.DEPOSIT)
        with self.assertRaises(OutcomeUnknown):
            core.atm.submit(quote.operation_id)
        self.assertTrue(core.atm.needs_reconciliation)

    def test_reference_host_idempotency_and_collision(self):
        quote = self.toolkit.atm.quote("1.00", Direction.DEPOSIT)
        receipt = self.host.transact(quote)
        self.assertEqual(self.host.transact(quote), receipt)
        self.assert_code("operation_collision", self.host.transact, replace(quote, units=200))
        self.assertEqual(self.host.account().cash, 99_900)

    def test_bounded_operation_memory(self):
        self.toolkit._gate.MAX_OPERATIONS = 2
        for _ in range(2):
            quote = self.toolkit.atm.quote("1.00", Direction.DEPOSIT)
            self.toolkit.atm.cancel(quote.operation_id)
        self.assert_code("operation_limit", self.toolkit.atm.quote, "1.00", Direction.DEPOSIT)


class RuntimeTests(Case):
    def test_runtime_protocol_and_no_native_adapter(self):
        self.assertIsInstance(SimulationRuntime(), Runtime)
        self.assertIsInstance(UnsupportedRuntime(), Runtime)
        self.assertEqual(Toolkit(UnsupportedRuntime()).status()["host_kind"], "unsupported")

    def test_disabled_and_unsupported_hosts_fail_closed(self):
        host = SimulationRuntime()
        host.set_context(focus=Focus.ATM)
        self.assert_code("disabled", Toolkit(host).atm.quote, "1.00", Direction.DEPOSIT)
        core = Toolkit(UnsupportedRuntime(), ToolkitConfig(FeatureToggles(atm=True)))
        self.assert_code("unsupported_host", core.atm.quote, "1.00", Direction.DEPOSIT)

    def test_missing_capability_and_unknown_protocol(self):
        host, core = enabled(SimulationRuntime(capabilities=frozenset()))
        host.set_context(focus=Focus.ATM)
        self.assert_code("capability", core.atm.quote, "1.00", Direction.DEPOSIT)
        host._manifest = replace(host.manifest, protocol_version=99)
        self.assert_code("protocol", core.atm.quote, "1.00", Direction.DEPOSIT)

    def test_unattested_native_manifest_is_refused(self):
        host, core = enabled()
        host._manifest = Manifest("unattested", HostKind.NATIVE, host.manifest.capabilities)
        host.set_context(focus=Focus.ATM)
        self.assert_code("native_evidence", core.atm.quote, "1.00", Direction.DEPOSIT)

    def test_close_blocks_new_actions(self):
        host, core = enabled()
        core.close()
        host.set_context(focus=Focus.ATM)
        self.assert_code("closed", core.atm.quote, "1.00", Direction.DEPOSIT)
