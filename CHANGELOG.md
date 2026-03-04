# Changelog

All notable changes to spend-pacer are documented here.

---

## v1.4.0
- Added `dashboard.html` — fully self-contained browser UI, no Python or installs required
- Spend curve chart shows actual spend, ideal pace line, and projected trajectory over the full flight
- Dashboard works offline and can be hosted on GitHub Pages with no configuration
- Added detailed inline comments throughout all Python files explaining the math and logic

## v1.3.0
- Added `export_report()` to `pandas_pacing.py` — outputs a formatted Excel file with styled headers and auto-fit column widths
- CLI now accepts `--budget`, `--days`, `--elapsed`, `--spent` flags for non-interactive use (useful for scheduled scripts)
- Fixed edge case where `required_daily_spend` would throw `ZeroDivisionError` on the last day of a flight

## v1.2.1
- Fixed column alias resolution in `pandas_pacing.py` — platform exports using `"cost"` or `"actual_spend"` now map correctly to `spend_to_date`
- CLI prompt now shows the valid range for days elapsed inline (e.g. `Days Elapsed (0–30):`)

## v1.2.0
- Added `pandas_pacing.py` for bulk campaign analysis
- `pacing_from_csv()` and `pacing_from_excel()` loaders added
- `pacing_summary()` helper for quick multi-campaign overviews
- `PacingResult.to_dict()` added for easier DataFrame construction

## v1.1.0
- Switched core result type from plain `dict` to `PacingResult` dataclass — cleaner access via dot notation (`r.required_daily_spend` vs `r["required_daily_spend"]`)
- Added optional `rich` output to CLI — falls back to plain text automatically if not installed
- Added `projected_variance_pct` metric

## v1.0.1
- Input validation now raises descriptive `ValueError` messages instead of cryptic divide-by-zero errors
- Added `avg_daily_spend` to output (was being calculated internally but not surfaced)

## v1.0.0
- Initial version — single `calculate_pacing()` function and plain-text CLI
- Metrics: ideal spend, variance, pacing rate, required daily spend, projected final spend
