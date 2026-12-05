"""Fixed specification constants: columns, labels, groups, units.

Everything that the requirements document fixes (bucket edges, category
labels, units, channel mapping) lives here so the CLI, the tests and the app
cannot drift apart.
"""

from __future__ import annotations

# --------------------------------------------------------------------------
# Main dataset: Hotel Booking Demand (hotel_bookings.csv)
# --------------------------------------------------------------------------

MAIN_FILE_NAME = "hotel_bookings.csv"

MAIN_REQUIRED_COLUMNS: tuple[str, ...] = (
    "hotel",
    "is_canceled",
    "reservation_status",
    "lead_time",
    "arrival_date_year",
    "arrival_date_month",
    "arrival_date_day_of_month",
    "stays_in_week_nights",
    "stays_in_weekend_nights",
    "adr",
    "market_segment",
    "distribution_channel",
)

# Numeric fields used by the analysis, with the strictness of their checks.
MAIN_NUMERIC_COLUMNS: tuple[str, ...] = (
    "is_canceled",
    "lead_time",
    "arrival_date_year",
    "arrival_date_day_of_month",
    "stays_in_week_nights",
    "stays_in_weekend_nights",
    "adr",
)
MAIN_INTEGER_COLUMNS: frozenset[str] = frozenset(
    {
        "is_canceled",
        "lead_time",
        "arrival_date_year",
        "arrival_date_day_of_month",
        "stays_in_week_nights",
        "stays_in_weekend_nights",
    }
)

HOTEL_CITY = "City Hotel"
HOTEL_RESORT = "Resort Hotel"
HOTEL_ORDER: tuple[str, ...] = (HOTEL_CITY, HOTEL_RESORT)
KNOWN_HOTELS: frozenset[str] = frozenset(HOTEL_ORDER)

STATUS_CANCELED = "Canceled"
STATUS_CHECK_OUT = "Check-Out"
STATUS_NO_SHOW = "No-Show"
STATUS_ORDER: tuple[str, ...] = (STATUS_CHECK_OUT, STATUS_CANCELED, STATUS_NO_SHOW)
KNOWN_STATUSES: frozenset[str] = frozenset(STATUS_ORDER)

# --------------------------------------------------------------------------
# Auxiliary dataset: A hotel's customers (HotelCustomersDataset.xlsx)
# --------------------------------------------------------------------------

AUX_FILE_NAME = "HotelCustomersDataset.xlsx"

AUX_REQUIRED_COLUMNS: tuple[str, ...] = (
    "AverageLeadTime",
    "LodgingRevenue",
    "OtherRevenue",
    "BookingsCheckedIn",
    "BookingsCanceled",
    "BookingsNoShowed",
    "DaysSinceCreation",
    "DistributionChannel",
)
AUX_OPTIONAL_COLUMNS: tuple[str, ...] = ("RoomNights",)

# Identifier columns are never loaded, audited or written: no identity linkage
# is part of this project and no profile-level detail is exported.
AUX_EXCLUDED_COLUMNS: tuple[str, ...] = ("NameHash", "DocIDHash")

AUX_NUMERIC_COLUMNS: tuple[str, ...] = (
    "AverageLeadTime",
    "LodgingRevenue",
    "OtherRevenue",
    "BookingsCheckedIn",
    "BookingsCanceled",
    "BookingsNoShowed",
    "DaysSinceCreation",
    "RoomNights",
)
AUX_INTEGER_COLUMNS: frozenset[str] = frozenset(
    {"BookingsCheckedIn", "BookingsCanceled", "BookingsNoShowed"}
)

# --------------------------------------------------------------------------
# Time and grouping rules
# --------------------------------------------------------------------------

MONTH_NAMES: dict[str, int] = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}
MONTH_LABELS: tuple[str, ...] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

RQ2_REQUIRED_YEAR = 2016
RQ1_ROBUSTNESS_YEAR = 2016

# (label, lower bound, upper bound or None for open ended), both inclusive.
LEAD_TIME_BUCKETS: tuple[tuple[str, int, int | None], ...] = (
    ("0-7", 0, 7),
    ("8-30", 8, 30),
    ("31-90", 31, 90),
    ("91-180", 91, 180),
    (">180", 181, None),
)
LEAD_TIME_LABELS: tuple[str, ...] = tuple(b[0] for b in LEAD_TIME_BUCKETS)

