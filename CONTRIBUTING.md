# Contributing

Thanks for taking a look. This is an internal tool so contributions are invite-only for now, but here's how things are set up if you're working on it.

---

## Getting started

```bash
git clone https://github.com/YOUR_USERNAME/spend-pacer.git
cd spend-pacer
pip install -r requirements.txt
```

## Project structure

The code has a clear separation of concerns:

- **`pacing.py`** — pure calculation logic, no I/O. All math lives here.
- **`cli.py`** — input/output only. Reads from terminal, calls pacing.py, prints results.
- **`pandas_pacing.py`** — wraps pacing.py for DataFrame/CSV/Excel workflows.
- **`dashboard.html`** — self-contained frontend. All JS is inline — no build step.

The rule: `pacing.py` should never import from or know about `cli.py`, `pandas_pacing.py`, or `dashboard.html`. Changes to the calculation logic go in `pacing.py`. Everything else is a consumer of it.

## Making changes

**For calculation changes** — edit `pacing.py` and verify the math manually against a known example. The formula is straightforward enough that a spreadsheet check works fine.

**For CLI changes** — edit `cli.py`. Test both interactive mode (`python cli.py`) and flag mode (`python cli.py --budget ... --days ... --elapsed ... --spent ...`).

**For pandas changes** — edit `pandas_pacing.py`. Run it against `example_campaigns.csv` to make sure the column alias resolution still works:

```bash
python -c "
from pandas_pacing import pacing_from_csv, pacing_summary
r = pacing_from_csv('example_campaigns.csv')
print(pacing_summary(r).to_string())
"
```

**For dashboard changes** — edit `dashboard.html` and open it in a browser. All logic is in the `<script>` block at the bottom. The `calculate()` function mirrors the math in `pacing.py` — if you change the core formula in one, update the other.

## Code style

- Plain Python — no type checker or linter enforced, but type hints are used throughout
- Comments explain *why*, not just what — especially for the math
- No external dependencies in `pacing.py` or `cli.py` (rich is optional)
- Keep `dashboard.html` self-contained — no npm, no build step, no CDN dependencies

## Reporting issues

Open a GitHub Issue with:
- What you entered
- What you expected
- What you got instead
