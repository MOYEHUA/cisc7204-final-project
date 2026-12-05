"""Run manifest: what was read, what was produced, with which rules."""

from __future__ import annotations

import platform
import sys
from datetime import datetime
from importlib import metadata

from . import schema

PROJECT_NAME = "CISC7204 Class K Team 03 — Hotel booking exploratory analysis"

# The implementation stage, kept separate from the run mode: ``sample`` and
# ``full`` are two ways of running the same stage-2 code, not two code stages.
CURRENT_STAGE = "stage 2 — full analysis, F1–F8 figures and factual draft"

DISTRIBUTIONS = (
    "pandas",
    "numpy",
    "openpyxl",
    "plotly",
    "dash",
    "matplotlib",
    "seaborn",
    "pytest",
    "jupyter",
)

METRIC_RULES = {
    "rq1_cancel_rate": schema.RATE_DEFINITION_CANCEL,
    "rq1_no_show_rate": schema.RATE_DEFINITION_NO_SHOW,
    "rq1_denominator": "bookings whose final status is Canceled, Check-Out or No-Show",
    "rq1_lead_time_buckets": "0-7, 8-30, 31-90, 91-180, >180 days (inclusive edges)",
    "rq1_hotel_difference": schema.DIFF_PP_DEFINITION,
    "rq2_scope": "arrival year 2016 only; Check-Out bookings with a valid arrival date",
    "rq2_nights": "total_nights = stays_in_week_nights + stays_in_weekend_nights",
    "rq2_stay_buckets": "1, 2-3, 4-7, 8+ nights",
    "rq2_adr_main": "adr > 0 and finite",
    "rq2_adr_sensitivity": "adr >= 0 and finite; negatives and infinities are excluded in both rules",
    "rq2_extremes": "positive extremes are retained; no trimming or deletion",
    "adr_unit": schema.ADR_DEFINITION,
    "quartiles": schema.QUARTILE_DEFINITION,
    "rq3_spending": schema.SPENDING_DEFINITION,
    "rq3_non_lodging": schema.NON_LODGING_DEFINITION,
    "rq3_grouping": "0 completed bookings is a separate group with no ratio; 1 = Once-stayed; >=2 = Repeat-stayed",
    "rq3_history": "DaysSinceCreation 0-365, 366-730, >730 days; missing or negative values stay in the overall analysis but not in a stratum",
    "rq4_channels": "Direct, Travel agent / operator, Corporate — trimmed, case-folded exact match only",
    "rq4_main_weight": "booking-weighted (one row per booking)",
    "rq4_aux_weight": "profile-weighted (one row per customer profile)",
    "rq4_aux_activity": "BookingsCheckedIn + BookingsCanceled + BookingsNoShowed must be > 0",
    "small_n": f"small_n = n < {schema.SMALL_N_THRESHOLD}",
    "empty_groups": "a rate or median with no eligible observation is null, never 0",
}


def software_versions() -> dict:
    versions: dict[str, str | None] = {}
    for name in DISTRIBUTIONS:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return {
        "python": sys.version.split()[0],
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "packages": versions,
    }


def timestamp_now() -> tuple[str, str]:
    now = datetime.now().astimezone()
    offset = now.strftime("%z")
    formatted = f"{offset[:3]}:{offset[3:]}" if offset else "+00:00"
    return now.isoformat(timespec="seconds"), formatted


def build_manifest(
    *,
    mode: str,
    sampling_rule: dict,
    inputs: list[dict],
    inputs_unchanged: bool,
    excel: dict,
    rows: dict,
    outputs: list[str],
    warnings: list[str],
    status: str,
    failure: dict | None = None,
    stage: str = CURRENT_STAGE,
) -> dict:
    generated_at, utc_offset = timestamp_now()
    manifest = {
        "project": PROJECT_NAME,
        "stage": stage,
        "generated_at": generated_at,
        "utc_offset": utc_offset,
        "mode": mode,
        "data_scope": schema.DATA_SCOPE_SAMPLE if mode == "sample" else schema.DATA_SCOPE_FULL,
        "sampling_rule": sampling_rule,
        "inputs": inputs,
        "inputs_unchanged_after_run": inputs_unchanged,
        "excel": excel,
        "rows_read": rows,
        "software": software_versions(),
        "metric_rules": METRIC_RULES,
        "outputs": outputs,
        "warnings": warnings,
        "completion_status": status,
    }
    if failure is not None:
        manifest["failure"] = failure
    return manifest
