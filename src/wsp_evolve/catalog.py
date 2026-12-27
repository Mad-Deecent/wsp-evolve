"""Bundled recipe catalog discovery and validation."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from wsp_evolve.schema import RecipeSpec, ScorecardSpec, load_recipe, load_scorecard


@dataclass(frozen=True)
class CatalogEntry:
    slug: str
    recipe_path: Path
    scorecard_path: Path | None
    recipe: RecipeSpec
    scorecard: ScorecardSpec | None


def find_recipes_root() -> Path:
    """Locate bundled recipes/ either inside the wheel package or repo root."""
    pkg_dir = Path(__file__).resolve().parent
    candidates = [
        pkg_dir / "recipes",
        pkg_dir.parents[1] / "recipes",
    ]
    for c in candidates:
        if c.is_dir():
            return c
    return pkg_dir / "recipes"


def list_catalog_recipes(recipes_root: Path | None = None) -> list[CatalogEntry]:
    root = recipes_root or find_recipes_root()
    if not root.is_dir():
        return []
    entries: list[CatalogEntry] = []
    for rp in sorted(root.rglob("recipe.yaml")):
        recipe = load_recipe(rp)
        sc_path = rp.parent / "scorecard.json"
        sc = load_scorecard(sc_path) if sc_path.exists() else None
        entries.append(
            CatalogEntry(
                slug=recipe.slug,
                recipe_path=rp,
                scorecard_path=sc_path if sc_path.exists() else None,
                recipe=recipe,
                scorecard=sc,
            )
        )
    return entries


def resolve_recipe_ref(slug_or_path: str | Path, recipes_root: Path | None = None) -> CatalogEntry:
    p = Path(slug_or_path)
    if p.exists():
        rp = p / "recipe.yaml" if p.is_dir() else p
        recipe = load_recipe(rp)
        sc_path = rp.parent / "scorecard.json"
        sc = load_scorecard(sc_path) if sc_path.exists() else None
        return CatalogEntry(
            slug=recipe.slug,
            recipe_path=rp,
            scorecard_path=sc_path if sc_path.exists() else None,
            recipe=recipe,
            scorecard=sc,
        )

    slug = str(slug_or_path).strip().rstrip("/")
    for entry in list_catalog_recipes(recipes_root):
        if entry.slug == slug or entry.recipe_path.parent.name == slug:
            return entry
    available = ", ".join(e.slug for e in list_catalog_recipes(recipes_root))
    raise FileNotFoundError(f"Recipe {slug_or_path!r} not found. Available: {available or '(none)'}")


def validate_recipe_bundle(
    recipe_path: Path | str,
    scorecard_path: Path | str | None = None,
    require_scorecard_gates: bool = False,
    *,
    require_marketplace_gates: bool = False,
) -> tuple[RecipeSpec, ScorecardSpec | None, list[str]]:
    strict = require_scorecard_gates or require_marketplace_gates
    entry = resolve_recipe_ref(recipe_path)
    sc = load_scorecard(scorecard_path) if scorecard_path else entry.scorecard
    gate_failures: list[str] = []
    if sc is not None:
        gate_failures = sc.verify_scorecard_gates(entry.recipe)
    elif strict:
        gate_failures = ["Missing scorecard.json (required for scorecard gates)."]
    if strict and gate_failures:
        raise ValueError("Scorecard gate failures: " + "; ".join(gate_failures))
    return entry.recipe, sc, gate_failures
