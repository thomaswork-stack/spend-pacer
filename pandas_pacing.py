"""
pandas_pacing.py — Bulk pacing analysis using pandas.

While cli.py is for checking one campaign at a time, this module is for
when you have a spreadsheet or CSV export with many campaigns and want to
calculate pacing for all of them at once.

Typical workflow:
    1. Export your campaign data from Google Ads / Meta / DV360 / wherever
    2. Pass the CSV (or Excel file, or DataFrame) into one of the loaders here
    3. Get back the same data with all pacing metrics appended as new columns
    4. Optionally export to a formatted Excel report

Column names are matched flexibly (see ALIASES below) so you generally
don't need to rename your platform's export headers before running this.

Requires:
    pip install pandas

For Excel read/write:
    pip install openpyxl
"""

import pandas as pd
from pacing import calculate_pacing  # our core calculation engine


# ---------------------------------------------------------------------------
# COLUMN NAME ALIASES
#
# Different ad platforms export data with different column names for the same
# concept. For example, "budget" in one export might be "total_budget" in
# another, or "Budget" with a capital B.
#
# This dictionary maps each field we need to a list of column names we'll
# accept. The _resolve_col() function below uses this to find the right
# column in whatever DataFrame the user passes in.
#
# To add support for a new column name from your platform, just add it to
# the appropriate list here — no other code changes needed.
# ---------------------------------------------------------------------------

ALIASES = {
    "total_budget": [
        "total_budget", "budget", "total budget", "Budget", "Total Budget"
    ],
    "days_in_period": [
        "days_in_period", "days_in_flight", "flight_days", "days",
        "period_days", "Days", "Flight Days"
    ],
    "days_elapsed": [
        "days_elapsed", "elapsed", "days_passed", "elapsed_days",
        "Elapsed", "Days Elapsed"
    ],
    "spend_to_date": [
        "spend_to_date", "spend", "spent", "cost", "actual_spend",
        "spend to date", "Spend", "Cost", "Amount Spent"
    ],
    "campaign": [
        "campaign", "campaign_name", "name", "Campaign",
        "campaign name", "Campaign Name"
    ],
}


def _resolve_col(df: pd.DataFrame, field: str) -> str:
    """
    Find the actual column name in a DataFrame that matches a known field.

    Loops through all known aliases for the field and returns the first one
    that exists as a column in the DataFrame. Raises a clear error if none
    are found, listing what it expected vs. what was available.

    Args:
        df:    The DataFrame to search
        field: The logical field name (a key in ALIASES, e.g. "total_budget")

    Returns:
        The matching column name string from df.columns

    Raises:
        KeyError: If no alias for the field is found in df.columns
    """
    for alias in ALIASES.get(field, [field]):
        if alias in df.columns:
            return alias  # found a match — return it immediately

    # Nothing matched — raise a helpful error
    raise KeyError(
        f"Could not find a column for '{field}'.\n"
        f"  Expected one of: {ALIASES.get(field, [field])}\n"
        f"  Available columns: {list(df.columns)}\n"
        f"  Tip: rename the column in your CSV, or add your column name to ALIASES in pandas_pacing.py"
    )


# ---------------------------------------------------------------------------
# CORE FUNCTION — processes a DataFrame row by row
# ---------------------------------------------------------------------------

