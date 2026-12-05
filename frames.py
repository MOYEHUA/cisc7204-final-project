"""Turn raw text tables into typed analysis frames.

Derived columns are defined once, here:

* ``arrival_date`` is built from year, month name and day of month in real
  calendar order (never alphabetical order of month names).
* ``total_nights`` is week nights plus weekend nights.
* ``stay_group``, ``lead_time_bucket`` and ``history_bucket`` follow the fixed
  edges from :mod:`hotel_analysis.schema`.
* ``spending_per_completed_booking`` and ``non_lodging_share_pct`` are computed
  per customer profile before any grouping.

Nothing is imputed and no invalid value is repaired; invalid rows simply fail
the eligibility rules of the research questions that need that field.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import schema
from .coercion import NumericAudit, as_text, coerce_numeric, safe_divide


def _bucketise(values: pd.Series, buckets, labels) -> pd.Series:
    """Assign fixed inclusive buckets; values outside every bucket stay NA.

    Only finite whole numbers are bucketed.  A fractional day count, a negative
    value or an infinity never lands in a bucket by accident: it stays empty
    and is reported by the eligibility rules instead.
    """

    result = pd.Series(pd.NA, index=values.index, dtype="object")
    numeric = pd.to_numeric(values, errors="coerce")
    usable = numeric.notna() & np.isfinite(numeric) & (np.mod(numeric, 1) == 0)
    for (label, low, high) in buckets:
        if high is None:
            mask = usable & (numeric >= low)
        else:
            mask = usable & (numeric >= low) & (numeric <= high)
        result = result.mask(mask, label)
    return result


def lead_time_bucket(values: pd.Series) -> pd.Series:
    return _bucketise(values, schema.LEAD_TIME_BUCKETS, schema.LEAD_TIME_LABELS)


def stay_bucket(values: pd.Series) -> pd.Series:
    return _bucketise(values, schema.STAY_BUCKETS, schema.STAY_LABELS)


def history_bucket(values: pd.Series) -> pd.Series:
    return _bucketise(values, schema.HISTORY_BUCKETS, schema.HISTORY_LABELS)


def map_channel(values: pd.Series, mapping: dict[str, str]) -> tuple[pd.Series, dict]:
    """Map only the exact documented labels; return the unmapped inventory."""

    text = as_text(values)
    keys = text.str.casefold()
    mapped = keys.map(mapping)
    unmapped = text.notna() & mapped.isna()
    inventory: dict[str, int] = {}
    if unmapped.any():
        counts = text[unmapped].value_counts(dropna=True)
        inventory = {str(key): int(value) for key, value in counts.items()}
    return mapped, inventory


# --------------------------------------------------------------------------
# Main data
# --------------------------------------------------------------------------


@dataclass
class PreparedMain:
    frame: pd.DataFrame
    numeric_audits: dict[str, NumericAudit] = field(default_factory=dict)
    unmapped_months: dict[str, int] = field(default_factory=dict)
    unmapped_hotels: dict[str, int] = field(default_factory=dict)
    unmapped_statuses: dict[str, int] = field(default_factory=dict)
    unmapped_channels: dict[str, int] = field(default_factory=dict)
    raw_rows: int = 0


def prepare_main(raw: pd.DataFrame) -> PreparedMain:
    """Build the typed analysis frame for the booking-level data."""

    frame = pd.DataFrame(index=raw.index)
    audits: dict[str, NumericAudit] = {}

    for column in schema.MAIN_NUMERIC_COLUMNS:
        numeric, audit = coerce_numeric(
            raw[column],
            column=column,
            integer_like=column in schema.MAIN_INTEGER_COLUMNS,
        )
        audits[column] = audit
        frame[f"{column}_num"] = numeric

    hotel = as_text(raw["hotel"])
    frame["hotel"] = hotel
    frame["hotel_known"] = hotel.isin(schema.KNOWN_HOTELS)
    unmapped_hotels = {
        str(k): int(v) for k, v in hotel[~frame["hotel_known"] & hotel.notna()].value_counts().items()
    }

    status = as_text(raw["reservation_status"])
    frame["reservation_status"] = status
    frame["status_known"] = status.isin(schema.KNOWN_STATUSES)
    unmapped_statuses = {
        str(k): int(v)
        for k, v in status[~frame["status_known"] & status.notna()].value_counts().items()
    }

    month = as_text(raw["arrival_date_month"])
    month_number = month.str.casefold().map(schema.MONTH_NAMES)
    frame["arr_month_num"] = month_number.astype("float64")
    unmapped_months = {
        str(k): int(v)
        for k, v in month[month_number.isna() & month.notna()].value_counts().items()
    }

    year = frame["arrival_date_year_num"]
    day = frame["arrival_date_day_of_month_num"]
    valid_parts = (
        year.notna()
        & np.isfinite(year)
        & (np.mod(year, 1) == 0)
        & day.notna()
        & np.isfinite(day)
        & (np.mod(day, 1) == 0)
        & frame["arr_month_num"].notna()
    )
    arrival = pd.Series(pd.NaT, index=frame.index, dtype="datetime64[ns]")
    if valid_parts.any():
        arrival = pd.to_datetime(
            {
                "year": year[valid_parts].astype("int64"),
                "month": frame.loc[valid_parts, "arr_month_num"].astype("int64"),
                "day": day[valid_parts].astype("int64"),
            },
            errors="coerce",
        ).reindex(frame.index)
    frame["arrival_date"] = arrival
    frame["arrival_month_name"] = frame["arr_month_num"].map(
        lambda value: schema.MONTH_LABELS[int(value) - 1] if pd.notna(value) else pd.NA
    )

    week = frame["stays_in_week_nights_num"]
    weekend = frame["stays_in_weekend_nights_num"]
    frame["total_nights"] = week + weekend

    segment = as_text(raw["market_segment"])
    frame["market_segment"] = segment
    frame["market_segment_missing"] = segment.isna()

    channel, unmapped_channels = map_channel(
        raw["distribution_channel"], schema.CHANNEL_MAP_MAIN
    )
    frame["channel_raw"] = as_text(raw["distribution_channel"])
    frame["channel_unified"] = channel

    return PreparedMain(
        frame=frame,
        numeric_audits=audits,
        unmapped_months=unmapped_months,
        unmapped_hotels=unmapped_hotels,
        unmapped_statuses=unmapped_statuses,
        unmapped_channels=unmapped_channels,
        raw_rows=int(len(raw)),
    )


# --------------------------------------------------------------------------
# Auxiliary data
# --------------------------------------------------------------------------


@dataclass
class PreparedAux:
    frame: pd.DataFrame
    numeric_audits: dict[str, NumericAudit] = field(default_factory=dict)
    unmapped_channels: dict[str, int] = field(default_factory=dict)
    raw_rows: int = 0
    has_room_nights: bool = False


def prepare_aux(raw: pd.DataFrame) -> PreparedAux:
    """Build the typed analysis frame for the customer-history data."""

    frame = pd.DataFrame(index=raw.index)
    audits: dict[str, NumericAudit] = {}

    numeric_columns = list(schema.AUX_NUMERIC_COLUMNS)
    has_room_nights = "RoomNights" in raw.columns
    if not has_room_nights:
        numeric_columns = [c for c in numeric_columns if c != "RoomNights"]

    for column in numeric_columns:
        numeric, audit = coerce_numeric(
            raw[column],
            column=column,
            integer_like=column in schema.AUX_INTEGER_COLUMNS,
        )
        audits[column] = audit
        frame[f"{column}_num"] = numeric

    channel, unmapped_channels = map_channel(
        raw["DistributionChannel"], schema.CHANNEL_MAP_AUX
    )
    frame["channel_raw"] = as_text(raw["DistributionChannel"])
    frame["channel_unified"] = channel

    lodging = frame["LodgingRevenue_num"]
    other = frame["OtherRevenue_num"]
    checked_in = frame["BookingsCheckedIn_num"]
    frame["total_spending"] = lodging + other
    frame["spending_per_completed_booking"] = safe_divide(frame["total_spending"], checked_in)
    frame["non_lodging_share_pct"] = safe_divide(other * 100.0, frame["total_spending"])

    frame["stay_group"] = pd.Series(pd.NA, index=frame.index, dtype="object")
    ratio_ready = checked_in.notna() & (checked_in > 0) & np.isfinite(checked_in)
    frame.loc[ratio_ready & (checked_in == 1), "stay_group"] = schema.STAY_GROUP_ONCE
    frame.loc[ratio_ready & (checked_in >= 2), "stay_group"] = schema.STAY_GROUP_REPEAT
    frame.loc[checked_in.notna() & (checked_in == 0), "stay_group"] = schema.STAY_GROUP_NO_STAY

    frame["history_bucket"] = history_bucket(frame["DaysSinceCreation_num"])

    return PreparedAux(
        frame=frame,
        numeric_audits=audits,
        unmapped_channels=unmapped_channels,
        raw_rows=int(len(raw)),
        has_room_nights=has_room_nights,
    )
