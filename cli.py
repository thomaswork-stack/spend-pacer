#!/usr/bin/env python3
"""
cli.py — Command-line interface for spend-pacer.

This file is what you actually run. It handles two modes:

  1. INTERACTIVE MODE (no flags) — prompts you for each input one at a time.
     Good for day-to-day use when you're sitting at your terminal.

     $ python cli.py

  2. FLAG MODE — pass all four values as command-line flags.
     Good for scripting, automation, or if you just want to skip the prompts.

     $ python cli.py --budget 50000 --days 30 --elapsed 12 --spent 17500

OUTPUT:
    Plain text by default. If you install the `rich` library, the output
    gets colored formatting and a nicer layout automatically — no code changes
    needed, it detects it on its own.

    $ pip install rich
"""

import argparse  # standard library — parses command-line flags like --budget
import sys       # standard library — used to exit with an error code on bad input

# Import our calculation engine from pacing.py (must be in the same folder)
from pacing import calculate_pacing, PacingResult


# ---------------------------------------------------------------------------
# Optional: rich library for pretty terminal output
#
# We wrap the import in a try/except so the script still works even if
# rich isn't installed. RICH = True means we have it, RICH = False means
# we fall back to the plain text version below.
# ---------------------------------------------------------------------------
try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text
    from rich import box
    RICH = True
    console = Console()  # rich's main output object — used instead of print()
except ImportError:
    RICH = False          # rich not installed, plain_report() will be used instead


# ---------------------------------------------------------------------------
# PLAIN TEXT REPORT
# Runs when rich is not installed. Uses only Python built-ins.
# ---------------------------------------------------------------------------

def plain_report(r: PacingResult) -> None:
    """
    Print a formatted pacing report using only standard Python print statements.

    Args:
        r: A PacingResult object returned by calculate_pacing()
    """
    sep = "─" * 50  # section divider line

    # Helper: format a dollar amount with a +/- sign prefix
    # e.g. -2500 → "-$2,500.00" | 1200 → "+$1,200.00"
    sign = lambda n: ("+" if n >= 0 else "") + f"${n:,.2f}"

    print(f"\n{'═' * 50}")
    print(f"  📊  AD SPEND PACING REPORT")
    print(f"{'═' * 50}")

    # ── Section 1: What the user entered ────────────────────────────────────
    print(f"\n  INPUTS")
    print(sep)
    print(f"  {'Total Budget:':<26} ${r.total_budget:>14,.2f}")
    print(f"  {'Days in Period:':<26} {r.days_in_period:>14}")
    print(f"  {'Days Elapsed:':<26} {r.days_elapsed:>14}")
    print(f"  {'Days Remaining:':<26} {r.days_remaining:>14}")

    # ── Section 2: Where the money stands ───────────────────────────────────
    print(f"\n  SPEND SUMMARY")
    print(sep)
    print(f"  {'Spend to Date:':<26} ${r.spend_to_date:>14,.2f}")
    print(f"  {'Ideal Spend:':<26} ${r.ideal_spend:>14,.2f}")   # what you should have spent
    print(f"  {'Budget Remaining:':<26} ${r.budget_remaining:>14,.2f}")

    # ── Section 3: The pacing diagnosis ─────────────────────────────────────
    print(f"\n  PACING ANALYSIS")
    print(sep)
    print(f"  {'Status:':<26} {r.status}")
    print(f"  {'Pacing Rate:':<26} {r.pacing_rate:>13.1f}%")
    # Variance: how many dollars over/under ideal right now
    print(f"  {'Variance ($ vs ideal):':<26} {sign(r.variance):>15}")
    print(f"  {'Variance (% vs ideal):':<26} {('+' if r.variance_pct >= 0 else '')}{r.variance_pct:>13.1f}%")

    # ── Section 4: What to do about it ──────────────────────────────────────
    print(f"\n  PROJECTIONS")
    print(sep)
    # Daily budget = ideal even split (what you'd set on day 1)
    print(f"  {'Daily Budget (even):':<26} ${r.daily_budget:>14,.2f}")
    # Avg daily spend = what you've actually been spending each day
    print(f"  {'Avg Daily Spend:':<26} ${r.avg_daily_spend:>14,.2f}")
    # ★ The number you actually need — set your platform daily cap to this
    print(f"  {'★ Required Daily Spend:':<26} ${r.required_daily_spend:>14,.2f}")
    # Projection: where will you end up if you keep the current pace?
    print(f"  {'Projected Final Spend:':<26} ${r.projected_final_spend:>14,.2f}")
    print(f"  {'Projected vs Budget:':<26} {sign(r.projected_variance):>15} ({('+' if r.projected_variance_pct >= 0 else '')}{r.projected_variance_pct:.1f}%)")
    print(f"\n{'═' * 50}\n")


