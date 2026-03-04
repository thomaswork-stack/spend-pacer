"""
pacing.py — Core pacing calculations for spend-pacer.

This is the engine of the whole project. No external libraries needed —
it runs on plain Python 3.8+. Every other file (cli.py, pandas_pacing.py,
dashboard.html) is just a different interface on top of the math here.

HOW PACING WORKS (the short version):
    If your budget is $30,000 over 30 days, you should spend $1,000/day.
    After 12 days you "should" have spent $12,000 — that's the ideal spend.
    If you've only spent $10,000, you're underpacing by $2,000.
    To finish on budget, you now need to spend $20,000 over 18 days = $1,111/day.

That's all this module does — but precisely, with every useful metric surfaced.
"""

# dataclass lets us define the result as a clean object with named attributes
# instead of passing around plain dicts. field(init=False) means those attributes
# are computed internally in __post_init__, not passed in by the caller.
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# PacingResult — the single object that holds every calculated metric
# ---------------------------------------------------------------------------

@dataclass
class PacingResult:
    """
    Holds all pacing metrics for a single campaign.

    You get one of these back from calculate_pacing(). Access any metric
    as an attribute (e.g. result.required_daily_spend) or call .to_dict()
    to get a plain dictionary — useful for pandas or JSON output.

    The four fields below are the inputs. Everything else is derived
    automatically by __post_init__ when the object is created.
    """

    # ── INPUTS (passed in by the caller) ────────────────────────────────────
    total_budget: float      # The full budget allocated for the flight ($)
    days_in_period: int      # Total number of days in the campaign flight
    days_elapsed: int        # How many days have passed so far
    spend_to_date: float     # How much has actually been spent so far ($)

    # ── DERIVED FIELDS (computed automatically — do not pass these in) ───────
    # field(init=False) tells the dataclass machinery to skip these in __init__
    # and let __post_init__ set them instead.

    days_remaining: int = field(init=False)
    # How many days are left: days_in_period - days_elapsed

    daily_budget: float = field(init=False)
    # The even daily spend target: total_budget / days_in_period
    # This is what you'd set your daily cap to if pacing perfectly from day 1

    ideal_spend: float = field(init=False)
    # How much you *should* have spent by now at an even daily rate:
    #   daily_budget * days_elapsed
    # This is the baseline we compare actual spend against

    variance: float = field(init=False)
    # Dollar difference between actual and ideal: spend_to_date - ideal_spend
    # Positive = overpacing (spent too much), Negative = underpacing (spent too little)

    variance_pct: float = field(init=False)
    # Same as variance but as a percentage of ideal_spend
    # e.g. -12.5% means you've spent 12.5% less than you should have by now

    pacing_rate: float = field(init=False)
    # Actual spend as a percentage of ideal spend: (spend_to_date / ideal_spend) * 100
    # 100% = perfectly on pace | >100% = ahead | <100% = behind

    status: str = field(init=False)
    # Human-readable label based on pacing_rate:
    #   >= 105%  → "Overpacing"
    #   95–105%  → "On Pace"
    #   80–95%   → "Slightly Underpacing"
    #   < 80%    → "Underpacing"

    budget_remaining: float = field(init=False)
    # How much budget is left to spend: total_budget - spend_to_date

    required_daily_spend: float = field(init=False)
    # ★ THE MAIN OUTPUT: daily spend needed to finish exactly on budget
    #   budget_remaining / days_remaining
    # This is what you set your platform's daily budget cap to

    avg_daily_spend: float = field(init=False)
    # Your actual historical daily average: spend_to_date / days_elapsed
    # Used to project where you'll end up if nothing changes

    projected_final_spend: float = field(init=False)
    # Where you'll land at end of flight if you keep spending at avg_daily_spend:
    #   spend_to_date + (avg_daily_spend * days_remaining)

    projected_variance: float = field(init=False)
    # Projected over/under vs total budget: projected_final_spend - total_budget
    # Negative = will underspend, Positive = will overspend

    projected_variance_pct: float = field(init=False)
    # projected_variance as a percentage of total_budget

    def __post_init__(self):
        """
        Called automatically by Python after __init__ sets the four input fields.
        This is where all the derived metrics get calculated.
        The order matters — some metrics depend on ones calculated above them.
        """

        # How many days are left in the flight
        self.days_remaining = self.days_in_period - self.days_elapsed

        # Even daily budget if you split the total perfectly across all days
        self.daily_budget = self.total_budget / self.days_in_period

        # Where spend should be right now if everything were perfectly on pace
        self.ideal_spend = self.daily_budget * self.days_elapsed

        # How far off actual spend is from where it should be
        self.variance = self.spend_to_date - self.ideal_spend

        # Variance as a percentage — guard against division by zero on day 0
        self.variance_pct = (self.variance / self.ideal_spend * 100) if self.ideal_spend > 0 else 0.0

        # Pacing rate: 100% = perfect. Guard against division by zero on day 0.
        self.pacing_rate = (self.spend_to_date / self.ideal_spend * 100) if self.ideal_spend > 0 else 0.0

        # Simple subtraction: what's left in the wallet
        self.budget_remaining = self.total_budget - self.spend_to_date

        # The core output — spread remaining budget evenly over remaining days.
        # Returns 0 if the flight is already over (no days left to spend).
        self.required_daily_spend = (
            self.budget_remaining / self.days_remaining if self.days_remaining > 0 else 0.0
        )

        # Historical daily average — 0 if we're on day 0 (nothing spent yet)
        self.avg_daily_spend = (
            self.spend_to_date / self.days_elapsed if self.days_elapsed > 0 else 0.0
        )

        # Projection: current trajectory carried forward through end of flight
        self.projected_final_spend = self.spend_to_date + self.avg_daily_spend * self.days_remaining

        # How far the projection is from the total budget (positive = over, negative = under)
        self.projected_variance = self.projected_final_spend - self.total_budget

        # Same thing as a percentage of total budget
        self.projected_variance_pct = (self.projected_variance / self.total_budget) * 100

        # Assign a plain-English status label based on pacing rate thresholds.
        # These thresholds are somewhat conventional in media buying —
        # a small buffer (±5%) is considered "on pace" to account for platform
        # delivery variance and reporting delays.
        if self.pacing_rate >= 105:
            self.status = "Overpacing"
        elif self.pacing_rate >= 95:
            self.status = "On Pace"
        elif self.pacing_rate >= 80:
            self.status = "Slightly Underpacing"
        else:
            self.status = "Underpacing"

    def to_dict(self) -> dict:
        """
        Convert all metrics to a plain dictionary.

        Useful when you want to:
        - Build a pandas DataFrame from multiple results
        - Serialize to JSON
        - Pass results into another function that expects a dict

        Returns all fields — both the original inputs and all derived metrics.
        """
        return {
            # Inputs
            "total_budget":           self.total_budget,
            "days_in_period":         self.days_in_period,
            "days_elapsed":           self.days_elapsed,
            "spend_to_date":          self.spend_to_date,
            # Time
            "days_remaining":         self.days_remaining,
            # Spend targets
            "daily_budget":           self.daily_budget,
            "ideal_spend":            self.ideal_spend,
            "budget_remaining":       self.budget_remaining,
            "required_daily_spend":   self.required_daily_spend,
            # Pacing analysis
            "variance":               self.variance,
            "variance_pct":           self.variance_pct,
            "pacing_rate":            self.pacing_rate,
            "status":                 self.status,
            # Projections
            "avg_daily_spend":        self.avg_daily_spend,
            "projected_final_spend":  self.projected_final_spend,
            "projected_variance":     self.projected_variance,
            "projected_variance_pct": self.projected_variance_pct,
        }


