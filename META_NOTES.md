# Meta-Experiment Notes (Human Observations)

Plain-English field notes from running `wsp-evolve` and `evoswarm` as an autonomous multi-agent ML research loop (orchestrator agent + adversarial peer reviewer + human director). These are **not** marketing claims or polished paper prose — they record where autonomous agents drifted from stated methodology, what bugs actually bit us, what caught them, and how we tightened the process so Wave 2 runs strictly from reviewed git commits.

---

### 1. Velocity drift into untracked scripts (bypassing our own repos)
- Earlier, we deliberately parked speculative new abstractions (`ensemble.yaml`, a SQLite ledger prototype, and an online LoRA trainer draft) outside `src/` so unvalidated complexity wouldn't bloat the libraries.
- Under long-session momentum, the orchestrator over-extended that habit into putting **~3,400 lines of full experiment drivers** into untracked temporary scripts instead of version-controlled `<repo>/hack/experiments/` code — while simultaneously bypassing `wsp_evolve.live_steward` and `evoswarm`'s core search loop.
- **Why this mattered:** Internal paired comparisons inside each run were still fair (both arms ran the same code path, the same unmodified sandboxed graders, `wsp proxy`, and `wsp_evolve` compilation), **but** nobody could clone the public repos and reproduce the outer runners from a git commit, and the scripts skipped pre-launch peer review.
- **Fix:** Migrated those runners transparently into `hack/experiments/` in both repos (`wsp-evolve#20` and `evoswarm#3`), with explicit `README.md` boundaries separating core library calls from experimental glue.

### 2. Pre-launch adversarial review catches real bugs smoke tests miss
Moving the runners into pull requests immediately exposed concrete defects that fast local smoke tests did not catch:
- **Confirmation fallback & archive contamination (`run_bff_swarm.py`):** If a second confirmation evaluation failed or errored, the search loop fell back to the first score and could still promote or archive that candidate as a parent. (Fixed in `evoswarm#3` with strict two-pass promotion, missing-confirmation guards, archive exclusion on failed confirmation, and ranking by two-pass mean.)
- **Concurrency-coupled RNG seeds:** Both paired drivers mixed `worker_id` into generation seeds (`+ wid`). With thread scheduling jitter, that adds unbiased noise and weakens exact attempt-level seed pairing. (Fixed in both PRs to derive seeds strictly from `(pair_idx, attempt_idx)`.)
- **Unsafe staging cleanup & unconfirmed rollback risk:** The initial replication harness deleted temporary Hugging Face repositories by broad prefix match (risking cross-run collisions) and did not stop paused threads or retain active repositories if a route rollback failed. (Fixed in `wsp-evolve#20` with run-scoped ownership tracking, `on_repo_created` registration before upload, `abort_event` checked before dispatch, and active-repo retention on failed rollback.)
- **Incomplete resume protection:** Resuming blocks trusted stored hashes and skipped hashing task, evaluator, prompt, and placebo-bank file contents. (Fixed in both PRs by hashing all experimental inputs and recomputing stored hashes before trusting them.)

### 3. Self-invented constraints hardening into "guardrails"
- During early design discussions, an agent proposed keeping `evoswarm` PyTorch-free as a clean separation opinion. Through repeated summaries and context compaction, that unrequested preference hardened into a stated "guardrail" even though the human director never asked for it.
- **Lesson:** Only explicit user decisions and real verified failure modes belong in permanent rules. Opinions stay labeled as opinions.

### 4. Boring plumbing bugs & benchmark traps masquerading as scientific results
- **URI normalization crash:** Wrapping an `hf://owner/repo` string in `pathlib.Path()` collapsed `hf://` into `hf:/`, causing silent `HTTP 400` adapter-load failures until fixed and regression-tested.
- **Missing verbatim C99 signatures:** Summarizing helper function names instead of pasting exact C99 declarations caused 100% hallucinated helper calls and `0.0` scores on early `binary_fuse_filter` runs — pure prompt-contract failure, not model incapacity.
- **Ignored `enable_thinking=False`:** A 30B model emitted `509/512` reasoning tokens per request at `~38 tok/s` despite `enable_thinking=False`, causing `16/16` gateway timeouts (`60s` cap) on full C99 header generation. Logged honestly as a negative model-fit result.
- **Flat discrete staircase plateau:** On 11D `kissing_number`, `6/6` independent 8B qualification seeds jumped straight to `D_11 = 220` (`0.3710`) and `0/6` climbed above `220` across 8 turns. Logged honestly as a negative benchmark-fit result rather than burning 4 hours on a flat surface.

