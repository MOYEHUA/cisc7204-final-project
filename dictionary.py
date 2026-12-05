"""Data dictionary: field, source, unit, derivation and where it is used."""

from __future__ import annotations

import pandas as pd

FIELDS: list[dict] = [
    # ---- main: source columns -------------------------------------------------
    {
        "field": "hotel",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "category",
        "definition": "Hotel type exactly as published: 'City Hotel' or 'Resort Hotel'",
        "used_in": "RQ1, RQ2, RQ4",
        "notes": "Any other label is reported as unmapped and excluded from hotel comparisons.",
    },
    {
        "field": "is_canceled",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "0/1 flag",
        "definition": "1 when the booking was cancelled; this flag also counts no-shows",
        "used_in": "cross-check only",
        "notes": "Deliberately NOT used as the RQ1 cancellation numerator.",
    },
    {
        "field": "reservation_status",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "category",
        "definition": "Final state of the booking: Canceled, Check-Out or No-Show",
        "used_in": "RQ1, RQ2",
        "notes": "Defines the RQ1 denominator and the RQ2 Check-Out restriction.",
    },
    {
        "field": "lead_time",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "days",
        "definition": "Days between the booking date and the arrival date",
        "used_in": "RQ1, RQ4",
        "notes": "Must be a finite whole number >= 0; other values are audited and excluded.",
    },
    {
        "field": "arrival_date_year",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "year",
        "definition": "Arrival year (2015, 2016 or 2017 in this file)",
        "used_in": "RQ1 year filter, RQ2 scope, RQ4 year filter",
        "notes": "2015 and 2017 are incomplete years and never enter a 12-month comparison.",
    },
    {
        "field": "arrival_date_month",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "month name",
        "definition": "Arrival month as an English month name",
        "used_in": "RQ2",
        "notes": "Converted to 1-12; plotting and sorting always use the numeric order.",
    },
    {
        "field": "arrival_date_day_of_month",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "day",
        "definition": "Day of month of arrival",
        "used_in": "RQ2 (date validity)",
        "notes": "Used only to build a full arrival date.",
    },
    {
        "field": "arrival_date",
        "source": "derived",
        "role": "derived",
        "unit": "date",
        "definition": "arrival_date_year + arrival_date_month + arrival_date_day_of_month as a real calendar date",
        "used_in": "RQ2",
        "notes": "NaT when the three parts do not form a valid date.",
    },
    {
        "field": "stays_in_week_nights",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "nights",
        "definition": "Number of weekday nights booked",
        "used_in": "RQ2",
        "notes": "Must be a finite whole number >= 0.",
    },
    {
        "field": "stays_in_weekend_nights",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "nights",
        "definition": "Number of weekend nights booked",
        "used_in": "RQ2",
        "notes": "Must be a finite whole number >= 0.",
    },
    {
        "field": "total_nights",
        "source": "derived",
        "role": "derived",
        "unit": "nights",
        "definition": "stays_in_week_nights + stays_in_weekend_nights",
        "used_in": "RQ2",
        "notes": "Rows with 0 total nights are excluded from RQ2.",
    },
    {
        "field": "adr",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "EUR per night",
        "definition": "Average daily rate of the booking as published",
        "used_in": "RQ2",
        "notes": "Main rule adr > 0; sensitivity rule adr >= 0; negatives and infinities are excluded in both.",
    },
    {
        "field": "market_segment",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "category",
        "definition": "Market segment of the booking",
        "used_in": "RQ1 filter",
        "notes": "Rows with an empty label stay in the 'all segments' view.",
    },
    {
        "field": "distribution_channel",
        "source": "hotel_bookings.csv",
        "role": "source column",
        "unit": "category",
        "definition": "Booking distribution channel as published",
        "used_in": "RQ4",
        "notes": "Only Direct, TA/TO and Corporate are mapped; anything else is audited as unmapped.",
    },
    # ---- main: derived --------------------------------------------------------
    {
        "field": "hotel_known",
        "source": "derived",
        "role": "derived",
        "unit": "boolean",
        "definition": "hotel is one of the two recognised labels",
        "used_in": "RQ1, RQ2, RQ4",
        "notes": "",
    },
    {
        "field": "status_known",
        "source": "derived",
        "role": "derived",
        "unit": "boolean",
        "definition": "reservation_status is Canceled, Check-Out or No-Show",
        "used_in": "RQ1",
        "notes": "",
    },
    {
        "field": "lead_time_bucket",
        "source": "derived",
        "role": "derived",
        "unit": "days (interval)",
        "definition": "0-7, 8-30, 31-90, 91-180, >180",
        "used_in": "RQ1",
        "notes": "Both edges inclusive; 181 and above is the open bucket.",
    },
    {
        "field": "stay_bucket",
        "source": "derived",
        "role": "derived",
        "unit": "nights (interval)",
        "definition": "1, 2-3, 4-7, 8+",
        "used_in": "RQ2",
        "notes": "Both edges inclusive; 0 nights never reaches a bucket.",
    },
    {
        "field": "channel_unified",
        "source": "derived",
        "role": "derived",
        "unit": "category",
        "definition": "Direct / Travel agent / operator / Corporate after the fixed mapping",
        "used_in": "RQ4",
        "notes": "Empty when the published label is outside the fixed mapping.",
    },
    # ---- auxiliary: source columns -------------------------------------------
    {
        "field": "AverageLeadTime",
        "source": "HotelCustomersDataset.xlsx",
        "role": "source column",
        "unit": "days",
        "definition": "Average booking lead time over the profile's history",
        "used_in": "RQ4",
        "notes": "May be fractional; must be finite and >= 0. A 0 with booking activity is valid.",
    },
    {
        "field": "LodgingRevenue",
        "source": "HotelCustomersDataset.xlsx",
        "role": "source column",
        "unit": "EUR",
        "definition": "Total lodging revenue attributed to the profile",
        "used_in": "RQ3",
        "notes": "Must be finite and >= 0.",
    },
    {
        "field": "OtherRevenue",
        "source": "HotelCustomersDataset.xlsx",
        "role": "source column",
        "unit": "EUR",
        "definition": "Total non-lodging revenue attributed to the profile",
        "used_in": "RQ3",
        "notes": "Must be finite and >= 0.",
    },
    {
        "field": "BookingsCheckedIn",
        "source": "HotelCustomersDataset.xlsx",
        "role": "source column",
        "unit": "count",
        "definition": "Number of bookings the profile completed",
        "used_in": "RQ3, RQ4",
        "notes": "Must be a finite whole number >= 0.",
    },
    {
        "field": "BookingsCanceled",
        "source": "HotelCustomersDataset.xlsx",
        "role": "source column",
        "unit": "count",
        "definition": "Number of bookings the profile cancelled",
        "used_in": "RQ4 (activity check)",
        "notes": "Must be a finite whole number >= 0.",
    },
    {
        "field": "BookingsNoShowed",
        "source": "HotelCustomersDataset.xlsx",
        "role": "source column",
        "unit": "count",
        "definition": "Number of bookings the profile did not attend",
        "used_in": "RQ4 (activity check)",
        "notes": "Must be a finite whole number >= 0.",
    },
    {
        "field": "DaysSinceCreation",
        "source": "HotelCustomersDataset.xlsx",
        "role": "source column",
        "unit": "days",
        "definition": "Age of the customer profile in days",
        "used_in": "RQ3 strata",
        "notes": "Missing or negative values stay in the overall analysis but not in a stratum.",
    },
    {
        "field": "DistributionChannel",
        "source": "HotelCustomersDataset.xlsx",
        "role": "source column",
        "unit": "category",
        "definition": "Channel attached to the profile",
        "used_in": "RQ4",
        "notes": "Only Direct, Travel Agent/Operator and Corporate are mapped.",
    },
    {
        "field": "RoomNights",
        "source": "HotelCustomersDataset.xlsx",
        "role": "optional source column",
        "unit": "room-nights",
        "definition": "Cumulative room x nights over the profile's history",
        "used_in": "RQ3 supplement",
        "notes": "If the column is absent the supplement is skipped and said to be unavailable; it is not a single-stay length.",
    },
    # ---- auxiliary: derived ---------------------------------------------------
    {
        "field": "total_spending",
        "source": "derived",
        "role": "derived",
        "unit": "EUR",
        "definition": "LodgingRevenue + OtherRevenue",
        "used_in": "RQ3",
        "notes": "",
    },
    {
        "field": "spending_per_completed_booking",
        "source": "derived",
        "role": "derived",
        "unit": "EUR per completed booking",
        "definition": "total_spending / BookingsCheckedIn, computed per profile",
        "used_in": "RQ3",
        "notes": "Undefined when BookingsCheckedIn is 0 or total spending is 0; group summaries are medians of these per-profile values, never group total / group count.",
    },
    {
        "field": "non_lodging_share_pct",
        "source": "derived",
        "role": "derived",
        "unit": "%",
        "definition": "OtherRevenue / total_spending x 100, computed per profile",
        "used_in": "RQ3",
        "notes": "Undefined when total spending is 0.",
    },
    {
        "field": "stay_group",
        "source": "derived",
        "role": "derived",
        "unit": "category",
        "definition": "No completed stay (0), Once-stayed (1), Repeat-stayed (>=2) completed bookings",
        "used_in": "RQ3",
        "notes": "The 0 group is counted but carries no ratio.",
    },
    {
        "field": "history_bucket",
        "source": "derived",
        "role": "derived",
        "unit": "days (interval)",
        "definition": "0-365, 366-730, >730 days of DaysSinceCreation",
        "used_in": "RQ3",
        "notes": "Empty for missing, negative or otherwise unbucketable values.",
    },
    {
        "field": "data_scope",
        "source": "derived",
        "role": "output marker",
        "unit": "text",
        "definition": "'SAMPLE — NOT POPULATION RESULTS' or 'FULL DATA'",
        "used_in": "every output table",
        "notes": "Present in every CSV so a copied table keeps its scope.",
    },
    {
        "field": "small_n",
        "source": "derived",
        "role": "output flag",
        "unit": "boolean",
        "definition": "true when the group has fewer than 30 records",
        "used_in": "every grouped table",
        "notes": "Small groups are shown, never merged away or hidden.",
    },
]

