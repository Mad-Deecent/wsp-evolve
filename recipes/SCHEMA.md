# Recipe & Scorecard Registry Schema (`wsp-recipe/v1`, `wsp-scorecard/v1`)

Instead of hosting derived weight binaries (which inherit upstream model license restrictions), the `recipes/` registry stores **declarative ~2 KB YAML recipes** plus a **verified `scorecard.json`**. Any user can deterministically compile a recipe against their own local or Hugging Face checkpoints with `wsp build`.

## Submitting a Community Recipe (PR Checklist)

1. Place your files under `recipes/<base-family>/<slug>/`:
   - `recipe.yaml` (`schema_version: wsp-recipe/v1`)
   - `scorecard.json` (`schema_version: wsp-scorecard/v1`)
2. Include exact `base_model.model_id` and `donors[].model_id` (pin `revision` SHAs when possible).
3. Ensure `band_weights` slices are strictly disjoint (`lo:hi` with `0 <= lo < hi <= 64`).
4. Verify your scorecard passes all marketplace promotion gates:
   ```bash
   wsp validate-recipe recipes/<base-family>/<slug> --require-marketplace-gates
   ```
   Required gates:
   - `n_errors == 0`
   - `vs_base`: `delta > 0` and paired problem-cluster permutation `perm_p < 0.05`
   - `vs_spectrum_matched_randctrl`: `delta > 0` and `perm_p < 0.05` (generate control with `wsp build ... --randctrl-seed 3407`)
   - `guardrails_passed == true`
   - `recipe_sha256` matches `recipe.canonical_sha256()`

Community voting and discussion can live directly on GitHub Pull Requests and Discussions without needing any custom backend database.