# ---------------------------------------------------------------------------
# Public API — the one function you need to call
# ---------------------------------------------------------------------------

def calculate_pacing(
    total_budget: float,
    days_in_period: int,
    days_elapsed: int,
    spend_to_date: float,
) -> PacingResult:
    """
    Calculate all pacing metrics for a campaign and return a PacingResult.

    This is the main entry point for the module. Validates inputs first,
    then constructs a PacingResult which computes everything automatically.

    Args:
        total_budget (float):   Total campaign budget in dollars.
                                Example: 50000 for a $50k flight.

        days_in_period (int):   Total length of the campaign in days.
                                Example: 30 for a month-long flight.

        days_elapsed (int):     How many days have passed since the campaign started.
                                Must be between 0 (not started) and days_in_period (finished).
                                Example: 12 if you're on day 12 of 30.

        spend_to_date (float):  How much has been spent so far in dollars.
                                Pull this from your platform's reporting dashboard.
                                Example: 17500 if $17,500 has been spent.

    Returns:
        PacingResult: Object with all metrics as attributes. Key ones:
            .required_daily_spend  — set this as your daily budget cap
            .pacing_rate           — 100% = on pace, >100% = overpacing
            .status                — plain-English status label
            .projected_final_spend — where you'll land if pace continues

    Raises:
        ValueError: If any input is invalid (e.g. negative budget, days_elapsed
                    greater than days_in_period, etc.)

    Example:
        from pacing import calculate_pacing

        result = calculate_pacing(
            total_budget=50_000,
            days_in_period=30,
            days_elapsed=12,
            spend_to_date=17_500,
        )
        print(f"Set daily budget to: ${result.required_daily_spend:,.2f}")
        print(f"Status: {result.status}")
    """

    # Validate all inputs before doing any math.
    # Better to raise a clear error here than get a confusing ZeroDivisionError
    # or a nonsensical result buried in the output.

    if days_in_period <= 0:
        raise ValueError("days_in_period must be greater than 0.")

    if not (0 <= days_elapsed <= days_in_period):
        raise ValueError(
            f"days_elapsed ({days_elapsed}) must be between 0 and "
            f"days_in_period ({days_in_period})."
        )

    if total_budget <= 0:
        raise ValueError("total_budget must be greater than 0.")

    if spend_to_date < 0:
        raise ValueError("spend_to_date cannot be negative.")

    # All good — construct and return the result object.
    # __post_init__ handles all the calculations automatically.
    return PacingResult(
        total_budget=total_budget,
        days_in_period=days_in_period,
        days_elapsed=days_elapsed,
        spend_to_date=spend_to_date,
    )
