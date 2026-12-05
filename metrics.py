"""Metric calculations for the four research questions.

Every number the CLI, notebook and app show comes from these functions.  They
take an in-memory DataFrame so the tests can exercise the same code on tiny
constructed samples.

Conventions used everywhere:

* ``n`` is the number of records in the group and ``small_n`` is
  ``n < 30``; small groups are shown, never merged away.
* A rate with an empty denominator is ``NaN`` and must be displayed as
  "No eligible observations" —never as 0 %.
* Quartiles use ``pandas`` ``quantile`` with linear interpolation.
* Values keep full precision here; rounding is a presentation concern.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import schema
from .eligibility import rq2_eligibility
from .frames import lead_time_bucket, stay_bucket

SMALL_N = schema.SMALL_N_THRESHOLD


def _small(value: int) -> bool:
    return bool(value < SMALL_N)


def _rate(numerator: int, denominator: int) -> float:
    if not denominator:
        return float("nan")
    return numerator / denominator * 100.0


def _empty(columns: list[str]) -> pd.DataFrame:
    return pd.DataFrame({column: pd.Series(dtype="float64") for column in columns})


def _quartile_stats(values: pd.Series) -> dict:
    clean = values.dropna()
    if clean.empty:
        return {"n": 0, "median": np.nan, "q1": np.nan, "q3": np.nan}
    return {
        "n": int(clean.size),
        "median": float(clean.median()),
        "q1": float(clean.quantile(0.25)),
        "q3": float(clean.quantile(0.75)),
    }


def _grouped_quartiles(frame: pd.DataFrame, keys: list[str], value: str) -> pd.DataFrame:
    """n / median / q1 / q3 per group, empty frame when there are no rows."""

    columns = keys + ["n", "small_n", "median", "q1", "q3"]
    if frame.empty or frame[value].dropna().empty:
        return pd.DataFrame({column: pd.Series(dtype="float64") for column in columns})
    grouped = frame.groupby(keys, observed=True)[value]
    table = pd.DataFrame(
        {
            "n": grouped.count(),
            "median": grouped.median(),
            "q1": grouped.quantile(0.25),
            "q3": grouped.quantile(0.75),
        }
    ).reset_index()
    table["n"] = table["n"].astype("int64")
    table["small_n"] = table["n"] < SMALL_N
    return table[columns]


# --------------------------------------------------------------------------
# RQ1 —cancellation proportion by booking lead time
# --------------------------------------------------------------------------


def summarize_rq1(valid: pd.DataFrame, hotels=schema.HOTEL_ORDER) -> pd.DataFrame:
    """Bookings, statuses and both rates per hotel and lead-time bucket."""

    columns = [
        "hotel",
        "lead_time_bucket",
        "n",
        "small_n",
        "canceled",
        "no_show",
        "check_out",
        "cancel_rate_pct",
        "no_show_rate_pct",
    ]
    rows: list[dict] = []
    for hotel in hotels:
        subset = valid[valid["hotel"] == hotel]
        buckets = lead_time_bucket(subset["lead_time_num"])
        for label in schema.LEAD_TIME_LABELS:
            segment = subset[buckets == label]
            n = int(len(segment))
            canceled = int((segment["reservation_status"] == schema.STATUS_CANCELED).sum())
            no_show = int((segment["reservation_status"] == schema.STATUS_NO_SHOW).sum())
            check_out = int((segment["reservation_status"] == schema.STATUS_CHECK_OUT).sum())
            rows.append(
                {
                    "hotel": hotel,
                    "lead_time_bucket": label,
                    "n": n,
                    "small_n": _small(n),
                    "canceled": canceled,
                    "no_show": no_show,
                    "check_out": check_out,
                    "cancel_rate_pct": _rate(canceled, n),
                    "no_show_rate_pct": _rate(no_show, n),
                }
            )
    if not rows:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame(rows, columns=columns)



def summarize_rq1_status(valid: pd.DataFrame, hotels=schema.HOTEL_ORDER) -> pd.DataFrame:
    """F1 data: the three final states per hotel on the RQ1 population."""

    rows: list[dict] = []
    for hotel in hotels:
        segment = valid[valid["hotel"] == hotel]
        n = int(len(segment))
        canceled = int((segment["reservation_status"] == schema.STATUS_CANCELED).sum())
        no_show = int((segment["reservation_status"] == schema.STATUS_NO_SHOW).sum())
        check_out = int((segment["reservation_status"] == schema.STATUS_CHECK_OUT).sum())
        rows.append(
            {
                "hotel": hotel,
                "n": n,
                "small_n": _small(n),
                "canceled": canceled,
                "no_show": no_show,
                "check_out": check_out,
                "cancel_rate_pct": _rate(canceled, n),
                "no_show_rate_pct": _rate(no_show, n),
            }
        )
    return pd.DataFrame(
        rows,
        columns=[
            "hotel",
            "n",
            "small_n",
            "canceled",
            "no_show",
            "check_out",
            "cancel_rate_pct",
            "no_show_rate_pct",
        ],
    )


def rq1_hotel_difference(
    table: pd.DataFrame,
    city: str = schema.HOTEL_CITY,
    resort: str = schema.HOTEL_RESORT,
) -> pd.DataFrame:
    """City minus Resort cancellation rate in percentage points, per bucket."""

    rows: list[dict] = []
    for label in schema.LEAD_TIME_LABELS:
        city_row = table[(table["hotel"] == city) & (table["lead_time_bucket"] == label)]
        resort_row = table[(table["hotel"] == resort) & (table["lead_time_bucket"] == label)]
        city_n = int(city_row["n"].iloc[0]) if not city_row.empty else 0
        resort_n = int(resort_row["n"].iloc[0]) if not resort_row.empty else 0
        city_rate = float(city_row["cancel_rate_pct"].iloc[0]) if city_n else np.nan
        resort_rate = float(resort_row["cancel_rate_pct"].iloc[0]) if resort_n else np.nan
        comparable = bool(city_n > 0 and resort_n > 0)
        rows.append(
            {
                "lead_time_bucket": label,
                "city_n": city_n,
                "city_small_n": _small(city_n),
                "resort_n": resort_n,
                "resort_small_n": _small(resort_n),
                "city_cancel_rate_pct": city_rate,
                "resort_cancel_rate_pct": resort_rate,
                "cancel_rate_diff_pp": city_rate - resort_rate if comparable else np.nan,
                "comparable": comparable,
            }
        )
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# RQ2 —arrival month, length of stay and ADR
# --------------------------------------------------------------------------


def _with_month(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result["arr_month_num"] = result["arr_month_num"].round().astype("Int64")
    return result


def _complete_month_grid(table: pd.DataFrame, keys: list[str], hotels) -> pd.DataFrame:
    """Re-index so every hotel × month (× stay group) exists; n becomes 0."""

    months = list(range(1, 13))
    if keys == ["hotel", "arr_month_num"]:
        grid = pd.MultiIndex.from_product([list(hotels), months], names=keys)
    elif keys == ["hotel", "stay_bucket"]:
        grid = pd.MultiIndex.from_product(
            [list(hotels), list(schema.STAY_LABELS)], names=keys
        )
    elif keys == ["hotel", "arr_month_num", "stay_bucket"]:
        grid = pd.MultiIndex.from_product(
            [list(hotels), months, list(schema.STAY_LABELS)], names=keys
        )
    else:  # pragma: no cover - guarded by callers
        raise ValueError(f"Unsupported grid keys: {keys}")
    table = table.set_index(keys).reindex(grid).reset_index()
    table["n"] = table["n"].fillna(0).astype("int64")
    table["small_n"] = table["n"] < SMALL_N
    for column in ("median", "q1", "q3"):
        table[column] = table[column].where(table["n"] > 0)
    return table[keys + ["n", "small_n", "median", "q1", "q3"]]


def summarize_rq2_month(valid: pd.DataFrame, hotels=schema.HOTEL_ORDER) -> pd.DataFrame:
    """Hotel × arrival month ADR statistics, months in calendar order."""

    frame = _with_month(valid)
    table = _grouped_quartiles(frame, ["hotel", "arr_month_num"], "adr_num")
    if not table.empty:
        table = _complete_month_grid(table, ["hotel", "arr_month_num"], hotels)
        table["arr_month_num"] = table["arr_month_num"].astype("int64")
        table["arrival_month_name"] = table["arr_month_num"].map(
            lambda value: schema.MONTH_LABELS[int(value) - 1]
        )
    else:
        table = pd.DataFrame(
            {
                "hotel": pd.Series(dtype="object"),
                "arr_month_num": pd.Series(dtype="int64"),
                "n": pd.Series(dtype="int64"),
                "small_n": pd.Series(dtype="bool"),
                "median": pd.Series(dtype="float64"),
                "q1": pd.Series(dtype="float64"),
                "q3": pd.Series(dtype="float64"),
                "arrival_month_name": pd.Series(dtype="object"),
            }
        )
    return table[
        ["hotel", "arr_month_num", "arrival_month_name", "n", "small_n", "median", "q1", "q3"]
    ]


def summarize_rq2_stay(valid: pd.DataFrame, hotels=schema.HOTEL_ORDER) -> pd.DataFrame:
    """Hotel × length-of-stay group ADR statistics."""

    frame = valid.copy()
    frame["stay_bucket"] = stay_bucket(frame["total_nights"])
    table = _grouped_quartiles(frame, ["hotel", "stay_bucket"], "adr_num")
    if not table.empty:
        table = _complete_month_grid(table, ["hotel", "stay_bucket"], hotels)
    return table


def summarize_rq2_month_stay(valid: pd.DataFrame, hotels=schema.HOTEL_ORDER) -> pd.DataFrame:
    """Hotel × month × length-of-stay ADR statistics."""

    frame = _with_month(valid)
    frame["stay_bucket"] = stay_bucket(frame["total_nights"])
    table = _grouped_quartiles(frame, ["hotel", "arr_month_num", "stay_bucket"], "adr_num")
    if not table.empty:
        table = _complete_month_grid(
            table, ["hotel", "arr_month_num", "stay_bucket"], hotels
        )
        table["arr_month_num"] = table["arr_month_num"].astype("int64")
    return table


def summarize_rq2_same_condition(
    month_stay: pd.DataFrame,
    city: str = schema.HOTEL_CITY,
    resort: str = schema.HOTEL_RESORT,
) -> pd.DataFrame:
    """City minus Resort median ADR within the same month and stay group."""

    columns = [
        "arr_month_num",
        "stay_bucket",
        "city_n",
        "city_small_n",
        "resort_n",
        "resort_small_n",
        "city_median_adr",
        "resort_median_adr",
        "median_adr_diff",
        "comparable",
    ]
    if month_stay.empty:
        return pd.DataFrame(columns=columns)
    rows: list[dict] = []
    months = sorted(month_stay["arr_month_num"].dropna().unique().tolist())
    for month in months:
        for label in schema.STAY_LABELS:
            city_row = month_stay[
                (month_stay["hotel"] == city)
                & (month_stay["arr_month_num"] == month)
                & (month_stay["stay_bucket"] == label)
            ]
            resort_row = month_stay[
                (month_stay["hotel"] == resort)
                & (month_stay["arr_month_num"] == month)
                & (month_stay["stay_bucket"] == label)
            ]
            city_n = int(city_row["n"].iloc[0]) if not city_row.empty else 0
            resort_n = int(resort_row["n"].iloc[0]) if not resort_row.empty else 0
            city_median = float(city_row["median"].iloc[0]) if city_n else np.nan
            resort_median = float(resort_row["median"].iloc[0]) if resort_n else np.nan
            comparable = bool(city_n > 0 and resort_n > 0)
            rows.append(
                {
                    "arr_month_num": int(month),
                    "stay_bucket": label,
                    "city_n": city_n,
                    "city_small_n": _small(city_n),
                    "resort_n": resort_n,
                    "resort_small_n": _small(resort_n),
                    "city_median_adr": city_median,
                    "resort_median_adr": resort_median,
                    "median_adr_diff": city_median - resort_median if comparable else np.nan,
                    "comparable": comparable,
                }
            )
    return pd.DataFrame(rows, columns=columns)


def summarize_rq2_adr_sensitivity(main, hotels=schema.HOTEL_ORDER) -> pd.DataFrame:
    """Main (ADR > 0) versus sensitivity (ADR >= 0) counts and medians."""

    rows: list[dict] = []
    for rule in ("positive", "non_negative"):
        result = rq2_eligibility(main, adr_rule=rule)
        valid = main.frame[result.valid]
        for hotel in hotels:
            stats = _quartile_stats(valid.loc[valid["hotel"] == hotel, "adr_num"])
            rows.append(
                {
                    "adr_definition": "positive" if rule == "positive" else "non_negative",
                    "adr_rule": "adr > 0 (main)" if rule == "positive" else "adr >= 0 (sensitivity)",
                    "hotel": hotel,
                    "n": stats["n"],
                    "small_n": _small(stats["n"]),
                    "median": stats["median"],
                    "q1": stats["q1"],
                    "q3": stats["q3"],
                }
            )
    table = pd.DataFrame(rows)
    baseline = table[table["adr_definition"] == "positive"].set_index("hotel")["median"]
    table["median_change_vs_main"] = table.apply(
        lambda row: (
            row["median"] - baseline.get(row["hotel"], np.nan)
            if row["adr_definition"] == "non_negative"
            else np.nan
        ),
        axis=1,
    )
    return table


# --------------------------------------------------------------------------
# RQ3 —customer spending structure
# --------------------------------------------------------------------------


def summarize_rq3_groups(
    ratio_ready: pd.DataFrame,
    measure: str,
    groups=schema.STAY_GROUP_ORDER,
) -> pd.DataFrame:
    """Median / quartiles of one per-profile measure by stay group."""

    columns = ["stay_group", "n", "small_n", "median", "q1", "q3"]
    rows: list[dict] = []
    for group in groups:
        stats = _quartile_stats(ratio_ready.loc[ratio_ready["stay_group"] == group, measure])
        rows.append(
            {
                "stay_group": group,
                "n": stats["n"],
                "small_n": _small(stats["n"]),
                "median": stats["median"],
                "q1": stats["q1"],
                "q3": stats["q3"],
            }
        )
    return pd.DataFrame(rows, columns=columns)


def summarize_rq3_overall(
    ratio_ready: pd.DataFrame,
    measures: tuple[str, ...] = (
        "spending_per_completed_booking",
        "non_lodging_share_pct",
    ),
) -> pd.DataFrame:
    """Median / quartiles over every profile with a usable ratio."""

    rows: list[dict] = []
    for measure in measures:
        stats = _quartile_stats(ratio_ready[measure])
        rows.append(
            {
                "measure": measure,
                "n": stats["n"],
                "small_n": _small(stats["n"]),
                "median": stats["median"],
                "q1": stats["q1"],
                "q3": stats["q3"],
            }
        )
    return pd.DataFrame(rows, columns=["measure", "n", "small_n", "median", "q1", "q3"])


def summarize_rq3_counts(eligible: pd.DataFrame, ratio_mask: pd.Series) -> pd.DataFrame:
    """Profile counts and the reasons a ratio is unavailable."""

    frame = eligible
    checked_in = frame["BookingsCheckedIn_num"]
    total = frame["total_spending"]
    rows = [
        {
            "measure": "eligible profiles",
            "profiles": int(len(frame)),
            "note": "pass every RQ3 eligibility rule",
        },
        {
            "measure": "profiles with a spending ratio",
            "profiles": int(ratio_mask.sum()),
            "note": "eligible and BookingsCheckedIn > 0 and total spending > 0",
        },
        {
            "measure": "profiles with 0 completed bookings",
            "profiles": int((checked_in == 0).sum()),
            "note": "counted separately; no ratio is computed",
        },
        {
            "measure": "profiles with 0 total spending",
            "profiles": int(
                ((checked_in > 0) & (total <= 0)).fillna(False).sum()
            ),
            "note": "no ratio is computed",
        },
        {
            "measure": "profiles without a usable history length",
            "profiles": int(frame["history_bucket"].isna().sum()),
            "note": "DaysSinceCreation missing, negative or not on a bucket edge; kept in the overall analysis",
        },
    ]
    return pd.DataFrame(rows)


def summarize_rq3_history(
    ratio_ready: pd.DataFrame,
    measures: tuple[str, ...] = (
        "spending_per_completed_booking",
        "non_lodging_share_pct",
    ),
) -> pd.DataFrame:
    """Long format: history bucket × stay group × measure."""

    columns = ["history_bucket", "stay_group", "measure", "n", "small_n", "median", "q1", "q3"]
    rows: list[dict] = []
    for bucket in schema.HISTORY_LABELS:
        in_bucket = ratio_ready[ratio_ready["history_bucket"] == bucket]
        for group in schema.STAY_GROUP_ORDER:
            for measure in measures:
                stats = _quartile_stats(
                    in_bucket.loc[in_bucket["stay_group"] == group, measure]
                )
                rows.append(
                    {
                        "history_bucket": bucket,
                        "stay_group": group,
                        "measure": measure,
                        "n": stats["n"],
                        "small_n": _small(stats["n"]),
                        "median": stats["median"],
                        "q1": stats["q1"],
                        "q3": stats["q3"],
                    }
                )
    return pd.DataFrame(rows, columns=columns)


def summarize_rq3_room_nights(eligible: pd.DataFrame) -> pd.DataFrame:
    """Optional supplement: cumulative room-nights per profile, by stay group."""

    if "RoomNights_num" not in eligible.columns:
        return pd.DataFrame(
            columns=["stay_group", "n", "small_n", "median", "q1", "q3"]
        )
    rows: list[dict] = []
    for group in schema.ALL_STAY_GROUPS:
        values = eligible.loc[eligible["stay_group"] == group, "RoomNights_num"]
        values = values[values >= 0]
        stats = _quartile_stats(values)
        rows.append(
            {
                "stay_group": group,
                "n": stats["n"],
                "small_n": _small(stats["n"]),
                "median": stats["median"],
                "q1": stats["q1"],
                "q3": stats["q3"],
            }
        )
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# RQ4 —common channel lead-time patterns
# --------------------------------------------------------------------------


def summarize_rq4_main(valid: pd.DataFrame, hotels=schema.HOTEL_ORDER) -> pd.DataFrame:
    """Booking-weighted lead-time statistics per hotel and common channel."""

    columns = ["hotel", "channel", "n", "small_n", "median", "q1", "q3"]
    rows: list[dict] = []
    for hotel in hotels:
        subset = valid[(valid["hotel"] == hotel) & valid["channel_unified"].notna()]
        for channel in schema.CHANNEL_ORDER:
            stats = _quartile_stats(
                subset.loc[subset["channel_unified"] == channel, "lead_time_num"]
            )
            rows.append(
                {
                    "hotel": hotel,
                    "channel": channel,
                    "n": stats["n"],
                    "small_n": _small(stats["n"]),
                    "median": stats["median"],
                    "q1": stats["q1"],
                    "q3": stats["q3"],
                }
            )
    return pd.DataFrame(rows, columns=columns)


def summarize_rq4_aux(valid: pd.DataFrame) -> pd.DataFrame:
    """Profile-weighted average lead-time statistics per common channel."""

    columns = ["channel", "n", "small_n", "median", "q1", "q3"]
    rows: list[dict] = []
    subset = valid[valid["channel_unified"].notna()]
    for channel in schema.CHANNEL_ORDER:
        stats = _quartile_stats(
            subset.loc[subset["channel_unified"] == channel, "AverageLeadTime_num"]
        )
        rows.append(
            {
                "channel": channel,
                "n": stats["n"],
                "small_n": _small(stats["n"]),
                "median": stats["median"],
                "q1": stats["q1"],
                "q3": stats["q3"],
            }
        )
    return pd.DataFrame(rows, columns=columns)


def summarize_rq4_main_pooled(valid: pd.DataFrame) -> pd.DataFrame:
    """Booking-weighted lead-time statistics per channel, both hotels pooled."""

    columns = ["channel", "n", "small_n", "median", "q1", "q3"]
    rows: list[dict] = []
    subset = valid[valid["channel_unified"].notna()]
    for channel in schema.CHANNEL_ORDER:
        stats = _quartile_stats(
            subset.loc[subset["channel_unified"] == channel, "lead_time_num"]
        )
        rows.append(
            {
                "channel": channel,
                "n": stats["n"],
                "small_n": _small(stats["n"]),
                "median": stats["median"],
                "q1": stats["q1"],
                "q3": stats["q3"],
            }
        )
    return pd.DataFrame(rows, columns=columns)


def rq4_rank_block(subset: pd.DataFrame, *, source: str, scope: str) -> pd.DataFrame:
    """Rank one scope's channels by median lead time, ascending.

    Equal medians share a rank (dense ranking).  Channels with no eligible
    observation are left out of the ordering instead of ranking as 0 days.
    """

    columns = ["source", "scope", "channel", "n", "small_n", "median", "rank_ascending"]
    usable = subset[subset["n"] > 0].copy()
    if usable.empty:
        return pd.DataFrame(columns=columns)
    usable["rank_ascending"] = usable["median"].rank(method="dense", ascending=True)
    usable = usable.sort_values(["rank_ascending", "channel"], kind="mergesort")
    rows = [
        {
            "source": source,
            "scope": scope,
            "channel": row["channel"],
            "n": int(row["n"]),
            "small_n": bool(row["small_n"]),
            "median": float(row["median"]),
            "rank_ascending": int(row["rank_ascending"]),
        }
        for _, row in usable.iterrows()
    ]
    return pd.DataFrame(rows, columns=columns)
