# Recipe & Scorecard Catalog Schema (`wsp-recipe/v1`, `wsp-scorecard/v1`)

Instead of hosting derived weight binaries (which inherit upstream model license restrictions), the local `recipes/` catalog stores **declarative ~2 KB YAML recipes** plus a **verified `scorecard.json`**. Any user can deterministically compile a recipe against their own local or Hugging Face checkpoints with `wsp build`.

## Domain Glossary (Ubiquitous Language)

| Term | Meaning |
| :--- | :--- |
| **Recipe** | Declarative `~2 KB` YAML (`wsp-recipe/v1`) specifying base model, donor checkpoints, SVD rank bands, and layer/module weighting profiles. |
| **Scorecard** | Evaluation record (`wsp-scorecard/v1`, `scorecard.json`) binding benchmark metrics, guardrails, and paired stats to a recipe's canonical SHA-256. |
| **Catalog** | The local, git-tracked collection of curated recipes under `recipes/` in this repository today. *(A hosted community marketplace is a future roadmap item — not implemented yet.)* |
| **Scorecard Gates** | The automated pass/fail checklist verified by `wsp validate-recipe --require-scorecard-gates` (zero errors, `p<0.05` vs base & random control, `guardrails_passed == true`, matching recipe SHA). |
| **Cartridge** | A compiled, hot-swappable adapter binary (`PEFT` LoRA, `GGUF` v3 LoRA, or merged checkpoint) produced by `wsp build` from a Recipe. |

## Submitting a Recipe to the Local Catalog (PR Checklist)

1. Place your files under `recipes/<base-family>/<slug>/`:
   - `recipe.yaml` (`schema_version: wsp-recipe/v1`)
   - `scorecard.json` (`schema_version: wsp-scorecard/v1`)
2. Include exact `base_model.model_id` and `donors[].model_id` (pin `revision` SHAs when possible).
3. Ensure `band_weights` slices are strictly disjoint (`lo:hi` with `0 <= lo < hi <= 64`).
4. Verify your scorecard passes all catalog scorecard gates:
   ```bash
   wsp validate-recipe recipes/<base-family>/<slug> --require-scorecard-gates
   ```
   Required gates:
   - `n_errors == 0`
   - `vs_base`: `delta > 0` and paired problem-cluster permutation `perm_p < 0.05`
   - `vs_spectrum_matched_randctrl`: `delta > 0` and `perm_p < 0.05` (generate control with `wsp build ... --randctrl-seed 3407`)
   - `guardrails_passed == true`
   - `recipe_sha256` matches `recipe.canonical_sha256()`

> **Scorecard gates vs. research acceptance criteria:** Passing the catalog scorecard gates above certifies reproducibility, safety guardrails, and statistically significant lift over both the unpatched base model and a spectrum-matched random control. It is intentionally distinct from stricter project-specific research acceptance criteria (for example, `wsp-quantum` Phase 9 evaluated whether a `35 MB` `r=16` candidate beat an earlier `8.85 MB` `r=4` seed on headline single-turn STEM — where `oe-tapered-safe-r16` tied on STEM accuracy while passing all `6/6` guardrails and rescuing `JSON-ToolCall` from `56.25%` to `75.00%`).

Community voting and discussion can live directly on GitHub Pull Requests and Discussions without needing any custom backend database.
