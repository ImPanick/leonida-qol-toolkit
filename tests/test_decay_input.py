from __future__ import annotations

from dataclasses import replace

from leonida_qol import Toolkit, ToolkitConfig
from leonida_qol.input import InputRouter
from leonida_qol.models import DecayEvent, DecaySource, Focus, Mechanic, Mode
from tests.support import PARKED, Case, enabled


class DecayTests(Case):
    def setUp(self):
        self.host, self.toolkit = enabled()

    def event(self, *, sequence=1, baseline=8, mechanic=Mechanic.RELATIONSHIP, source=DecaySource.PASSIVE, event_id=None, channel="synthetic-channel", elapsed=60):
        context = self.host.snapshot()
        return DecayEvent(event_id or f"event-{mechanic.value}-{sequence}", context.identity, context.time_epoch, sequence,
                          elapsed, mechanic, channel, baseline, source, world=context.world)

    def test_independent_relationship_and_workout_scaling(self):
        self.assertEqual(self.toolkit.decay.evaluate(self.event()).units, 4)
        self.assertEqual(self.toolkit.decay.evaluate(self.event(baseline=10, mechanic=Mechanic.WORKOUT)).units, 15)

    def test_story_and_other_sources_always_preserved_during_missions(self):
        self.host.set_context(mission=True, paused=True)
        for source in (DecaySource.STORY, DecaySource.OTHER):
            result = self.toolkit.decay.evaluate(self.event(baseline=7, source=source))
            self.assertEqual((result.units, result.multiplier_bps), (7, 10_000))

    def test_fractional_carry_preserves_small_losses(self):
        host, core = enabled(relationship_bps=2_500)
        decisions = [core.decay.evaluate(self.event(sequence=i, baseline=1)) for i in range(1, 9)]
        self.assertEqual([d.units for d in decisions], [0, 0, 0, 1, 0, 0, 0, 1])
        self.assertEqual(sum(d.units for d in decisions), 2)

    def test_fractional_carry_is_separate_per_channel(self):
        self.toolkit.decay.evaluate(self.event(baseline=1, channel="friend-a"))
        self.assertEqual(self.toolkit.decay.evaluate(self.event(baseline=1, channel="friend-b", event_id="another")).units, 0)
        self.assertEqual(self.toolkit.decay.evaluate(self.event(baseline=1, sequence=2, channel="friend-a")).units, 1)

    def test_duplicate_event_is_cached_and_host_consumes_once(self):
        event = self.event()
        first = self.host.deliver_decay(event, self.toolkit.decay.evaluate, other_loss=3)
        second = self.host.deliver_decay(event, self.toolkit.decay.evaluate, other_loss=3)
        self.assertEqual(first, second)
        self.assertEqual(self.host.decay_totals, {"passive": 4, "story": 0, "other": 3})
        self.assert_code("event_collision", self.host.deliver_decay, replace(event, baseline_units=9), self.toolkit.decay.evaluate)

    def test_event_id_collision_rejected_by_policy(self):
        event = self.event()
        self.toolkit.decay.evaluate(event)
        self.assert_code("event_collision", self.toolkit.decay.evaluate, replace(event, baseline_units=9))

    def test_out_of_order_and_zero_elapsed_pass_baseline(self):
        self.toolkit.decay.evaluate(self.event(sequence=2))
        self.assertEqual(self.toolkit.decay.evaluate(self.event(sequence=1)).reason, "out_of_order")
        decision = self.toolkit.decay.evaluate(self.event(sequence=3, elapsed=0))
        self.assertEqual((decision.units, decision.reason), (8, "no_elapsed_game_time"))

    def test_pause_online_unknown_and_disabled_pass_baseline(self):
        for changes in ({"paused": True}, {"mode": Mode.ONLINE}, {"mode": Mode.UNKNOWN}, {"focus": Focus.OTHER}, {"mission": True}):
            host, core = enabled()
            host.set_context(**changes)
            self.assertEqual(core.decay.evaluate(self.event()).units, 8)
        core = Toolkit(self.host, ToolkitConfig())
        self.assertEqual(core.decay.evaluate(self.event()).units, 8)

    def test_new_epoch_and_rest_drop_carry_without_catchup(self):
        self.assertEqual(self.toolkit.decay.evaluate(self.event(baseline=1)).units, 0)
        old = self.event(sequence=2)
        self.host.set_context(vehicle=PARKED)
        self.toolkit.rest.rest(480)
        self.assertEqual(self.toolkit.decay.evaluate(old).reason, "stale_event")
        self.assertEqual(self.toolkit.decay.evaluate(self.event(baseline=1)).units, 0)
        self.assertEqual(self.host.advance_calls, 1)

    def test_load_and_identity_change_reset_fractional_state(self):
        self.toolkit.decay.evaluate(self.event(baseline=1))
        identity = self.host.snapshot().identity
        self.host.set_context(identity=replace(identity, generation=2), time_epoch=1)
        self.assertEqual(self.toolkit.decay.evaluate(self.event(baseline=1)).units, 0)

    def test_zero_loss_and_bounded_memory(self):
        self.assertEqual(self.toolkit.decay.evaluate(self.event(baseline=0)).units, 0)
        self.toolkit.decay.MAX_CHANNELS = 1
        decision = self.toolkit.decay.evaluate(self.event(channel="another-channel", event_id="another"))
        self.assertEqual((decision.units, decision.reason), (8, "channel_limit"))

    def test_callback_error_retains_baseline(self):
        def broken(_):
            raise RuntimeError("synthetic policy error")
        self.assertEqual(self.host.deliver_decay(self.event(), broken).units, 8)


class InputTests(Case):
    def test_press_hold_release_and_new_press(self):
        router = InputRouter({"confirm": "button-a"})
        self.assertEqual(router.observe("button-a", True, focused=True).sequence, 1)
        self.assertIsNone(router.observe("button-a", True, focused=True))
        self.assertIsNone(router.observe("button-a", False, focused=True))
        self.assertEqual(router.observe("button-a", True, focused=True).sequence, 2)

    def test_focus_regain_does_not_turn_held_key_into_press(self):
        router = InputRouter({"confirm": "button-a"})
        self.assertIsNone(router.observe("button-a", True, focused=False))
        self.assertIsNone(router.observe("button-a", True, focused=True))
        router.observe("button-a", False, focused=True)
        self.assertIsNotNone(router.observe("button-a", True, focused=True))

    def test_conflicts_and_unknown_controls_refused(self):
        self.assert_code("binding_conflict", InputRouter, {"one": "button-a", "two": "button-a"})
        router = InputRouter({"confirm": "button-a"})
        self.assert_code("input", router.observe, "unknown", True, focused=True)
        self.assert_code("input", router.observe, "button-a", 1, focused=True)