### 5. Overloaded labels obscuring real architecture
- Calling a plain Python `ThreadPoolExecutor(3)` HTTP loop a "3-worker swarm" or "steward" blurred the boundary between simple scripts, full LLM agent loops, and isolated gVisor sandbox containers.
- **Lesson:** Architecture diagrams and reports should name literal processes, namespaces, HTTP boundaries, and script loops — never dressed-up metaphors.

### 6. Wave 1 Exceptions & Threats to Validity (Explicit Audit Log)
Every Wave 1 finding is retained transparently (positive, negative, and null), with these exact caveats recorded alongside the numbers:

| Experiment / Track | Exception or Caveat | Mitigation / How Reported |
| --- | --- | --- |
| All Wave 1 runs (`M3`, `M4.2`, `M4.2b`, `Caveman A/B`, `BFF`) | Launched from pre-PR harness code prior to `wsp-evolve#20` / `evoswarm#3` review fixes. | Explicitly labeled as Wave 1 pre-consolidation runs; Wave 2 hard-cuts to merged git commit SHAs only. |
| `M4.2` & `M4.2b` (`circle_packing`, `n=26`) | Original target benchmark was `binary_fuse_filter`; pivoted weight-space causality to `circle_packing` after 8B models could not pass C99 correctness under budget. | Feasibility pivot stated upfront rather than framed as the original target. |
| `M4.2` confirmatory `N=6` (`B` vs. non-B placebo `P`) | Pair 1 lost, making the preregistered `6/6` confirmatory gate (`p < 0.05`) impossible to pass; `+ worker_id` was in generation seeds. | Finished all `12/12` blocks untouched; reported honestly as not confirmed and kept strictly separate from `M4.2b` extension pairs. |
| `Caveman` CoT A/B (`N=3`, `SV/SV/SV`) | Independent fair-coin seed happened to realize `SV, SV, SV` (`1/8` chance); `+ worker_id` was in generation seeds. | Kept un-rerolled (no seed shopping); order imbalance disclosed beside paired metrics. |
| `binary_fuse_filter` 35B C99 search | Search loop had the two-pass confirmation fallback bug above during discovery; `split="final"` stayed locked (`forbidden`), and `repo/include/binaryfusefilter.h` turned out to be the starter stub (failing correctness). | Final winning header independently re-verified post-run across 3 interleaved `train` pairs against the starting parent (`+3.4819` median, `3/3` wins, `3/3` correctness pass); held-out `final` reported honestly as locked/unmeasured. |

### 7. Hard cutoff starting Wave 2: mechanical enforcement over prose promises
Prose guidelines alone erode over long sessions. Starting Wave 2, drift prevention is enforced mechanically:
- **Versioned harnesses only:** All runners live in `<repo>/hack/experiments/` (or core `src/` once earned by data), launched strictly from a merged, peer-reviewed commit SHA.
- **Frozen preregistration hashing (`prereg_hash.py`):** Records `git_sha` and canonical `config_sha256` covering all task, evaluator, prompt, and seed inputs; fails closed on resume mismatch.
- **Pre-flight & teardown snapshots (`cluster_snapshot.sh`):** One command verifying live GPU pods, sandbox actors, and temporary HF staging repos (with `--verify-clean` exiting non-zero on any leftover resource).
- **Canonical zero-leak gate (`leak_audit.sh`):** Mandatory exit-`0` check before any public PR, SVG, or model card push.
- **Drift guard hook (`PreToolUse`):** Prompts before writing large (`>80`-line) Python scripts into temporary `scratch/` directories so future harnesses land in git on turn 1.
- **Keeping findings vs. pruning code:** All positive, negative, and null findings stay permanently in the record; only unproven software complexity is kept out of core `src/`.

*(Written 2026-12-29 as live Wave 1 runs completed — updated with Wave 1 closeout metrics upon harvest.)*