COLUMNS = ["field", "source", "role", "unit", "definition", "used_in", "notes"]


def data_dictionary() -> pd.DataFrame:
    return pd.DataFrame(FIELDS, columns=COLUMNS)


def render_markdown(frame: pd.DataFrame, *, title: str, intro: str) -> str:
    lines = [f"# {title}", "", intro, ""]
    for source in ["hotel_bookings.csv", "HotelCustomersDataset.xlsx", "derived"]:
        subset = frame[frame["source"] == source]
        if subset.empty:
            continue
        heading = {
            "hotel_bookings.csv": "Main data — hotel_bookings.csv",
            "HotelCustomersDataset.xlsx": "Auxiliary data — HotelCustomersDataset.xlsx",
            "derived": "Derived fields and output markers",
        }[source]
        lines.append(f"## {heading}")
        lines.append("")
        lines.append("| Field | Role | Unit | Definition | Used in | Notes |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for _, row in subset.iterrows():
            cells = [
                f"`{row['field']}`",
                str(row["role"]),
                str(row["unit"]),
                str(row["definition"]),
                str(row["used_in"]),
                str(row["notes"]) if row["notes"] else "",
            ]
            lines.append("| " + " | ".join(cell.replace("|", "/") for cell in cells) + " |")
        lines.append("")
    return "\n".join(lines)
