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

    def test_redesign_structure_and_metrics(self):
        html = build.render()
        # Exactly one H1, owning the plain-English hero headline (viewer H1 demoted).
        self.assertEqual(html.count("<h1"), 1)
        self.assertIn("<h1>Can an 8B AI upgrade itself mid-problem&mdash;without retraining?</h1>", html)
        viewer_src = (build.SITE / "viewer.html").read_text(encoding="utf-8")
        self.assertNotIn("<h1", viewer_src)

        # Clean outsider-facing section order, strictly before collapsed animation primer.
        self.assertLess(html.index('id="hero"'), html.index('id="how-it-works"'))
        self.assertLess(html.index('id="how-it-works"'), html.index('id="literature"'))
        self.assertLess(html.index('id="literature"'), html.index('id="findings-summary"'))
        self.assertLess(html.index('id="findings-summary"'), html.index('id="go-deeper"'))
        self.assertLess(html.index('id="go-deeper"'), html.index('id="viewer"'))

        # Visible main flow (outside any <details>, including nested <details>) has zero insider jargon.
        class VisibleOutsideDetails(HTMLParser):
            def __init__(self):
                super().__init__()
                self.in_main = False
                self.details_depth = 0
                self.chunks = []

            def handle_starttag(self, tag, attrs):
                if tag == "main":
                    self.in_main = True
                elif self.in_main and tag == "details":
                    self.details_depth += 1

            def handle_endtag(self, tag):
                if tag == "main":
                    self.in_main = False
                elif self.in_main and tag == "details" and self.details_depth > 0:
                    self.details_depth -= 1

            def handle_data(self, data):
                if self.in_main and self.details_depth == 0:
                    self.chunks.append(data)

        vp = VisibleOutsideDetails()
        vp.feed(html)
        visible_text = " ".join(vp.chunks)
        for insider in (
            "Arm A",
            "Arm B",
            "Arm C",
            "M3",
            "M4",
            "Stage-2",
            "Latin-square",
            "seed 33000",
            "76 live swap operations",
            "sign-test",
            "p = 0.25",
            "AUC",
        ):
            self.assertNotIn(insider, visible_text, f"Insider term {insider!r} leaked above <details>")

        # Helper to extract inner HTML/text of a specific section/details element by id.
        def extract_element(source, elem_id, tag):
            class Grab(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.depth = 0
                    self.parts = []

                def handle_starttag(self, t, attrs):
                    if self.depth > 0:
                        self.depth += 1 if t == tag else 0
                        self.parts.append(self.get_starttag_text())
                    elif t == tag and dict(attrs).get("id") == elem_id:
                        self.depth = 1
                        self.parts.append(self.get_starttag_text())

                def handle_endtag(self, t):
                    if self.depth > 0:
                        self.parts.append(f"</{t}>")
                        if t == tag:
                            self.depth -= 1

                def handle_data(self, data):
                    if self.depth > 0:
                        self.parts.append(data)

            g = Grab()
            g.feed(source)
            return "".join(g.parts)

        hero_html = extract_element(html, "hero", "section")
        self.assertTrue(hero_html)
        for hero_token in ("82.9% avg", "70.6% avg", "67.6% avg", "Start 37.2%", "2.635 radii"):
            self.assertIn(hero_token, hero_html)

        # Full rigorous metrics, all 9 endpoint rows, accounting, and caveats live inside #study-details.
        study_html = extract_element(html, "study-details", "details")
        self.assertTrue(study_html)
        for row_marker in (
            "<td>0.659</td>",
            "<td>0.710</td>",
            "<td>0.709</td>",
            "<td>0.694</td>",
            "<td>0.828</td>",
            "<td>0.642</td>",
            "<td>0.765</td>",
            "<td>0.949</td>",
            "<td>0.676</td>",
        ):
            self.assertIn(row_marker, study_html, f"Missing endpoint row {row_marker}")
        for token in (
            "2.500",
            "0.372",
            "p = 0.25",
            "76 live swap operations",
            "6/12",
            "3/12",
            "Exploratory M3 summary",
            "public artifacts pending",
            "binary_fuse_filter",
            "29 Dec 2026",
        ):
            self.assertIn(token, study_html)
        for lit_token in ("proceedings.colm.cc", "TTTDiscover_ICML26.pdf"):
            self.assertIn(lit_token, html)

        # Ensure causal overclaim stays removed.
        self.assertNotIn("showing the guidance matters", html)

        # Stale offline-only claim removed.
        self.assertNotIn("The code passed offline tests.", html)
        self.assertNotIn("That’s still open.", html)
        self.assertNotIn("That's still open.", html)

        # Player initializes paused, scopes keyboard shortcuts, and transfers focus cleanly.
        player_js = (build.SITE / "player.js").read_text(encoding="utf-8")
        self.assertIn("let playing = false", player_js)
        self.assertIn("viewerVisible()", player_js)
        self.assertIn("openAncestors(", player_js)
        self.assertIn('el("findings-summary-heading")', player_js)
        self.assertIn('aria-controls="findings-summary"', html)
        self.assertIn('id="findings-summary-heading" tabindex="-1"', html)
        # Hero chart stays legible on narrow mobile viewports via scroll container + min-width.
        self.assertIn('class="hero-chart-scroll"', html)
        self.assertIn("min-width: 720px", html)

    def test_no_external_runtime_deps_and_zero_leaks(self):
        html = build.render()
        for bad_dep in ("<script src=", '<link rel="stylesheet" href="http', "@import url(http", '<img src="http'):
            self.assertNotIn(bad_dep.lower(), html.lower())

        forbidden = (
            "/home/",
            "nyx",
            "aether",
            "reze",
            "k8s-node",
            "homelab",
            "ethel",
            "gyminspect",
            "codex-0",
            "agy-0",
            "envoy-gateway",
            "agent-router-actors",
            "ate-research",
            "2g.48gb",
            "oratomic",
            "tamir",
        )
        # Check generated HTML and all site source files (excluding this test file).
        html_low = html.lower()
        for word in forbidden:
            self.assertNotIn(word, html_low, f"Forbidden term {word!r} in generated HTML")
        for path in build.SITE.iterdir():
            if not path.is_file() or path.name == "test_build.py":
                continue
            txt = path.read_text(encoding="utf-8").lower()
            for word in forbidden:
                self.assertNotIn(word, txt, f"Forbidden term {word!r} in {path.name}")