# ---------------------------------------------------------------------------
# RICH REPORT
# Runs when the `rich` library is installed. Same data, nicer formatting.
# ---------------------------------------------------------------------------

def rich_report(r: PacingResult) -> None:
    """
    Print a formatted pacing report using the `rich` library for colors and layout.

    Args:
        r: A PacingResult object returned by calculate_pacing()
    """

    # Map each status label to a rich color name
    status_colors = {
        "On Pace":             "green",
        "Overpacing":          "red",
        "Slightly Underpacing":"yellow",
        "Underpacing":         "red",
    }
    color = status_colors.get(r.status, "white")

    # Build the top "hero" panel — the most important numbers up front
    hero = Text()
    hero.append("Required Daily Spend\n", style="dim")
    hero.append(f"  ${r.required_daily_spend:,.2f}\n", style="bold cyan")
    hero.append(f"\n  Status: ", style="dim")
    hero.append(r.status, style=f"bold {color}")
    hero.append(f"   Pacing Rate: ", style="dim")
    hero.append(f"{r.pacing_rate:.1f}%", style=f"bold {color}")
    console.print(Panel(hero, title="[bold]📊 Spend Pacer[/bold]", border_style="blue"))

    # Build the detailed metrics table below the hero panel
    table = Table(box=box.SIMPLE_HEAVY, show_header=True, header_style="bold dim")
    table.add_column("Metric", style="dim", width=26)
    table.add_column("Value", justify="right", style="bold")

    # Helper lambdas for formatting numbers with sign prefixes
    sign    = lambda n: ("+" if n >= 0 else "") + f"${n:,.2f}"
    signpct = lambda n: ("+" if n >= 0 else "") + f"{n:.1f}%"

    # Color variance red if overspending vs ideal, yellow if underspending
    var_style  = "red"    if r.variance > 0           else "yellow"
    proj_style = "red"    if r.projected_variance > 0 else "yellow"

    # Inputs section
    table.add_row("Total Budget",             f"[white]${r.total_budget:,.2f}[/white]")
    table.add_row("Days in Period",           f"[white]{r.days_in_period}[/white]")
    table.add_row("Days Elapsed",             f"[white]{r.days_elapsed}[/white]")
    table.add_row("Days Remaining",           f"[white]{r.days_remaining}[/white]")
    table.add_row("", "")  # blank spacer row

    # Spend summary section
    table.add_row("Spend to Date",            f"[white]${r.spend_to_date:,.2f}[/white]")
    table.add_row("Ideal Spend",              f"[white]${r.ideal_spend:,.2f}[/white]")
    table.add_row("Budget Remaining",         f"[white]${r.budget_remaining:,.2f}[/white]")
    table.add_row("Variance ($ vs ideal)",    f"[{var_style}]{sign(r.variance)}[/{var_style}]")
    table.add_row("Variance (% vs ideal)",    f"[{var_style}]{signpct(r.variance_pct)}[/{var_style}]")
    table.add_row("", "")  # blank spacer row

    # Projections section
    table.add_row("Daily Budget (even split)",f"[white]${r.daily_budget:,.2f}[/white]")
    table.add_row("Avg Daily Spend (actual)", f"[white]${r.avg_daily_spend:,.2f}[/white]")
    # The star metric — highlighted in cyan so it stands out
    table.add_row("★ Required Daily Spend",   f"[bold cyan]${r.required_daily_spend:,.2f}[/bold cyan]")
    table.add_row("Projected Final Spend",    f"[white]${r.projected_final_spend:,.2f}[/white]")
    table.add_row("Projected vs Budget",      f"[{proj_style}]{sign(r.projected_variance)} ({signpct(r.projected_variance_pct)})[/{proj_style}]")

    console.print(table)


# ---------------------------------------------------------------------------
# INPUT HELPERS
# These handle the interactive prompts and keep looping until valid input
# ---------------------------------------------------------------------------

