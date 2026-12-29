# Weight Space on GitHub Pages

[Open the site](https://mad-deecent.github.io/wsp-evolve/). It builds into one portable HTML file. It runs locally without a model, network calls or an inference server. Outbound links open the source material.

## Preview

From the repository root, with Python 3.10 or newer, run

```sh
python3 -m unittest discover -s site -p 'test_*.py'
python3 site/build.py
```

Open `build/pages/index.html`. The generator reads the repository checkout and uses the Python standard library. Only the built page goes to Pages.

## Publish a result

- **New cartridge** — Register it in `recipes/catalog.json` using the [catalog schema](../recipes/SCHEMA.md). The page lists recipes and reads the metrics from their scorecards. Unrecognized tests get a link and sample size. Add a label in `read_catalog` for new metrics. A build does not run inference or certify the reported scores.
- **New team experiment** — Commit its public summary as `docs/benchmarks/<name>_summary.json` with an `experiment` or `suite` name. The page links the summary automatically. For a new data shape, add the comparison you want to show in `report_highlight`.
- **Plain-language findings** — Add one JSON file per result in [docs/findings](../docs/findings/). Copy the example with a new ISO date, title, result, limitation and repository-relative evidence path. The page escapes text, checks the evidence file exists and puts recent entries first. Review for public release before merging. Publish summaries only, keeping private prompts and raw traces out of the repository.

The animation reads the featured Qwen3 scores from the two scorecards. The base coding count of 85/120 is derived from the 70.8% in the holdout notes. If you change the underlying study, review the denominators in `study_data`, the story in `story.js` and the interpretation in `index.html`. Dated findings and earlier experiment demos describe historical runs. The synthetic network in `illustration.json` illustrates patterns. The three endings are simulations.

## Deployment

[Weight Space Pages](../.github/workflows/pages.yml) uses `dorny/paths-filter` on pull requests and pushes to main. Relevant pull requests run the tests and build with read-only permissions. Merging changes to site inputs, catalog data, benchmark summaries, findings or the workflow triggers a Pages deployment. Unrelated pushes run only the change check. Use **Run workflow** on main to rebuild manually.

Pages uses **GitHub Actions** as the publishing source. This workflow listens to this repository only. To feature a result from a sibling project, bring its public summary into this repository.
