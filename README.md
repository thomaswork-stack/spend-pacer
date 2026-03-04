# spend-pacer

Internal media team utility for checking campaign budget pacing. Enter your budget, flight length, days elapsed, and spend to date — get back the exact daily spend you need to set to finish on budget.

Works three ways: browser dashboard, terminal CLI, or pandas for bulk analysis.

---

## Quick demo

```
$ python cli.py --budget 50000 --days 30 --elapsed 12 --spent 17500

  ★ Required Daily Spend:    $      1,805.56
  Status:                    Slightly Underpacing
  Pacing Rate:                        87.5%
  Projected Final Spend:     $     43,750.00
```

---

## Dashboard (no install needed)

Open `dashboard.html` directly in any browser — no Python, no server, no setup:

```bash
open dashboard.html        # macOS
start dashboard.html       # Windows
xdg-open dashboard.html    # Linux
```

Type in your numbers and everything updates live. Works offline.

> **GitHub Pages:** Enable Pages on your repo and the dashboard will be live at
> `https://YOUR_USERNAME.github.io/spend-pacer/dashboard.html`

---

## Setup

**Requirements:** Python 3.8+ — no mandatory dependencies.

```bash
git clone https://github.com/YOUR_USERNAME/spend-pacer.git
cd spend-pacer
```

Install optional extras for nicer output and bulk analysis:

```bash
pip install -r requirements.txt

# Or pick only what you need:
pip install rich          # colored terminal output
pip install pandas        # bulk CSV/Excel analysis
pip install openpyxl      # Excel read/write
```

---

## Usage

### CLI — interactive mode

```bash
python cli.py
```

Prompts you for each value one at a time. Good for quick daily checks.

### CLI — flag mode

```bash
python cli.py --budget 50000 --days 30 --elapsed 12 --spent 17500
```

Pass all four values at once. Good for scripting or if you already have the numbers ready.

| Flag | Description |
|------|-------------|
| `--budget` | Total campaign budget ($) |
| `--days` | Total days in the flight |
| `--elapsed` | Days elapsed so far |
| `--spent` | Spend to date ($) |

### Pandas — bulk CSV analysis

```python
from pandas_pacing import pacing_from_csv

results = pacing_from_csv("my_campaigns.csv")
print(results[["campaign", "required_daily_spend", "pacing_rate", "status"]])
```

### Pandas — from a DataFrame

```python
import pandas as pd
from pandas_pacing import pacing_from_df

df = pd.DataFrame([
    {"campaign": "Brand",    "total_budget": 50000, "days_in_period": 30, "days_elapsed": 12, "spend_to_date": 17500},
    {"campaign": "Retarget", "total_budget": 10000, "days_in_period": 14, "days_elapsed":  5, "spend_to_date":  4800},
    {"campaign": "Search",   "total_budget": 25000, "days_in_period": 31, "days_elapsed": 15, "spend_to_date": 12100},
])

results = pacing_from_df(df)
print(results[["campaign", "required_daily_spend", "status"]])
```

### Pandas — export to Excel

```python
from pandas_pacing import pacing_from_excel, export_report

results = pacing_from_excel("campaigns.xlsx")
export_report(results, "pacing_report.xlsx")
```

### Import as a module

```python
from pacing import calculate_pacing

r = calculate_pacing(
    total_budget=50_000,
    days_in_period=30,
    days_elapsed=12,
    spend_to_date=17_500,
)

print(r.required_daily_spend)   # 1805.56  ← set this as your daily cap
print(r.pacing_rate)            # 87.5
print(r.status)                 # "Slightly Underpacing"
print(r.projected_final_spend)  # 43750.0
print(r.to_dict())              # all metrics as a plain dict
```

---

## Column name flexibility

`pandas_pacing.py` accepts whatever column names your platform exports. These all resolve correctly without any renaming:

| Field | Accepted names |
|-------|---------------|
| `total_budget` | `budget`, `total budget`, `Budget`, `Total Budget` |
| `days_in_period` | `days`, `flight_days`, `period_days`, `Flight Days` |
| `days_elapsed` | `elapsed`, `days_passed`, `elapsed_days`, `Days Elapsed` |
| `spend_to_date` | `spend`, `spent`, `cost`, `actual_spend`, `Amount Spent` |
| `campaign` | `campaign_name`, `name`, `Campaign Name` |

---

## Metrics reference

| Metric | Description |
|--------|-------------|
| `required_daily_spend` | Daily budget cap needed to finish exactly on budget |
| `ideal_spend` | Expected cumulative spend at this point in the flight |
| `variance` | Actual spend minus ideal spend |
| `variance_pct` | Variance as % of ideal |
| `pacing_rate` | Actual ÷ ideal × 100 |
| `status` | On Pace / Overpacing / Slightly Underpacing / Underpacing |
| `avg_daily_spend` | Actual daily average so far |
| `projected_final_spend` | Where you'll land if current pace continues |
| `projected_variance` | Projected over/under vs. total budget |
| `budget_remaining` | Unspent budget |
| `days_remaining` | Days left in the flight |

**Status thresholds:**

| Pacing Rate | Status |
|-------------|--------|
| ≥ 105% | Overpacing |
| 95–105% | On Pace |
| 80–95% | Slightly Underpacing |
| < 80% | Underpacing |

---

## File structure

```
spend-pacer/
├── dashboard.html         # browser UI — open directly, no install needed
├── pacing.py              # core calculation engine, zero dependencies
├── cli.py                 # command-line interface
├── pandas_pacing.py       # bulk CSV/Excel analysis add-on
├── example_campaigns.csv  # sample data to test with
├── requirements.txt       # optional dependencies
├── CHANGELOG.md           # version history
└── README.md
```

---

## Notes

- `required_daily_spend` returns `0` if the flight is already over (`days_remaining = 0`)
- Numbers are returned unrounded — round at the display/reporting layer if needed
- The tool assumes even daily pacing — it doesn't account for platform delivery curves, dayparting, or budget cliffs