STAY_BUCKETS: tuple[tuple[str, int, int | None], ...] = (
    ("1", 1, 1),
    ("2-3", 2, 3),
    ("4-7", 4, 7),
    ("8+", 8, None),
)
STAY_LABELS: tuple[str, ...] = tuple(b[0] for b in STAY_BUCKETS)

HISTORY_BUCKETS: tuple[tuple[str, int, int | None], ...] = (
    ("0-365", 0, 365),
    ("366-730", 366, 730),
    (">730", 731, None),
)
HISTORY_LABELS: tuple[str, ...] = tuple(b[0] for b in HISTORY_BUCKETS)

STAY_GROUP_NO_STAY = "No completed stay"
STAY_GROUP_ONCE = "Once-stayed"
STAY_GROUP_REPEAT = "Repeat-stayed"
STAY_GROUP_ORDER: tuple[str, ...] = (STAY_GROUP_ONCE, STAY_GROUP_REPEAT)
ALL_STAY_GROUPS: tuple[str, ...] = (
    STAY_GROUP_NO_STAY,
    STAY_GROUP_ONCE,
    STAY_GROUP_REPEAT,
)

SMALL_N_THRESHOLD = 30

# --------------------------------------------------------------------------
# RQ4 channel unification
# --------------------------------------------------------------------------
# Only these exact labels (compared after trimming and case-folding) are
# mapped.  Anything else stays unmapped and is reported in the audit table;
# it is never guessed into a common channel.

CHANNEL_DIRECT = "Direct"
CHANNEL_AGENT = "Travel agent / operator"
CHANNEL_CORPORATE = "Corporate"
CHANNEL_ORDER: tuple[str, ...] = (CHANNEL_DIRECT, CHANNEL_AGENT, CHANNEL_CORPORATE)

CHANNEL_MAP_MAIN: dict[str, str] = {
    "direct": CHANNEL_DIRECT,
    "ta/to": CHANNEL_AGENT,
    "corporate": CHANNEL_CORPORATE,
}
CHANNEL_MAP_AUX: dict[str, str] = {
    "direct": CHANNEL_DIRECT,
    "travel agent/operator": CHANNEL_AGENT,
    "corporate": CHANNEL_CORPORATE,
}

# --------------------------------------------------------------------------
# Sampling rule for --mode sample
# --------------------------------------------------------------------------

SAMPLE_MAIN_WINDOWS: tuple[tuple[int, int], ...] = (
    (0, 750),
    (20000, 750),
    (40060, 750),
    (80000, 750),
)
SAMPLE_AUX_ROWS = 2000

DATA_SCOPE_SAMPLE = "SAMPLE — NOT POPULATION RESULTS"
DATA_SCOPE_FULL = "FULL DATA"

AUDIT_DIR_NAME = "audit"
TABLE_DIR_NAME = "tables"
FIGURE_DIR_NAME = "figures"
REPORT_DIR_NAME = "reports"

# --------------------------------------------------------------------------
# Units and definitions shown in tables, figures and the data dictionary
# --------------------------------------------------------------------------

UNIT_DAYS = "days"
UNIT_EUR = "EUR"
UNIT_EUR_PER_BOOKING = "EUR per completed booking"
UNIT_PERCENT = "%"
UNIT_COUNT = "bookings"

RATE_DEFINITION_CANCEL = (
    "cancel_rate_pct = canceled bookings / bookings with a recognised final "
    "status (Canceled + Check-Out + No-Show) x 100"
)
RATE_DEFINITION_NO_SHOW = (
    "no_show_rate_pct = No-Show bookings / the same denominator x 100"
)
ADR_DEFINITION = (
    "adr is the average daily rate of the booking in EUR as published in the "
    "source file; it is not cumulative spending, profit or occupancy"
)
QUARTILE_DEFINITION = (
    "q1/q3 are pandas Series.quantile(0.25) and quantile(0.75) with linear "
    "interpolation on the raw values"
)
SPENDING_DEFINITION = (
    "spending_per_completed_booking = (LodgingRevenue + OtherRevenue) / "
    "BookingsCheckedIn, computed per customer profile before any grouping"
)
NON_LODGING_DEFINITION = (
    "non_lodging_share_pct = OtherRevenue / (LodgingRevenue + OtherRevenue) x 100, "
    "computed per customer profile"
)
DIFF_PP_DEFINITION = "difference in percentage points, City Hotel minus Resort Hotel"
