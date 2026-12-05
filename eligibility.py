"""Eligibility rules per research question.

Each rule set returns one boolean column per exclusion reason plus the final
valid mask.  Reasons may overlap on the same row; the number of uniquely
excluded rows is therefore ``candidate_rows - valid_rows`` and is never the
sum of the reason counts.

Scope filters (the filters a user can change) are separate from eligibility:
a row is a *candidate* when it passes the scope filters, and *valid* when it
also passes every eligibility rule.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import schema
from .coercion import is_valid_count

REASON_LABELS: dict[str, str] = {
    "unknown_hotel": "hotel label is not one of the two recognised hotels",
    "unknown_status": "reservation_status is not Canceled / Check-Out / No-Show",
    "lead_time_missing": "lead_time is empty or cannot be parsed",
    "lead_time_infinite": "lead_time is infinite",
    "lead_time_negative": "lead_time is negative",
    "lead_time_non_integer": "lead_time is not a whole number of days",
    "not_2016": "arrival year is not 2016 (RQ2 is fixed to 2016)",
    "status_not_check_out": "reservation_status is not Check-Out",
    "arrival_date_invalid": "arrival date cannot be built from year/month/day",
    "week_nights_invalid": "stays_in_week_nights is not a valid night count",
    "weekend_nights_invalid": "stays_in_weekend_nights is not a valid night count",
    "total_nights_zero": "total nights is 0, so there is no stay to price",
    "adr_missing": "adr is empty or cannot be parsed",
    "adr_infinite": "adr is infinite",
    "adr_negative": "adr is negative",
    "adr_zero": "adr is 0 and the main definition requires a positive rate",
    "checked_in_missing": "BookingsCheckedIn is empty or cannot be parsed",
    "checked_in_infinite": "BookingsCheckedIn is infinite",
    "checked_in_negative": "BookingsCheckedIn is negative",
    "checked_in_non_integer": "BookingsCheckedIn is not a whole number",
    "lodging_missing": "LodgingRevenue is empty or cannot be parsed",
    "lodging_infinite": "LodgingRevenue is infinite",
    "lodging_negative": "LodgingRevenue is negative",
    "other_missing": "OtherRevenue is empty or cannot be parsed",
    "other_infinite": "OtherRevenue is infinite",
    "other_negative": "OtherRevenue is negative",
    "average_lead_time_missing": "AverageLeadTime is empty or cannot be parsed",
    "average_lead_time_infinite": "AverageLeadTime is infinite",
    "average_lead_time_negative": "AverageLeadTime is negative",
    "bookings_canceled_invalid": "BookingsCanceled is not a valid count",
    "bookings_no_showed_invalid": "BookingsNoShowed is not a valid count",
    "no_booking_activity": "all three booking counts are 0, so there is no activity",
    "channel_unmapped": "channel label is outside the fixed common-channel mapping",
    "zero_completed_bookings": "profile completed 0 bookings, so no per-booking ratio exists",
    "no_positive_total_spending": "total spending is not positive, so no ratio exists",
}


@dataclass(frozen=True)
class EligibilityResult:
    reasons: pd.DataFrame
    valid: pd.Series

    @property
    def reason_hits(self) -> pd.Series:
        """Rows hitting each reason, counted independently (may overlap)."""

        return self.reasons.sum(axis=0).astype("int64")


def _build(reasons: pd.DataFrame) -> EligibilityResult:
    reasons = reasons.fillna(False).astype(bool)
    valid = ~reasons.any(axis=1) if len(reasons.columns) else pd.Series(True, index=reasons.index)
    return EligibilityResult(reasons=reasons, valid=valid)


def _equals(values: pd.Series, target) -> pd.Series:
    """Exact equality that treats a missing label as "not equal".

    A plain ``values != target`` returns a missing boolean for missing labels,
    which a later ``fillna(False)`` would silently turn into "matches".  All
    label comparisons therefore go through this helper, so an unknown label is
    always a failed condition rather than a passed one.
    """

    compared = values.eq(target)
    return compared.fillna(False).astype(bool)


# --------------------------------------------------------------------------
# Scope filters (user-changeable)
# --------------------------------------------------------------------------


def scope_mask_main(
    prepared,
    *,
    hotel: str | None = None,
    year: int | None = None,
    market_segment: str | None = None,
) -> pd.Series:
    """Dimension filters applied before eligibility.

    ``market_segment=None`` means "all segments" and keeps rows whose original
    label is empty.  A concrete label filters on that exact label; a row with a
    missing label never matches a concrete value, and the returned mask is
    always a real boolean series (never unknown/NA).
    """

    frame = prepared.frame
    mask = pd.Series(True, index=frame.index, dtype="bool")
    if hotel is not None:
        mask &= _equals(frame["hotel"], hotel)
    if year is not None:
        # A row without a usable arrival year can never equal a calendar year,
        # so an explicit year filter also enforces a valid arrival year.
        mask &= _equals(frame["arrival_date_year_num"], year)
    if market_segment is not None:
        mask &= _equals(frame["market_segment"], market_segment)
    return mask.fillna(False).astype(bool)


def market_segment_options(prepared) -> list[str]:
    """Labels offered by the interface; "All segments" is added by the caller."""

    values = prepared.frame["market_segment"].dropna().unique().tolist()
    return sorted(str(value) for value in values)


# --------------------------------------------------------------------------
# RQ1 — lead time and cancellation proportion
# --------------------------------------------------------------------------


def rq1_eligibility(main) -> EligibilityResult:
    frame = main.frame
    lead = frame["lead_time_num"]
    finite = np.isfinite(lead)

    reasons = pd.DataFrame(index=frame.index)
    reasons["unknown_hotel"] = ~frame["hotel_known"]
    reasons["unknown_status"] = ~frame["status_known"]
    reasons["lead_time_missing"] = lead.isna()
    reasons["lead_time_infinite"] = lead.notna() & ~finite
    reasons["lead_time_negative"] = finite & (lead < 0)
    reasons["lead_time_non_integer"] = finite & (np.mod(lead, 1) != 0)
    return _build(reasons)


# --------------------------------------------------------------------------
# RQ2 — month, length of stay and ADR
# --------------------------------------------------------------------------


def rq2_eligibility(main, *, adr_rule: str = "positive") -> EligibilityResult:
    """``adr_rule`` is ``positive`` (main) or ``non_negative`` (sensitivity)."""

    if adr_rule not in {"positive", "non_negative"}:
        raise ValueError(f"Unsupported adr_rule: {adr_rule!r}")

    frame = main.frame
    week = frame["stays_in_week_nights_num"]
    weekend = frame["stays_in_weekend_nights_num"]
    week_ok = is_valid_count(week)
    weekend_ok = is_valid_count(weekend)
    adr = frame["adr_num"]
    adr_finite = adr.notna() & np.isfinite(adr)

    reasons = pd.DataFrame(index=frame.index)
    reasons["not_2016"] = ~(frame["arrival_date_year_num"] == schema.RQ2_REQUIRED_YEAR)
    reasons["unknown_hotel"] = ~frame["hotel_known"]
    reasons["status_not_check_out"] = ~_equals(frame["reservation_status"], schema.STATUS_CHECK_OUT)
    reasons["arrival_date_invalid"] = frame["arrival_date"].isna()
    reasons["week_nights_invalid"] = ~week_ok
    reasons["weekend_nights_invalid"] = ~weekend_ok
    reasons["total_nights_zero"] = week_ok & weekend_ok & (frame["total_nights"] <= 0)
    reasons["adr_missing"] = adr.isna()
    reasons["adr_infinite"] = adr.notna() & ~adr_finite
    reasons["adr_negative"] = adr_finite & (adr < 0)
    if adr_rule == "positive":
        reasons["adr_zero"] = adr_finite & (adr == 0)
    return _build(reasons)


# --------------------------------------------------------------------------
# RQ3 — customer spending structure (auxiliary data)
# --------------------------------------------------------------------------


def rq3_eligibility(aux) -> EligibilityResult:
    frame = aux.frame
    checked_in = frame["BookingsCheckedIn_num"]
    lodging = frame["LodgingRevenue_num"]
    other = frame["OtherRevenue_num"]

    checked_in_finite = checked_in.notna() & np.isfinite(checked_in)
    lodging_finite = lodging.notna() & np.isfinite(lodging)
    other_finite = other.notna() & np.isfinite(other)

    reasons = pd.DataFrame(index=frame.index)
    reasons["checked_in_missing"] = checked_in.isna()
    reasons["checked_in_infinite"] = checked_in.notna() & ~checked_in_finite
    reasons["checked_in_negative"] = checked_in_finite & (checked_in < 0)
    reasons["checked_in_non_integer"] = checked_in_finite & (np.mod(checked_in, 1) != 0)
    reasons["lodging_missing"] = lodging.isna()
    reasons["lodging_infinite"] = lodging.notna() & ~lodging_finite
    reasons["lodging_negative"] = lodging_finite & (lodging < 0)
    reasons["other_missing"] = other.isna()
    reasons["other_infinite"] = other.notna() & ~other_finite
    reasons["other_negative"] = other_finite & (other < 0)
    return _build(reasons)


def rq3_ratio_mask(aux, valid: pd.Series) -> pd.Series:
    """Rows that can carry a spending ratio: eligible plus >0 and >0 money."""

    frame = aux.frame
    return valid & (frame["BookingsCheckedIn_num"] > 0) & (frame["total_spending"] > 0)


def rq3_ratio_eligibility(aux, base_valid: pd.Series) -> EligibilityResult:
    """Second RQ3 layer: which base-eligible profiles can carry a ratio.

    RQ3 has two nested populations and they must not be confused:

    * the base layer — profiles whose counts and revenues are usable;
    * the ratio layer — base-eligible profiles that also completed at least one
      booking and spent a positive amount, which is what the spending medians
      actually describe.

    A profile without a usable history length stays in the ratio layer; only
    the history strata drop it.
    """

    frame = aux.frame
    base_valid = base_valid.fillna(False).astype(bool)
    checked_in = frame["BookingsCheckedIn_num"]
    total = frame["total_spending"]

    reasons = pd.DataFrame(index=frame.index)
    reasons["zero_completed_bookings"] = checked_in.eq(0).fillna(False)
    reasons["no_positive_total_spending"] = (
        (checked_in > 0).fillna(False) & ~(total > 0).fillna(False)
    )
    # Only base-eligible profiles are candidates for the second layer.
    reasons = reasons.astype(bool)
    reasons.loc[~base_valid, :] = False

    valid = rq3_ratio_mask(aux, base_valid).fillna(False).astype(bool)
    return EligibilityResult(reasons=reasons, valid=valid)


# --------------------------------------------------------------------------
# RQ4 — common booking channels
# --------------------------------------------------------------------------


def rq4_main_eligibility(main) -> EligibilityResult:
    frame = main.frame
    lead = frame["lead_time_num"]
    finite = np.isfinite(lead)

    reasons = pd.DataFrame(index=frame.index)
    reasons["unknown_hotel"] = ~frame["hotel_known"]
    reasons["lead_time_missing"] = lead.isna()
    reasons["lead_time_infinite"] = lead.notna() & ~finite
    reasons["lead_time_negative"] = finite & (lead < 0)
    reasons["lead_time_non_integer"] = finite & (np.mod(lead, 1) != 0)
    reasons["channel_unmapped"] = frame["channel_unified"].isna()
    return _build(reasons)


def rq4_aux_eligibility(aux) -> EligibilityResult:
    frame = aux.frame
    average = frame["AverageLeadTime_num"]
    average_finite = average.notna() & np.isfinite(average)
    checked_in = frame["BookingsCheckedIn_num"]
    canceled = frame["BookingsCanceled_num"]
    no_show = frame["BookingsNoShowed_num"]
    counts_ok = is_valid_count(checked_in) & is_valid_count(canceled) & is_valid_count(no_show)

    reasons = pd.DataFrame(index=frame.index)
    reasons["average_lead_time_missing"] = average.isna()
    reasons["average_lead_time_infinite"] = average.notna() & ~average_finite
    reasons["average_lead_time_negative"] = average_finite & (average < 0)
    reasons["checked_in_missing"] = checked_in.isna()
    reasons["checked_in_infinite"] = checked_in.notna() & ~np.isfinite(checked_in)
    reasons["checked_in_negative"] = np.isfinite(checked_in) & (checked_in < 0)
    reasons["checked_in_non_integer"] = np.isfinite(checked_in) & (np.mod(checked_in, 1) != 0)
    reasons["bookings_canceled_invalid"] = ~is_valid_count(canceled)
    reasons["bookings_no_showed_invalid"] = ~is_valid_count(no_show)
    reasons["no_booking_activity"] = counts_ok & ((checked_in + canceled + no_show) == 0)
    reasons["channel_unmapped"] = frame["channel_unified"].isna()
    return _build(reasons)


# --------------------------------------------------------------------------
# Exclusion accounting
# --------------------------------------------------------------------------


def exclusion_log(
    *,
    rq: str,
    dataset: str,
    input_rows: int,
    candidate_mask: pd.Series,
    result: EligibilityResult,
) -> pd.DataFrame:
    """One long-format record per reason plus the reconciliation totals.

    ``unique_excluded`` is ``candidate_rows - valid_rows``; the per-reason
    counts can overlap and must not be added up to replace it.
    """

    candidate_rows = int(candidate_mask.sum())
    valid_rows = int((candidate_mask & result.valid).sum())
    unique_excluded = candidate_rows - valid_rows
    reasons = result.reasons[candidate_mask.reindex(result.reasons.index, fill_value=False)]
    hits = reasons.sum(axis=0).astype("int64")

    rows = [
        {
            "rq": rq,
            "dataset": dataset,
            "input_rows": int(input_rows),
            "candidate_rows": candidate_rows,
            "final_rows": valid_rows,
            "unique_excluded": unique_excluded,
            "reason_code": "TOTAL",
            "reason_hits": unique_excluded,
            "reason_label": "unique rows excluded (candidate - valid)",
        }
    ]
    for reason in result.reasons.columns:
        rows.append(
            {
                "rq": rq,
                "dataset": dataset,
                "input_rows": int(input_rows),
                "candidate_rows": candidate_rows,
                "final_rows": valid_rows,
                "unique_excluded": unique_excluded,
                "reason_code": reason,
                "reason_hits": int(hits[reason]),
                "reason_label": REASON_LABELS.get(reason, reason),
            }
        )
    table = pd.DataFrame(rows)
    table["reconciles"] = (
        table["final_rows"] + table["unique_excluded"] == table["candidate_rows"]
    )
    return table
