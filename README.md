# Distill

Distill is a local tool for small business owners who are not technical. You describe what you want in plain words, drop in a spreadsheet, and AI models do the work in steps. A verifier checks each step and marks it PASS or FAIL where you can see it.

The app and your files stay on your Mac, but the AI models do not run there. Distill sends Claude your question, a profile of your file (including up to 10 sample rows per sheet) and the computed results, through the `claude` command line tool. It uses the Claude subscription you already have, so there is no API key to set up.

This is a working prototype, not a finished product. This repo is the earlier, Claude-only version, published December 9, 2026. A newer version, where a second model checks the first, is shown on the [showcase page](https://matthewluellen-crypto.github.io/distill01/). Its code is not public yet.

![Distill start screen](docs/screenshots/distill-interface.png)

## How it works

The models talk to each other through Markdown files in a project folder, not through hidden API calls.

1. **Planner** reads your request and a profile of your file, asks questions if something is unclear, and writes a step plan (`work/plan.md`).
2. **Hub** (plain Python, no model) runs the number crunching. Models see up to 10 sample rows per sheet, never the full file. They write "recipes" in a fixed vocabulary, and the hub runs them and saves the results to `work/results/`.
3. **Builder** turns the results into a page (`output/index.html`). It may only copy numbers from the result files.
4. **Verifier** checks the builder's page against the results and writes PASS or FAIL (`work/verification-step-*.md`). The hub only promotes a page to `output/` after a PASS.
5. When the run ends, the hub writes `report.md` in plain language.

Every handoff is a file you can open and read.

![A finished run: the step plan, the conversation between planner, builder and verifier, and the prompt for each step](docs/screenshots/distill-run.png)

## What to look at first

- **The sample run:** [`projects/demo-real-shop/`](projects/demo-real-shop/). The question was "Weekend sales dropped in December. What is driving it, and what should I do about it?"
  - [`report.md`](projects/demo-real-shop/report.md): the plain-language report.
  - [`output/index.html`](projects/demo-real-shop/output/index.html): the page the builder made (download it or open it locally to see it rendered).
  - [`work/`](projects/demo-real-shop/work/): the plan, the step prompts, the verifier's PASS notes, and the conversation log.
  - The input, `input/shop-messy.xlsx`, is made-up data. It is messy on purpose (duplicate rows, name variants, missing prices, dates stored two ways). It is built by `tests/build_messy_shop_xlsx.py`.
- **The design:** [`file-talker-design.md`](file-talker-design.md) explains the file-based approach and the recipe vocabulary.
- **The loop:** [`loop.py`](loop.py) (planner, builder, verifier), [`hub.py`](hub.py) (watches `projects/` and runs the loop), [`server.py`](server.py) (the local web interface).

![The sample report page](docs/screenshots/distill-report.png)

## Run it

You need Python 3 and the [Claude Code](https://claude.com/claude-code) CLI, logged in with your own account. Everything else is the Python standard library.

```bash
python3 server.py
```

Then open http://127.0.0.1:8765. The server binds to your own machine only. It starts the hub if one is not already running.

You can also skip the web page: make a folder in `projects/`, put a file in `projects/<name>/input/` and your question in `projects/<name>/ask.md`, and run `python3 hub.py`.

## Files

| Path | What it is |
|---|---|
| `server.py` | Local web server for the interface (`mockup/index.html`) and a small JSON API |
| `hub.py` | Watches `projects/`, records inputs, runs the loop |
| `loop.py` | Planner, builder, verifier loop through `claude -p` |
| `connectors/` | CSV and Excel readers: profile a file, run recipes in plain Python |
| `number_trace.py` | Traces numbers on a page back to the result files |
| `mockup/index.html` | The interface |
| `status.html` | Read-only status page for the hub |
| `tests/` | Builders for messy test workbooks, answer keys, and checks |
| `iteration-5-report.md` | A written report from one build iteration |

## Limits

- Only Claude runs in this version. The model pickers show other choices, but they fall back to Claude with a note. So the verifier is Claude checking Claude, not an independent check.
- Reads CSV and Excel (`.xlsx`) files only.
- The hub also checks that every number on a page traces to a result file (`number_trace.py`).
- The verifier is a model too. A PASS means the page matched the result files, not that the advice is right.

## Links

- Portfolio: https://muse.ai/s/project-portfolio-xiv6exkarx01xme/EA0d5ILRkgqSwvImb7W4L73T0nu7UHMrp9V2rmJ7bw0
- There is no live demo. Distill runs locally.
