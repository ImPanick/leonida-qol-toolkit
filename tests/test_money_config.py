from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from leonida_qol import FeatureToggles, ToolkitConfig, ToolkitError
from leonida_qol.jsonio import decode
from leonida_qol.models import MAX_UNITS, MoneyRules
from leonida_qol.money import AmountFormat, parse_amount
from tests.support import Case


class MoneyTests(Case):
    def test_exact_dot_and_comma(self):
        self.assertEqual(parse_amount("123.40", MoneyRules()), 12_340)
        self.assertEqual(parse_amount("123,4", MoneyRules(), AmountFormat.COMMA), 12_340)
        self.assertEqual(parse_amount("001.01", MoneyRules()), 101)

    def test_zero_and_four_decimal_units(self):
        self.assertEqual(parse_amount("17", MoneyRules(0)), 17)
        self.assertEqual(parse_amount("1.0001", MoneyRules(4)), 10_001)
        self.assert_code("amount_syntax", parse_amount, "1.0", MoneyRules(0))

    def test_ambiguous_and_non_numeric_input_refused(self):
        for value in ("", "0", "0.00", " 1.00", "1.00 ", "+1", "-1", "1e3", "NaN", "inf", "1,000.00", "1.000,00", "١.٠٠", "１.００", "1_000", ".50", "1.", "1.001", True, None):
            with self.subTest(value=value):
                with self.assertRaises(ToolkitError):
                    parse_amount(value, MoneyRules())

    def test_locale_is_explicit(self):
        self.assert_code("amount_syntax", parse_amount, "1,50", MoneyRules())
        self.assert_code("amount_locale", parse_amount, "1.50", MoneyRules(), "dot")

    def test_maximum_and_overflow(self):
        rules = MoneyRules(0, 1, MAX_UNITS)
        self.assertEqual(parse_amount(str(MAX_UNITS), rules), MAX_UNITS)
        self.assert_code("amount_overflow", parse_amount, str(MAX_UNITS + 1), rules)
        self.assert_code("amount_syntax", parse_amount, "9" * 33, rules)

    def test_host_limits_and_increment(self):
        rules = MoneyRules(2, 100, 1_000, 25)
        self.assertEqual(parse_amount("1.25", rules), 125)
        for value in ("0.99", "10.01", "1.01"):
            with self.assertRaises(ToolkitError):
                parse_amount(value, rules)

    def test_deterministic_roundtrip_many_values(self):
        rng = random.Random(17)
        for _ in range(1_000):
            units = rng.randint(1, 1_000_000)
            formatted = f"{units // 100}.{units % 100:02d}"
            self.assertEqual(parse_amount(formatted, MoneyRules()), units)

    def test_invalid_money_contract(self):
        for kwargs in ({"decimals": True}, {"decimals": 5}, {"minimum": 0}, {"maximum": MAX_UNITS + 1}, {"increment": 0}):
            with self.assertRaises(ToolkitError):
                MoneyRules(**kwargs)


class ConfigTests(Case):
    def test_defaults_are_safe(self):
        value = ToolkitConfig()
        self.assertFalse(any(asdict(value.features).values()))
        self.assertEqual((value.relationship_bps, value.workout_bps), (10_000, 10_000))
        self.assertEqual(ToolkitConfig.from_dict(value.to_dict()), value)

    def test_independent_toggles(self):
        value = ToolkitConfig.from_dict({"schema_version": 1, "features": {"atm": True}})
        self.assertTrue(value.features.atm)
        self.assertFalse(value.features.outfits)
        self.assertFalse(value.features.rest)

    def test_invalid_or_unknown_config_refused(self):
        for value in ({}, {"schema_version": True}, {"schema_version": 99}, {"schema_version": 1, "multiplayer": True},
                      {"schema_version": 1, "features": {"atm": 1}}, {"schema_version": 1, "features": {"unknown": True}},
                      {"schema_version": 1, "features": []}, {"schema_version": 1, "relationship_bps": 0},
                      {"schema_version": 1, "workout_bps": 20_001}, {"schema_version": 1, "max_rest_minutes": 481}):
            with self.subTest(value=value), self.assertRaises(ToolkitError):
                ToolkitConfig.from_dict(value)

    def test_non_integer_and_out_of_bounds_values(self):
        for value in (True, 0, 2_499, 20_001, 1.5, "10000", float("nan")):
            with self.assertRaises(ToolkitError):
                ToolkitConfig(relationship_bps=value)
        for value in (0, 14, 16, 481, True):
            with self.assertRaises(ToolkitError):
                ToolkitConfig(max_rest_minutes=value)
        with self.assertRaises(ToolkitError):
            FeatureToggles(atm="true")

    def test_duplicate_and_nonfinite_json_refused(self):
        self.assert_code("json_duplicate", decode, '{"features":{},"features":{"atm":true}}')
        self.assert_code("json_constant", decode, '{"workout_bps":NaN}')

    def test_load_valid_bad_and_oversized_config(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(json.dumps(ToolkitConfig().to_dict()))
            self.assertEqual(ToolkitConfig.load(path), ToolkitConfig())
            path.write_text("{")
            self.assert_code("json_syntax", ToolkitConfig.load, path)
            path.write_text(" " * 65_537)
            self.assert_code("config_size", ToolkitConfig.load, path)
            self.assert_code("config_read", ToolkitConfig.load, Path(tmp) / "missing.json")
