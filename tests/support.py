from __future__ import annotations

import unittest

from leonida_qol import FeatureToggles, Toolkit, ToolkitConfig, ToolkitError
from leonida_qol.models import Outfit, Piece, Preset, VehicleState
from leonida_qol.simulation import SimulationRuntime

ALTERNATE = Preset("Evening — été", Outfit("synthetic-model", (
    Piece("top", "synthetic-jacket"), Piece("legs", "synthetic-shorts"),
)))
PARKED = VehicleState("synthetic-car", True, 0, 5_000, True)


def enabled(host: SimulationRuntime | None = None, *, relationship_bps: int = 5_000, workout_bps: int = 15_000) -> tuple[SimulationRuntime, Toolkit]:
    runtime = host if host is not None else SimulationRuntime()
    return runtime, Toolkit(runtime, ToolkitConfig(FeatureToggles(True, True, True, True, True), relationship_bps, workout_bps), instance_id="test-instance")


class Case(unittest.TestCase):
    def assert_code(self, code: str, call, *args, **kwargs) -> ToolkitError:
        with self.assertRaises(ToolkitError) as raised:
            call(*args, **kwargs)
        self.assertEqual(code, raised.exception.code)
        return raised.exception
