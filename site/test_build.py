"""Exercise data-driven builds without network, inference or a JS toolchain."""

import json
import shutil
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

import build


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.targets = set()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if "id" in fields:
            self.ids.append(fields["id"])
        if fields.get("href", "").startswith("#"):
            self.targets.add(fields["href"][1:])


class SiteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(build.ROOT / "recipes", self.root / "recipes")
        (self.root / "docs/findings").mkdir(parents=True)
        (self.root / "docs/benchmarks").mkdir()

    def test_bundled_page(self):
        html = build.render()
        parser = Links()
        parser.feed(html)
        self.assertFalse(parser.targets.difference(parser.ids))
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertIn("const study=", html)
        self.assertNotIn("<!-- FINDINGS -->", html)

    def test_new_finding_and_benchmark(self):
        summary = "docs/benchmarks/demo_summary.json"
        (self.root / summary).write_text('{"experiment": "example_run", "tasks": 42}')
        item = {
            "date": "2026-01-01",
            "title": "A <test>",
            "source": summary,
            "result": "</script><img>",
            "limit": "Small sample",
        }
        (self.root / "docs/findings/demo.json").write_text(json.dumps(item))
        page = build.render(self.root)
        self.assertIn("example run · 42 tasks", page)
        self.assertIn("A &lt;test&gt;", page)
        self.assertIn("&lt;/script&gt;&lt;img&gt;", page)
        self.assertNotIn("</script><img>", page)

    def test_new_recipe_and_changed_scores(self):
        catalog_path = self.root / "recipes/catalog.json"
        catalog = build.load(catalog_path)
        recipe = self.root / "recipes/demo"
        recipe.mkdir()
        (recipe / "recipe.yaml").write_text("slug: demo")
        catalog["recipes"].append({"slug": "demo", "recipe": "demo/recipe.yaml"})
        catalog_path.write_text(json.dumps(catalog))
        score = self.root / "recipes" / build.MATH / "scorecard.json"
        card = build.load(score)
        card["metrics"]["holdout_30_coding_pass_rate"] = 0.25
        score.write_text(json.dumps(card))
        page = build.render(self.root)
        self.assertIn("demo/recipe.yaml", page)
        self.assertIn("30 / 120", page)
        self.assertIn("Python, held back 25.0%", page)
        card["recipe_slug"] = "wrong"
        score.write_text(json.dumps(card))
        with self.assertRaises(ValueError):
            build.render(self.root)

    def test_bad_source(self):
        with self.assertRaises(ValueError):
            build.safe_file(self.root, __file__)
        with self.assertRaises(ValueError):
            build.count(float("nan"), 16)
