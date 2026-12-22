"""Repeatable local synthetic workload; no game or native performance claim."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import tracemalloc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from leonida_qol import FeatureToggles, Toolkit, ToolkitConfig
from leonida_qol.config_editor import ConfigWorkspace
from leonida_qol.models import DecayEvent, DecaySource, Mechanic, MoneyRules, Outfit, Piece, Preset
from leonida_qol.money import parse_amount
from leonida_qol.simulation import SimulationRuntime
from leonida_qol.storage import PresetStore


def benchmark(iterations: int) -> dict[str, object]:
    measurements = {}
    tracemalloc.start()
    start = perf_counter_ns()
    rules = MoneyRules()
    for i in range(iterations):
        assert parse_amount(f"{i % 1000 + 1}.23", rules) == (i % 1000 + 1) * 100 + 23
    measurements["exact_amount_ns_per_operation"] = (perf_counter_ns() - start) // iterations
    host = SimulationRuntime()
    core = Toolkit(host, ToolkitConfig(FeatureToggles(hunger=True), hunger_bps=7_500))
    context = host.snapshot()
    event = DecayEvent("synthetic", context.identity, context.time_epoch, 1, 60, Mechanic.HUNGER,
                       "synthetic-channel", 8, DecaySource.PASSIVE, context.world)
    start = perf_counter_ns()
    for i in range(iterations):
        assert core.decay.evaluate(replace(event, event_id=f"event-{i}", sequence=i + 1)).units == 6
    measurements["pacing_ns_per_event"] = (perf_counter_ns() - start) // iterations
    assert len(core.decay._events) <= 512 and len(core.decay._channels) <= 256
    start = perf_counter_ns()
    for i in range(min(iterations, 500)):
        workspace = ConfigWorkspace("balanced", "arcade").set("handling_profile.multipliers.grip", 10_500 + i % 100)
        assert workspace.reset("handling").effective() == ConfigWorkspace("balanced", "arcade").effective()
    measurements["config_edit_reset_ns_per_pair"] = (perf_counter_ns() - start) // min(iterations, 500)
    with TemporaryDirectory(prefix="leonida-qol-benchmark-") as temporary:
        with PresetStore(Path(temporary)) as store:
            preset = Preset("Synthetic", Outfit("synthetic-model", (Piece("top", "synthetic-shirt"),)))
            for i in range(1_000):
                store.put(replace(preset, name=f"Synthetic-{i:04d}"))
            start = perf_counter_ns()
            for i in range(min(iterations, 5_000)):
                assert store.get(f"Synthetic-{i % 1000:04d}").name == f"Synthetic-{i % 1000:04d}"
            measurements["single_preset_read_ns_per_operation_at_1000_presets"] = (perf_counter_ns() - start) // min(iterations, 5_000)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"evidence": "synthetic_only", "native_verified": False, "iterations": iterations, "python": platform.python_version(),
            "platform": platform.platform(), "measurements": measurements, "traced_peak_bytes": peak,
            "cached_decay_events": len(core.decay._events), "active_decay_channels": len(core.decay._channels)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=10_000)
    args = parser.parse_args()
    if not 1 <= args.iterations <= 100_000:
        parser.error("iterations must be 1–100000")
    print(json.dumps(benchmark(args.iterations), indent=2))
