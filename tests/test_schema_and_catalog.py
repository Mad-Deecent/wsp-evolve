"""Unit tests for Pydantic v2 recipe/scorecard schemas and bundled catalog."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from wsp_evolve.catalog import list_catalog_recipes, validate_recipe_bundle
from wsp_evolve.schema import (
    BaseModelSpec,
    ContrastStats,
    DonorSpec,
    LayerProfileSpec,
    RecipeSpec,
    ScorecardSpec,
    load_recipe,
    save_recipe,
)


class TestSchemaAndCatalog(unittest.TestCase):
    def test_overlapping_bands_rejected(self):
        with self.assertRaises(ValidationError):
            DonorSpec(
                name="bad",
                model_id="org/bad",
                band_weights={"0:8": 1.0, "4:16": 0.5},
            )

    def test_out_of_range_band_rejected(self):
        with self.assertRaises(ValidationError):
            DonorSpec(name="bad", model_id="org/bad", band_weights={"0:65": 1.0})

    def test_ramp_and_three_zone_expansion(self):
        ramp = LayerProfileSpec(kind="ramp", start=1.0, end=0.0, lo=0, hi=4).expand(5)
        self.assertEqual(ramp["L0"], 1.0)
        self.assertEqual(ramp["L2"], 0.5)
        self.assertEqual(ramp["L4"], 0.0)
        tz = LayerProfileSpec(kind="three_zone", early=0.5, middle=1.0, late=1.5, early_end=2, mid_end=4).expand(6)
        self.assertEqual(tz["L0"], 0.5)
        self.assertEqual(tz["L2"], 1.0)
        self.assertEqual(tz["L5"], 1.5)

    def test_recipe_roundtrip_and_sha(self):
        r = RecipeSpec(
            slug="test/roundtrip",
            title="Test",
            description="Roundtrip test",
            base_model=BaseModelSpec(model_id="org/base", arch="qwen2", num_layers=4),
            max_rank=8,
            donors=[DonorSpec(name="d1", model_id="org/d1", band_weights={"0:4": 1.0})],
        )
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "recipe.yaml"
            save_recipe(r, p)
            r2 = load_recipe(p)
            self.assertEqual(r.canonical_sha256(), r2.canonical_sha256())

    def test_bundled_catalog_valid(self):
        entries = list_catalog_recipes()
        slugs = {e.slug for e in entries}
        self.assertIn("r1-distill-qwen-1.5b/oe-tapered-safe-r16", slugs)
        self.assertIn("r1-distill-qwen-1.5b/balanced-seed-r4", slugs)
        self.assertIn("qwen2.5-1.5b/simplerl-band0-4", slugs)

        # Strict catalog scorecard gates pass for the two guardrail-safe winners
        _, sc_oe, fails_oe = validate_recipe_bundle(
            "r1-distill-qwen-1.5b/oe-tapered-safe-r16", require_scorecard_gates=True
        )
        self.assertIsNotNone(sc_oe)
        self.assertEqual(fails_oe, [])

        _, sc_srl, fails_srl = validate_recipe_bundle(
            "qwen2.5-1.5b/simplerl-band0-4", require_scorecard_gates=True
        )
        self.assertIsNotNone(sc_srl)
        self.assertEqual(fails_srl, [])

        # Compact seed honestly fails guardrails_passed=False under strict scorecard gates
        with self.assertRaises(ValueError):
            validate_recipe_bundle(
                "r1-distill-qwen-1.5b/balanced-seed-r4", require_scorecard_gates=True
            )

    def test_scorecard_gate_checks(self):
        sc = ScorecardSpec(
            recipe_slug="x/y",
            dataset_name="d",
            dataset_n=10,
            dataset_md5="abc",
            n_errors=1,
            vs_base=ContrastStats(delta=0.1, ci95=(0.01, 0.2), perm_p=0.01),
            vs_spectrum_matched_randctrl=ContrastStats(delta=0.01, ci95=(-0.05, 0.08), perm_p=0.4),
            guardrails_passed=False,
        )
        fails = sc.verify_scorecard_gates()
        self.assertEqual(len(fails), 3)
        self.assertEqual(sc.verify_marketplace_gates(), fails)


if __name__ == "__main__":
    unittest.main()
