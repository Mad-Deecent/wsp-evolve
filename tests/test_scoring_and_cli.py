"""Unit tests for scoring, cluster-level stats, CLI, EvoSwarm scaffolder, and notebooks."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from wsp_evolve.cli import main as wsp_main
from wsp_evolve.scoring import (
    mcnemar_exact,
    paired_problem_permutation_test,
    score_any_item,
    score_json_tool,
    score_mcq,
    score_numeric,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestScoringAndCLI(unittest.TestCase):
    def test_scorers_core(self):
        self.assertEqual(score_mcq({"answer": "B"}, "The answer is B.")[0], "correct")
        self.assertEqual(score_numeric({"answer": "42"}, r"\boxed{42}")[0], "correct")
        ok, _ = score_json_tool(
            {"tool": "sql_query", "required_keys": ["table"]},
            '{"tool": "sql_query", "arguments": {"table": "users"}}',
        )
        self.assertTrue(ok)
        res = score_any_item({"id": "1", "kind": "mcq", "answer": "A"}, "<think>hmm</think>\nThe answer is A.")
        self.assertTrue(res["passed"])
        self.assertTrue(res["closed_think"])

    def test_cluster_stats(self):
        m = mcnemar_exact(
            [{"id": f"p{i}", "passed": False} for i in range(10)],
            [{"id": f"p{i}", "passed": True} for i in range(10)],
        )
        self.assertEqual(m["rescues"], 10)
        self.assertLess(m["mcnemar_p"], 0.01)
        a_rows = [{"id": f"p{i}", "passed": i % 2 == 0} for i in range(20) for _ in range(2)]
        b_rows = [{"id": f"p{i}", "passed": True} for i in range(20) for _ in range(2)]
        pt = paired_problem_permutation_test(a_rows, b_rows, n_perm=1000)
        self.assertGreater(pt["delta_avg"], 0.4)
        self.assertLess(pt["perm_p"], 0.01)

    def test_cli_list_validate_and_init_evoswarm(self):
        self.assertEqual(wsp_main(["list-recipes"]), 0)
        self.assertEqual(
            wsp_main(["validate-recipe", "r1-distill-qwen-1.5b/oe-tapered-safe-r16", "--require-marketplace-gates"]),
            0,
        )
        self.assertEqual(
            wsp_main(["validate-recipe", "r1-distill-qwen-1.5b/balanced-seed-r4", "--require-marketplace-gates"]),
            1,
        )
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "ws"
            rc = wsp_main(["init-evoswarm", str(out), "--recipe", "r1-distill-qwen-1.5b/oe-tapered-safe-r16"])
            self.assertEqual(rc, 0)
            for fn in (
                "base_recipe.yaml",
                "initial_program.py",
                "evaluator.py",
                "config.yaml",
                "rerank_mirage_filter.py",
                "legion_multi_cartridge.yaml",
            ):
                self.assertTrue((out / fn).exists(), msg=f"Missing {fn}")

    def test_colab_notebooks_valid_nbformat_v4(self):
        nb_dir = REPO_ROOT / "notebooks"
        nbs = sorted(nb_dir.glob("*.ipynb"))
        self.assertEqual(len(nbs), 2)
        for p in nbs:
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(data["nbformat"], 4)
            self.assertGreaterEqual(len(data["cells"]), 4)
            for cell in data["cells"]:
                self.assertIn(cell["cell_type"], ("markdown", "code"))
                self.assertIsInstance(cell["source"], list)


if __name__ == "__main__":
    unittest.main()
