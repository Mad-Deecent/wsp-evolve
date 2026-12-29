# Experimental Harnesses (`hack/experiments/`)

This directory tracks the exact Python drivers used to run the weight-space causal experiments (`M3`, `M4.2`, and `M4.2b`) under version control so every positive, negative, and null result is auditable and tied to a git commit.

## What Uses Core `wsp-evolve` vs. What Is Experimental Harness Glue

Transparency matters — do not confuse these scripts with the core library:

- **Core `wsp-evolve` components actually exercised by these runs:**
  - `wsp proxy` (live routing, zero-drop `/admin/swap`, OTel/JSONL telemetry)
  - `wsp_evolve.core.compile_delta`
  - `wsp_evolve.exporters.get_exporter`
  - `wsp_evolve.schema.RecipeSpec`
- **Experimental glue living here in `hack/experiments/` (not yet consolidated into core):**
  - `m3_harness.py` — HTTP OpenAI chat client, `BudgetLedger`, swap guard, curve metrics, and random bounded proposer.
  - `canary_bank.py` / `section_patcher.py` / `sandbox_client.py` — vendored C99 canary bank, section-patcher, and sandbox session helpers imported by `m3_harness.py`.
  - `py_canary_bank.py` — sealed 24-task Python/NumPy canary panel grader and promotion gate.
  - `py_opt_harness.py` — parallel `ThreadPoolExecutor` optimization driver and fixed-cadence `_run_steward_tick()` loop (note: this does **not** invoke `wsp_evolve.live_steward` yet; consolidating onto `live_steward` is planned follow-up work).
  - `run_placebo_replication.py` — paired `B` (state-aligned telemetry) vs. `P` (non-B historical placebo telemetry) replication driver (`N = 6`, independent fair-coin pair order matching the exact `2^6 = 64` sign-flip test, run-scoped staging repo tracking, and `config_sha256`-verified resume).
  - `run_m42b_ext.py` — separate fresh-seed extension runner with explicit `--staging-prefix` flag and absolute pair-index seed derivation (`seed_base + pair_idx * 11000`).
  - `test_placebo_replication.py` — offline unit tests for randomization, placebo source isolation, proposer parity, exact sign-flip math, run-scoped cleanup, hash-verified resume, and worker-independent seeding.

## Environment Variables (No Hardcoded Cluster Addresses)

| Variable | Default | Purpose |
| --- | --- | --- |
| `WSP_TELEMETRY_BOARD_URL` | `""` (disabled) | Optional HTTP endpoint for alert posts |
| `WSP_TELEMETRY_SENDER` | `"wsp-experiment"` | Sender label for alert posts |
| `WSP_VLLM_MODELS_URL` | `"http://127.0.0.1:8000/v1/models"` | Inference server `/v1/models` endpoint |
| `WSP_BASES_DIR` | `./bases` | Directory containing cached donor SVD bases |
| `WSP_HF_OWNER` | `"btdeviant"` | Hugging Face namespace for temporary staging repos |
| `ATE_ATESPACE` | `"default"` | Sandbox namespace passed to `kubectl-ate` |

## Offline Tests

```bash
uv run pytest hack/experiments/test_placebo_replication.py -v
```
