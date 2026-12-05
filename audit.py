"""Quality and audit tables.

These describe the data; they never change it.  Identical rows are counted but
never dropped, unmapped labels are listed with their original text, and every
rejection is recorded through :mod:`hotel_analysis.eligibility`.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import schema
from .coercion import NumericAudit, as_text


def column_missing_report(raw: pd.DataFrame, dataset: str) -> pd.DataFrame:
    """Per-column non-null / missing counts on the rows that were read."""

    rows = []
    total = len(raw)
    for column in raw.columns:
        text = as_text(raw[column])
        non_null = int(text.notna().sum())
        rows.append(
            {
                "dataset": dataset,
                "column": column,
                "rows": int(total),
                "non_null": non_null,
                "missing": int(total - non_null),
                "missing_pct": (total - non_null) / total * 100.0 if total else np.nan,
            }
        )
    return pd.DataFrame(rows)


def numeric_audit_table(audits: dict[str, NumericAudit], dataset: str) -> pd.DataFrame:
    rows = []
    for column, audit in audits.items():
        record = audit.as_dict()
        record["dataset"] = dataset
        rows.append(record)
    if not rows:
        return pd.DataFrame(
            columns=[
                "dataset",
                "column",
                "rows",
                "non_null",
                "unparseable",
                "infinite",
                "negative",
                "zero",
                "non_integer",
            ]
        )
    return pd.DataFrame(rows)[
        [
            "dataset",
            "column",
            "rows",
            "non_null",
            "unparseable",
            "infinite",
            "negative",
            "zero",
            "non_integer",
        ]
    ]


def identical_row_summary(raw: pd.DataFrame, dataset: str) -> pd.DataFrame:
    """Count exact duplicate rows without removing any of them."""

    duplicated = raw.duplicated(keep=False)
    extra_copies = raw.duplicated(keep="first")
    return pd.DataFrame(
        [
            {
                "dataset": dataset,
                "rows_read": int(len(raw)),
                "rows_with_an_identical_twin": int(duplicated.sum()),
                "redundant_copies_if_deduplicated": int(extra_copies.sum()),
                "action_taken": "none — all rows are kept; duplicates are not treated as one booking",
            }
        ]
    )


def category_inventory(
    values: pd.Series,
    *,
    dataset: str,
    column: str,
    normalised: pd.Series | None = None,
) -> pd.DataFrame:
    """Every distinct label with its row count, including empty labels."""

    text = as_text(values)
    if normalised is not None:
        frame = pd.DataFrame({"value": text, "normalised": normalised})
        grouped = frame.groupby(["value", "normalised"], dropna=False).size().reset_index(name="rows")
    else:
        grouped = (
            text.value_counts(dropna=False)
            .rename_axis("value")
            .reset_index(name="rows")
        )
        grouped["normalised"] = pd.NA
    grouped.insert(0, "column", column)
    grouped.insert(0, "dataset", dataset)
    grouped["value"] = grouped["value"].astype("object").where(grouped["value"].notna(), "<missing>")
    return grouped[["dataset", "column", "value", "normalised", "rows"]].sort_values(
        ["dataset", "column", "rows", "value"], ascending=[True, True, False, True]
    ).reset_index(drop=True)


def unmapped_label_table(records: list[dict]) -> pd.DataFrame:
    """One table for every label that fell outside a fixed mapping."""

    columns = ["dataset", "column", "label", "rows", "mapping", "note"]
    if not records:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame(records, columns=columns)


def adr_extreme_profile(values: pd.Series, statuses: pd.Series | None = None) -> dict:
    """Describe the positive ADR tail without changing it.

    ``statuses`` is optional; when given, the profile records the final status
    of the most extreme booking, so nobody has to guess whether that value is
    eligible for the room-rate question (which only keeps Check-Out rows).
    """

    finite = values[np.isfinite(values) & values.notna()]
    positive = finite[finite > 0]
    if positive.empty:
        return {
            "positive_values": 0,
            "min": None,
            "max": None,
            "p99": None,
            "p999": None,
            "count_above_1000": 0,
            "count_above_2000": 0,
            "top_10_values": [],
            "max_status": None,
        }
    top = positive.value_counts().head(10)
    profile = {
        "positive_values": int(positive.size),
        "min": float(positive.min()),
        "max": float(positive.max()),
        "p99": float(positive.quantile(0.99)),
        "p999": float(positive.quantile(0.999)),
        "count_above_1000": int((positive > 1000).sum()),
        "count_above_2000": int((positive > 2000).sum()),
        "top_10_values": [
            {"adr": float(value), "bookings": int(count)} for value, count in top.items()
        ],
        "action_taken": "retained — no trimming, winsorising or deletion is applied",
        "max_status": None,
    }
    if statuses is not None and len(positive):
        extreme_index = positive.idxmax()
        extreme_status = statuses.loc[extreme_index]
        profile["max_status"] = None if pd.isna(extreme_status) else str(extreme_status)
    return profile


def date_coverage(values: pd.Series) -> dict:
    valid = values.dropna()
    if valid.empty:
        return {"valid_dates": 0, "min": None, "max": None, "by_year": {}}
    return {
        "valid_dates": int(valid.size),
        "min": str(valid.min().date()),
        "max": str(valid.max().date()),
        "by_year": {
            str(int(year)): int(count)
            for year, count in valid.dt.year.value_counts().sort_index().items()
        },
    }


def size_summary(frame: pd.DataFrame, dataset: str) -> dict:
    return {
        "dataset": dataset,
        "rows": int(len(frame)),
        "columns": int(frame.shape[1]),
        "column_names": list(map(str, frame.columns)),
    }


def rq_summary_matrix(logs: list[pd.DataFrame]) -> pd.DataFrame:
    """The reconciliation view: input = final + unique excluded."""

    if not logs:
        return pd.DataFrame()
    frames = []
    for log in logs:
        totals = log[log["reason_code"] == "TOTAL"].copy()
        frames.append(totals)
    table = pd.concat(frames, ignore_index=True)
    table["check"] = table["final_rows"] + table["unique_excluded"] == table["candidate_rows"]
    return table[[
        "rq",
        "dataset",
        "input_rows",
        "candidate_rows",
        "final_rows",
        "unique_excluded",
        "check",
    ]]


def channel_mapping_reference() -> pd.DataFrame:
    """The fixed mapping, printed so the report cannot drift from the code."""

    rows = []
    for source, mapping in (
        (schema.MAIN_FILE_NAME, schema.CHANNEL_MAP_MAIN),
        (schema.AUX_FILE_NAME, schema.CHANNEL_MAP_AUX),
    ):
        for raw, unified in mapping.items():
            rows.append(
                {
                    "dataset": source,
                    "raw_label_matched": raw,
                    "unified_concept": unified,
                    "comparison": "trimmed and case-folded exact match only",
                }
            )
    return pd.DataFrame(rows)