def pacing_from_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate pacing metrics for every row in a DataFrame and return a new
    DataFrame with all the original columns plus pacing metrics appended.

    This is the main function in this module. The convenience loaders below
    (pacing_from_csv, pacing_from_excel) all call this internally after
    loading the file into a DataFrame.

    Required columns (flexible naming — see ALIASES at top of file):
        total_budget, days_in_period, days_elapsed, spend_to_date

    Optional columns:
        campaign — a name/label column. If present, it's moved to the front
                   of the output so it's easy to read.

    If a row has invalid data (e.g. missing values, days_elapsed > days_in_period),
    its metric columns will be set to None and an _error column will explain why.
    This means one bad row won't crash the whole job.

    Args:
        df: Input DataFrame with at least the four required columns

    Returns:
        New DataFrame: all original columns + pacing metric columns appended

    Example:
        import pandas as pd
        from pandas_pacing import pacing_from_df

        df = pd.DataFrame([
            {"campaign": "Brand",   "total_budget": 50000, "days_in_period": 30,
             "days_elapsed": 12, "spend_to_date": 17500},
            {"campaign": "Retarg.", "total_budget": 10000, "days_in_period": 14,
             "days_elapsed": 5,  "spend_to_date": 4800},
        ])
        results = pacing_from_df(df)
        print(results[["campaign", "required_daily_spend", "pacing_rate", "status"]])
    """

    # Work on a copy so we don't modify the caller's original DataFrame
    df = df.copy()

    # Resolve the actual column names for each required field.
    # col["total_budget"] might be "budget" or "Budget" etc. depending on the file.
    col = {
        field: _resolve_col(df, field)
        for field in ["total_budget", "days_in_period", "days_elapsed", "spend_to_date"]
    }

    # Check whether a campaign name column exists (optional but helpful)
    has_campaign = any(alias in df.columns for alias in ALIASES["campaign"])
    campaign_col = _resolve_col(df, "campaign") if has_campaign else None

    # Process each row one at a time and collect results into a list of dicts.
    # We use iterrows() here for clarity — for very large DataFrames (10k+ rows)
    # a vectorized approach would be faster, but for typical campaign sizes this is fine.
    results = []
    for idx, row in df.iterrows():
        try:
            # Run the pacing calculation for this row
            r = calculate_pacing(
                total_budget=float(row[col["total_budget"]]),
                days_in_period=int(row[col["days_in_period"]]),
                days_elapsed=int(row[col["days_elapsed"]]),
                spend_to_date=float(row[col["spend_to_date"]]),
            )
            results.append(r.to_dict())  # convert result to a plain dict

        except (ValueError, TypeError) as e:
            # Something was wrong with this row's data (e.g. NaN, wrong type,
            # days_elapsed > days_in_period). Fill metrics with None and record
            # the error message so the user can debug the specific row.
            empty = {k: None for k in [
                "days_remaining", "daily_budget", "ideal_spend", "variance",
                "variance_pct", "pacing_rate", "status", "budget_remaining",
                "required_daily_spend", "avg_daily_spend", "projected_final_spend",
                "projected_variance", "projected_variance_pct",
            ]}
            empty["_error"] = str(e)  # attach error message as a column
            results.append(empty)

    # Turn the list of result dicts into a DataFrame
    metrics_df = pd.DataFrame(results)

    # The metrics dict from to_dict() includes the input fields (total_budget etc.)
    # as well as the derived metrics. We drop those input fields from metrics_df
    # to avoid duplicating columns that are already in the original df.
    input_cols = list(col.values())
    metrics_df = metrics_df.drop(
        columns=[c for c in input_cols if c in metrics_df.columns],
        errors="ignore"
    )

    # If there's a campaign column, inject it at position 0 so it shows up first
    if campaign_col:
        metrics_df.insert(0, "campaign", df[campaign_col].values)

    # Concatenate the original DataFrame with the new metrics side by side.
    # reset_index(drop=True) ensures row indices align properly.
    return pd.concat(
        [df.reset_index(drop=True), metrics_df.drop(columns=["campaign"], errors="ignore")],
        axis=1  # axis=1 means "join columns side by side" (not stack rows)
    )


# ---------------------------------------------------------------------------
# CONVENIENCE LOADERS — thin wrappers around pacing_from_df
# ---------------------------------------------------------------------------

def pacing_from_csv(path: str, **read_csv_kwargs) -> pd.DataFrame:
    """
    Load a CSV file and calculate pacing metrics for every row.

    This is just pd.read_csv() followed by pacing_from_df(). Any extra
    keyword arguments are passed through to pd.read_csv(), so you can use
    things like encoding="utf-8-sig" for files exported from Excel on Windows,
    or skiprows=1 to skip a header line.

    Args:
        path (str):          Path to the CSV file (relative or absolute)
        **read_csv_kwargs:   Any additional kwargs for pd.read_csv()

    Returns:
        DataFrame with all original columns plus pacing metrics

    Example:
        from pandas_pacing import pacing_from_csv

        results = pacing_from_csv("campaigns.csv")
        print(results[["campaign", "required_daily_spend", "status"]])
    """
    df = pd.read_csv(path, **read_csv_kwargs)
    return pacing_from_df(df)


def pacing_from_excel(path: str, sheet_name=0, **read_excel_kwargs) -> pd.DataFrame:
    """
    Load an Excel file (.xlsx) and calculate pacing metrics for every row.

    Requires openpyxl: pip install openpyxl

    Args:
        path (str):            Path to the .xlsx file
        sheet_name (int|str):  Which sheet to read. 0 = first sheet (default).
                               Can also pass the sheet name as a string.
        **read_excel_kwargs:   Any additional kwargs for pd.read_excel()

    Returns:
        DataFrame with all original columns plus pacing metrics

    Example:
        from pandas_pacing import pacing_from_excel, export_report

        results = pacing_from_excel("campaigns.xlsx", sheet_name="March")
        export_report(results, "march_pacing_report.xlsx")
    """
    df = pd.read_excel(path, sheet_name=sheet_name, **read_excel_kwargs)
    return pacing_from_df(df)


# ---------------------------------------------------------------------------
# EXPORT — write results to a formatted Excel file
# ---------------------------------------------------------------------------

def export_report(df: pd.DataFrame, path: str) -> None:
    """
    Export pacing results to a formatted Excel file with styled headers
    and auto-fitted column widths.

    Requires openpyxl: pip install openpyxl

    Args:
        df (pd.DataFrame): The results DataFrame from pacing_from_df() or loaders
        path (str):        Output file path, e.g. "pacing_report.xlsx"

    Example:
        results = pacing_from_csv("campaigns.csv")
        export_report(results, "output/pacing_report.xlsx")
    """
    # ExcelWriter is a context manager — the file is saved when the with block exits
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Pacing Report")
        ws = writer.sheets["Pacing Report"]

        # Style the header row — dark background, light text, bold
        from openpyxl.styles import Font, PatternFill, Alignment
        header_fill = PatternFill("solid", fgColor="1E3450")
        for cell in ws[1]:  # ws[1] = the first row (header row)
            cell.font      = Font(bold=True, color="E8F0F9")
            cell.fill      = header_fill
            cell.alignment = Alignment(horizontal="center")

        # Auto-fit column widths based on the longest value in each column.
        # Cap at 30 characters so wide columns don't stretch the sheet.
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col) + 4
            ws.column_dimensions[col[0].column_letter].width = min(max_len, 30)

    print(f"  ✅  Report saved to: {path}")


# ---------------------------------------------------------------------------
# SUMMARY HELPER — quick overview table for many campaigns
# ---------------------------------------------------------------------------

def pacing_summary(df_results: pd.DataFrame) -> pd.DataFrame:
    """
    Return a condensed summary showing just the most important metrics
    for each campaign — useful for a quick at-a-glance overview.

    Pulls out: campaign name, required daily spend, pacing rate,
    status, and projected variance %.

    Args:
        df_results: The full results DataFrame from pacing_from_df()

    Returns:
        Smaller DataFrame with just the key columns

    Example:
        results = pacing_from_csv("campaigns.csv")
        print(pacing_summary(results))
    """
    cols = []

    # Find the campaign name column if it exists — try common names in order
    for c in ["campaign", "campaign_name", "name", "Campaign"]:
        if c in df_results.columns:
            cols.append(c)
            break  # stop at the first match

    # Add the key metric columns that are present
    metric_cols = ["required_daily_spend", "pacing_rate", "status", "projected_variance_pct"]
    cols += [c for c in metric_cols if c in df_results.columns]

    return df_results[cols].copy()
