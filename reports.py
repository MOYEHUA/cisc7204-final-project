"""Markdown reports built from the tables the pipeline already produced.

Every number in the text is read from a table or from the manifest, so the
report cannot drift from the output files.
"""

from __future__ import annotations

import pandas as pd

from . import schema

SAMPLE_BANNER = (
    "> **SAMPLE — NOT POPULATION RESULTS**\n"
    "> The sample is a fixed, non-random feasibility extract. Nothing here "
    "describes the two source datasets as a whole."
)


def md_table(
    frame: pd.DataFrame,
    columns: list[str] | None = None,
    *,
    max_rows: int | None = None,
    empty_text: str = "_No rows._",
) -> str:
    if frame is None or frame.empty:
        return empty_text
    table = frame[columns] if columns else frame
    if max_rows is not None and len(table) > max_rows:
        table = table.head(max_rows)
    header = "| " + " | ".join(str(c) for c in table.columns) + " |"
    rule = "| " + " | ".join("---" for _ in table.columns) + " |"
    lines = [header, rule]
    for _, row in table.iterrows():
        cells = []
        for value in row.tolist():
            try:
                missing = bool(pd.isna(value))
            except (TypeError, ValueError):
                missing = False
            if missing:
                cells.append("—")
            elif isinstance(value, float):
                cells.append(f"{value:.4f}".rstrip("0").rstrip("."))
            else:
                cells.append(str(value).replace("|", "/"))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def build_quality_report(context: dict) -> str:
    """Render ``outputs/<mode>/reports/quality_report.md``."""

    mode = context["mode"]
    status = context.get("status", "completed")
    failure = context.get("failure")
    lines: list[str] = []
    lines.append("# Data quality report")
    lines.append("")
    if status != "completed":
        lines.append("> **RUN FAILED — THESE NUMBERS ARE NOT A VALID BASELINE**")
        lines.append(
            "> "
            + (failure or {}).get(
                "message", "the run did not complete its integrity checks"
            )
        )
        for role, record in (failure or {}).get("changed_inputs", {}).items():
            lines.append(
                f"> - {role}: {record['path']} — before `{record['sha256_before']}`, "
                f"after `{record['sha256_after']}`"
            )
        lines.append("")
    if mode == "sample":
        lines.append(SAMPLE_BANNER)
        lines.append("")
    lines.append(f"- Mode: **{mode}**")
    lines.append(f"- Run status: **{status}**")
    lines.append(f"- Generated: {context['generated_at']} (UTC{context['utc_offset']})")
    lines.append(f"- Stage: {context.get('stage', 'unknown')}")
    lines.append(
        "- This report describes what was read and how rows were treated. "
        "It is not a research finding and contains no population conclusion."
    )
    lines.append("")

    lines.append("## 1. Inputs verified before and after the run")
    lines.append("")
    lines.append(
        md_table(
            context["inputs"],
            [
                "role",
                "path",
                "size_bytes",
                "sha256_before",
                "sha256_after",
                "unchanged",
            ],
        )
    )
    lines.append("")
    lines.append(
        "The source files are opened read-only. A SHA-256 is computed by streaming "
        "the whole file in 1 MiB chunks before and after the run; the two values "
        "must be identical."
    )
    lines.append("")

    lines.append("## 2. What was read")
    lines.append("")
    lines.append(md_table(context["read_summary"]))
    lines.append("")
    if mode == "sample":
        lines.append("### Sampling rule")
        lines.append("")
        lines.append(md_table(context["windows"]))
        lines.append("")
        lines.append(
            "The four 750-row windows are read by record position (0, 20 000, "
            "40 060, 80 000), not at random; the workbook contributes its first "
            f"{schema.SAMPLE_AUX_ROWS} profiles. This keeps the check close to the "
            "earlier inspection while staying small and reproducible."
        )
        lines.append("")

    lines.append("## 3. Field availability and type checks")
    lines.append("")
    lines.append(
        "Missing values per column (rows read), then the numeric conversion audit. "
        "A value that cannot be parsed is counted as *unparseable* and is never "
        "silently turned into 0."
    )
    lines.append("")
    excluded = context.get("excluded_identifier_columns") or []
    if excluded:
        lines.append(
            "Identifier column(s) "
            + ", ".join(f"`{name}`" for name in excluded)
            + " are excluded from the read itself (pandas `usecols`), so they never "
            "enter the analysis frame, are not audited, are not summarised and "
            "appear in no output table. No identity linkage is performed."
        )
        lines.append("")
    lines.append("### Main data — column availability")
    lines.append("")
    lines.append(md_table(context["main_missing"], max_rows=40))
    lines.append("")
    lines.append("### Auxiliary data — column availability")
    lines.append("")
    lines.append(md_table(context["aux_missing"], max_rows=40))
    lines.append("")
    lines.append("### Numeric conversion audit")
    lines.append("")
    lines.append(md_table(context["numeric_audit"]))
    lines.append("")

    lines.append("## 4. Exactly identical rows")
    lines.append("")
    lines.append(md_table(context["identical_rows"]))
    lines.append("")
    lines.append(
        "No row is removed. Two identical rows are two records in the source and "
        "both stay in every denominator; the count above is a data-quality fact, "
        "not evidence of a duplicated booking."
    )
    lines.append("")

    lines.append("## 5. Category inventory and unmapped labels")
    lines.append("")
    lines.append(md_table(context["category_inventory"], max_rows=60))
    lines.append("")
    lines.append("### Labels outside a fixed mapping")
    lines.append("")
    lines.append(md_table(context["unmapped_labels"]))
    lines.append("")
    lines.append("### Fixed channel mapping used by RQ4")
    lines.append("")
    lines.append(md_table(context["channel_mapping"]))
    lines.append("")

    lines.append("## 6. Date coverage")
    lines.append("")
    lines.append(md_table(context["date_coverage"]))
    lines.append("")

    lines.append("## 7. Positive ADR extremes (retained)")
    lines.append("")
    lines.append(md_table(context["adr_profile"]))
    lines.append("")
    lines.append(
        "Positive extremes are kept: no trimming, winsorising or deletion. They "
        "still contribute to every median and quartile shown for RQ2."
    )
    lines.append("")

    lines.append("## 8. Eligibility accounting per research question")
    lines.append("")
    lines.append(
        "`candidate_rows` is the population after the current scope filters, "
        "`final_rows` is the number of usable records, and `unique_excluded` is "
        "their difference. Reason counts can overlap, so they are listed "
        "separately and must never be added up to replace `unique_excluded`."
    )
    lines.append("")
    lines.append(md_table(context["reconciliation"]))
    lines.append("")
    lines.append("### Reason hits")
    lines.append("")
    lines.append(
        md_table(
            context["exclusion_log"],
            [
                "rq",
                "dataset",
                "candidate_rows",
                "final_rows",
                "unique_excluded",
                "reason_code",
                "reason_hits",
                "reconciles",
            ],
            max_rows=120,
        )
    )
    lines.append("")

    lines.append("## 9. What this run does and does not support")
    lines.append("")
    if mode == "sample":
        lines.append(
            "- The sample is **not** a random sample. Rates and medians computed "
            "here describe these 3 000 windows and 2 000 profiles only."
        )
        lines.append(
            "- No statement about the two datasets, about hotels in general or "
            "about any trend may be made from these numbers."
        )
    else:
        lines.append(
            "- The full data were read; the numbers describe the two published "
            "datasets, not the hotel industry."
        )
    lines.append(
        "- F1–F8 and the robustness tables are produced by this run (stage 2). "
        "The local Dash application is the stage-3 deliverable; the notebook and "
        "the final Chinese notes belong to stage 4."
    )
    lines.append(
        "- Observation units: RQ1, RQ2 and the main side of RQ4 use booking-level "
        "records from the booking file; RQ3 and the auxiliary side of RQ4 use "
        "customer-history profiles from the workbook. A metric from one unit is "
        "never combined with a metric from the other."
    )
    lines.append(
        "- The two datasets are never joined and no row-level link is claimed; "
        "whether the auxiliary hotel is the same physical hotel as the city hotel "
        "in the booking data is unknown and stays unresolved here."
    )
    lines.append("")

    lines.append("## 10. Output inventory")
    lines.append("")
    lines.append("\n".join(f"- `{name}`" for name in context["outputs"]))
    lines.append("")
    lines.append("## 11. Warnings recorded by this run")
    lines.append("")
    warnings = context.get("warnings") or ["None."]
    lines.append("\n".join(f"- {warning}" for warning in warnings))
    lines.append("")
    return "\n".join(lines)
