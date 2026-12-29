"""Build one portable HTML file using only Python's standard library."""

import json
import math
import os
import re
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
REPO = "https://github.com/Mad-Deecent/wsp-evolve"
REF = os.environ.get("GITHUB_SHA", "main")
MATH = "qwen3-8b/gguk2on-math-r16"
TOOLS = "qwen3-8b/nemotron-orch-r16"


def read(path):
    return path.read_text(encoding="utf-8")


def load(path):
    return json.loads(read(path))


def safe_file(root, path):
    target = (root / path).resolve()
    if not target.is_relative_to(root.resolve()) or not target.is_file():
        raise ValueError(f"Missing or out-of-tree source: {path}")
    return target


def link(root, path, title):
    relative = path.relative_to(root).as_posix()
    return f'<a href="{REPO}/blob/{quote(REF)}/{quote(relative)}">{escape(title)}</a>'


def percent(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Expected a finite metric")
    return f"{value:.1%}"


def count(rate, attempts):
    percent(rate)
    if not 0 <= rate <= 1 or abs(round(rate * attempts) - rate * attempts) > 0.01:
        raise ValueError(f"Check the study denominator ({attempts}) before publishing")
    return round(rate * attempts)


def read_catalog(root):
    recipes = root / "recipes"
    catalog = load(recipes / "catalog.json")
    cards = {}
    rows = []
    for entry in reversed(catalog["recipes"]):
        slug = entry["slug"]
        recipe = safe_file(recipes, entry["recipe"])
        if recipe.name != "recipe.yaml":
            raise ValueError(f"Unexpected recipe path for {slug}")
        label = link(root, recipe, slug)
        if entry.get("scorecard"):
            path = safe_file(recipes, entry["scorecard"])
            card = load(path)
            if card["recipe_slug"] != slug or slug in cards:
                raise ValueError(f"Mismatched or duplicate scorecard for {slug}")
            cards[slug] = card
            metrics = card["metrics"]
            highlights = []
            for key, name in [
                ("holdout_30_coding_pass_rate", "Python, held back"),
                ("coding_holdout_pass_rate", "Python, held back"),
                ("tool_token_savings_vs_base", "Tool tokens saved"),
                ("toolcall_abstention_acc", "Correctly skipped a tool"),
                ("micro_stem_acc", "Math and science"),
                ("json_tool_acc", "Tool calls"),
                ("avg_at_4", "Correct attempts"),
            ]:
                if key in metrics:
                    highlights.append(f"{name} {percent(metrics[key])}")
            if not highlights:
                highlights.append(
                    escape(card["dataset_name"]) + " · " + escape(str(card["dataset_n"])) + " items"
                )
            if card.get("guardrails_passed") is False:
                highlights.append("Missed a quality check")
            label += " · " + link(root, path, "Scorecard")
            label += "<span>" + " · ".join(highlights) + "</span>"
        rows.append(f"<li>{label}</li>")
    return cards, rows


def study_data(cards):
    # The paired base coding result and denominators appear in the scorecard notes.
    math_card, tool_card = cards[MATH], cards[TOOLS]
    if (math_card["dataset_name"], tool_card["dataset_name"]) != (
        "python_coding_dev_plus_holdout_50_k4",
        "toolcall_orchestration_abstention_48",
    ):
        raise ValueError("The featured studies changed. Review tasks and denominators.")
    m, t = math_card["metrics"], tool_card["metrics"]
    return {
        "code": [
            85,
            count(m["holdout_30_coding_pass_rate"], 120),
            count(t["coding_holdout_pass_rate"], 120),
        ],
        "stop": [
            count(t["base_toolcall_abstention_acc"], 16),
            count(m["toolcall_abstention_acc"], 16),
            count(t["toolcall_abstention_acc"], 16),
        ],
        "tool": [
            count(t["base_toolcall_overall_acc"], 48),
            count(m["toolcall_overall_acc"], 48),
            count(t["toolcall_overall_acc"], 48),
        ],
        "savings": round(t["tool_token_savings_vs_base"] * 100, 1),
    }


def comparison(study):
    def adapter(slug, name):
        return f'<a href="{REPO}/blob/{quote(REF)}/recipes/{slug}/scorecard.json">{name} ↗</a>'

    header = f"""<table aria-label="Correct attempts on each test">
    <thead><tr><th>What we counted</th><th>Qwen</th>
    <th>{adapter(MATH, "Math")}</th><th>{adapter(TOOLS, "Tools")}</th></tr></thead><tbody>"""
    for key, label, total in [
        ("code", "Passing Python attempts", 120),
        ("stop", "Correctly skipped a tool", 16),
        ("tool", "All tool decisions", 48),
    ]:
        cells = "".join(f"<td>{n} / {total}</td>" for n in study[key])
        header += f'<tr><th scope="row">{label}</th>{cells}</tr>'
    saving = study["savings"]
    direction = "fewer" if saving >= 0 else "more"
    return (
        header
        + f"""</tbody></table>
    <p>On the 48 tool requests, the tools cartridge used {abs(saving)}% {direction} tokens
    than the original. Tokens are the pieces of text the model processes. Those 48 requests include the 16 where it should have held back.</p>
    <p class="fine">The coding test used 30 held-back problems, four attempts each. Each cartridge is about 83 MB.
    <a href="https://huggingface.co/collections/btdeviant/wsp-evolve-cartridges">Browse the adapters ↗</a></p>"""
    )


def report_highlight(data):
    """Describe comparable measurements from the three published study layouts."""
    runs = data.get("summaries", {})
    if "POOLED_J0_homo" in runs:
        same, mixed = runs["POOLED_J0_homo"], runs["POOLED_J1_hetero"]
        return (
            f"Total tokens · one shared cartridge {same['total_tokens']:,} · "
            f"mixed cartridges {mixed['total_tokens']:,}"
        )
    if "C_base_collab" in runs:
        return (
            "Team votes correct · original "
            + percent(runs["C_base_collab"]["vote_at_3"])
            + " · with cartridge "
            + percent(runs["D_wsp_collab"]["vote_at_3"])
        )
    if "oe_r16" in runs and "base" in runs:
        return (
            "Tasks solved · original "
            + percent(runs["base"]["solve_rate"])
            + " · with OE-R16 "
            + percent(runs["oe_r16"]["solve_rate"])
        )
    return ""


def findings(root, rows):
    articles = []
    for path in (root / "docs/findings").glob("*.json"):
        item = load(path)
        stamp = date.fromisoformat(item["date"])
        target = safe_file(root, item["source"])
        source = link(root, target, "See the evidence ↗")
        text = f"""<div class="entry"><small>{stamp.strftime("%d %b %Y")}</small>
        <h3>{escape(item["title"])}</h3><p>{escape(item["result"])} {escape(item["limit"])}</p>
        {source}</div>"""
        articles.append((stamp, text))
    reports = []
    for path in sorted((root / "docs/benchmarks").glob("*_summary.json")):
        data = load(path)
        label = data.get("experiment") or data.get("suite") or path.stem
        tasks = data.get("tasks_per_seed") or data.get("tasks") or data.get("holdout_tasks")
        suffix = f" · {tasks} tasks" if type(tasks) is int else ""
        title = link(root, path, label.replace("_", " ") + suffix)
        reports.append(f"<li>{title}<span>{escape(report_highlight(data))}</span></li>")
    entries = "".join(text for _, text in sorted(articles, reverse=True))
    return (
        entries
        + f"""
    <details id="catalog"><summary>Recipes and scores ({len(rows)})</summary>
    <p class="fine">These tests use different tasks and base models. Each scorecard gives the setup and limitations.</p>
    <ul>{"".join(rows)}</ul></details>
    <details><summary>Team experiments ({len(reports)})</summary><ul>{"".join(reports)}</ul></details>"""
    )


def render(root=ROOT):
    root = root.resolve()
    cards, rows = read_catalog(root)
    study = study_data(cards)
    illustration = json.dumps(load(SITE / "illustration.json"), separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    script = f"const study={json.dumps(study, allow_nan=False)};\nconst data={illustration};\n"
    script += "\n".join(read(SITE / f) for f in ("drawing.js", "story.js", "player.js"))
    fragments = {
        key: read(SITE / f"{key.lower()}.html") for key in ("VIEWER", "PROJECTS", "EXPERIMENTS")
    }
    fragments.update(
        TESTS=comparison(study),
        FINDINGS=findings(root, rows),
        CODE=script,
        STYLE=read(SITE / "base.css"),
    )
    return re.sub(
        r"<!-- (\w+) -->|/\* (\w+) \*/",
        lambda m: fragments[m[1] or m[2]],
        read(SITE / "index.html"),
    )


if __name__ == "__main__":
    out = ROOT / "build/pages/index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(), encoding="utf-8")
    print(f"Built {out.relative_to(ROOT)}")