def prompt_float(label: str, min_val: float = 0) -> float:
    """
    Prompt the user for a dollar amount and keep asking until they enter
    a valid positive number. Strips commas so "$50,000" works fine.

    Args:
        label:   The prompt text shown to the user (e.g. "Total Budget")
        min_val: Minimum acceptable value (default 0)

    Returns:
        A validated float value
    """
    while True:
        try:
            # Strip commas in case user types "50,000" — float() can't handle those
            val = float(input(f"  {label}: $").replace(",", "").strip())
            if val < min_val:
                print(f"    ⚠  Must be ≥ {min_val}. Try again.")
                continue
            return val
        except ValueError:
            # User typed something that can't be converted to a number
            print("    ⚠  Please enter a valid number.")


def prompt_int(label: str, min_val: int = 0, max_val: int = None) -> int:
    """
    Prompt the user for a whole number (days) and keep asking until valid.

    Args:
        label:   The prompt text shown to the user
        min_val: Minimum acceptable value (default 0)
        max_val: Maximum acceptable value (optional — used to cap days_elapsed
                 at days_in_period so you can't enter more elapsed days than exist)

    Returns:
        A validated integer value
    """
    while True:
        try:
            val = int(input(f"  {label}: ").strip())
            if val < min_val:
                print(f"    ⚠  Must be ≥ {min_val}. Try again.")
                continue
            if max_val is not None and val > max_val:
                print(f"    ⚠  Must be ≤ {max_val}. Try again.")
                continue
            return val
        except ValueError:
            # User typed a decimal or non-numeric string
            print("    ⚠  Please enter a whole number.")


def interactive_mode():
    """
    Walk the user through entering all four required inputs one at a time.
    Returns them as a tuple ready to pass into calculate_pacing().

    Returns:
        tuple: (budget, days, elapsed, spent)
    """
    print("\n  ┌─────────────────────────────┐")
    print("  │   Ad Spend Pacer — Inputs   │")
    print("  └─────────────────────────────┘\n")

    budget  = prompt_float("Total Budget")
    days    = prompt_int("Days in Period", min_val=1)
    # Pass days as max_val so the user can't enter more elapsed days than the flight length
    elapsed = prompt_int(f"Days Elapsed (0–{days})", min_val=0, max_val=days)
    spent   = prompt_float("Spend to Date")

    return budget, days, elapsed, spent


# ---------------------------------------------------------------------------
# MAIN — entry point when you run `python cli.py`
# ---------------------------------------------------------------------------

def main():
    """
    Parse command-line flags if provided, otherwise run in interactive mode.
    Then calculate pacing and print the report.
    """

    # Set up the argument parser — this handles --budget, --days, etc.
    # argparse is part of Python's standard library, no install needed.
    parser = argparse.ArgumentParser(
        description="Spend Pacer — calculate the daily spend needed to hit your campaign budget.",
        epilog="Run without flags for interactive mode."
    )
    parser.add_argument("--budget",  type=float, help="Total campaign budget in dollars")
    parser.add_argument("--days",    type=int,   help="Total days in the campaign flight")
    parser.add_argument("--elapsed", type=int,   help="Number of days elapsed so far")
    parser.add_argument("--spent",   type=float, help="Total spend to date in dollars")
    args = parser.parse_args()

    # Check whether all four flags were provided
    all_provided = all(v is not None for v in [args.budget, args.days, args.elapsed, args.spent])

    if all_provided:
        # Flag mode: use values from command line directly
        budget, days, elapsed, spent = args.budget, args.days, args.elapsed, args.spent
    else:
        # If *some* but not all flags were given, that's ambiguous — tell the user
        if any(v is not None for v in [args.budget, args.days, args.elapsed, args.spent]):
            print("\n  ⚠  Please provide all four flags together, or none (for interactive mode).\n")
            parser.print_help()
            sys.exit(1)
        # No flags at all — run interactive prompts
        budget, days, elapsed, spent = interactive_mode()

    # Run the calculation — this can raise ValueError if inputs are invalid
    try:
        result = calculate_pacing(budget, days, elapsed, spent)
    except ValueError as e:
        print(f"\n  ❌  Invalid input: {e}\n")
        sys.exit(1)  # exit with code 1 signals an error to the shell

    # Print the report — rich version if available, plain text otherwise
    if RICH:
        rich_report(result)
    else:
        plain_report(result)


# This block only runs when the file is executed directly (python cli.py),
# NOT when it's imported as a module. Standard Python convention.
if __name__ == "__main__":
    main()
