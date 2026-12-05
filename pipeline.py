"""Orchestration: read → prepare → compute → write → manifest.

Only this module writes files.  It is called by ``run_analysis.py`` and never
on import.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import (
    audit,
    dictionary,
    eligibility,
    figures,
    hashing,
    loading,
    manifest as manifest_mod,
    metrics,
    paths,
    reports,
    schema,
    writers,
    zh_report,
)
from .frames import prepare_aux, prepare_main
from .errors import InputIntegrityError


def _all_true(index) -> pd.Series:
    return pd.Series(True, index=index)


def run(
    mode: str,
    *,
    data_dir: str | Path | None = None,
    output_root: str | Path | None = None,
    echo=print,
) -> dict:
    mode = str(mode).lower()
    if mode not in {"sample", "full"}:
        raise ValueError(f"Unsupported mode {mode!r}; expected 'sample' or 'full'.")

    source_dir = paths.data_dir(data_dir)
    main_path = hashing.require_file(source_dir / paths.MAIN_FILE)
    aux_path = hashing.require_file(source_dir / paths.AUX_FILE)

    echo(f"[1/6] Verifying inputs in {source_dir}")
    before = {
        "main": hashing.file_fingerprint(main_path),
        "aux": hashing.file_fingerprint(aux_path),
    }

    echo("[2/6] Reading data (mode = %s)" % mode)
    main_load = loading.read_main_csv(main_path, mode)
    aux_load = loading.read_aux_excel(aux_path, mode)

    echo("[3/6] Preparing frames and eligibility rules")
    main = prepare_main(main_load.frame)
    aux = prepare_aux(aux_load.frame)

    rq1 = eligibility.rq1_eligibility(main)
    rq1_scope = eligibility.scope_mask_main(main)
    rq1_valid = main.frame[rq1_scope & rq1.valid]

    rq1_scope_2016 = eligibility.scope_mask_main(main, year=schema.RQ1_ROBUSTNESS_YEAR)
    rq1_valid_2016 = main.frame[rq1_scope_2016 & rq1.valid]

    rq2_main = eligibility.rq2_eligibility(main, adr_rule="positive")
    rq2_sensitivity = eligibility.rq2_eligibility(main, adr_rule="non_negative")
    rq2_scope = _all_true(main.frame.index)
    rq2_valid = main.frame[rq2_main.valid]

    rq3 = eligibility.rq3_eligibility(aux)
    rq3_scope = _all_true(aux.frame.index)
    rq3_ratio_result = eligibility.rq3_ratio_eligibility(aux, rq3.valid)
    rq3_ratio_mask = rq3_ratio_result.valid
    rq3_valid = aux.frame[rq3.valid]
    rq3_ratio = aux.frame[rq3_ratio_mask]

    rq4_main = eligibility.rq4_main_eligibility(main)
    rq4_main_scope = _all_true(main.frame.index)
    rq4_main_valid = main.frame[rq4_main.valid]

    rq4_aux = eligibility.rq4_aux_eligibility(aux)
    rq4_aux_scope = _all_true(aux.frame.index)
    rq4_aux_valid = aux.frame[rq4_aux.valid]

    echo("[4/6] Computing tables")
    tables: dict[str, pd.DataFrame] = {}

    tables["rq1_status_counts"] = metrics.summarize_rq1_status(rq1_valid)
    rq1_table = metrics.summarize_rq1(rq1_valid)
    tables["rq1_lead_time_summary"] = rq1_table
    tables["rq1_hotel_difference"] = metrics.rq1_hotel_difference(rq1_table)
    rq1_table_2016 = metrics.summarize_rq1(rq1_valid_2016)
    tables["rq1_lead_time_summary_2016"] = rq1_table_2016
    tables["rq1_hotel_difference_2016"] = metrics.rq1_hotel_difference(rq1_table_2016)

    tables["rq2_month_summary"] = metrics.summarize_rq2_month(rq2_valid)
    tables["rq2_stay_summary"] = metrics.summarize_rq2_stay(rq2_valid)
    month_stay = metrics.summarize_rq2_month_stay(rq2_valid)
    tables["rq2_month_stay_summary"] = month_stay
    tables["rq2_same_condition_difference"] = metrics.summarize_rq2_same_condition(month_stay)
    tables["rq2_adr_sensitivity"] = metrics.summarize_rq2_adr_sensitivity(main)

    spending = metrics.summarize_rq3_groups(
        rq3_ratio, "spending_per_completed_booking"
    )
    spending.insert(0, "measure", "spending_per_completed_booking")
    spending["unit"] = schema.UNIT_EUR_PER_BOOKING
    share = metrics.summarize_rq3_groups(rq3_ratio, "non_lodging_share_pct")
    share.insert(0, "measure", "non_lodging_share_pct")
    share["unit"] = schema.UNIT_PERCENT
    tables["rq3_group_summary"] = pd.concat([spending, share], ignore_index=True)
    tables["rq3_overall_summary"] = metrics.summarize_rq3_overall(rq3_ratio)
    tables["rq3_history_summary"] = metrics.summarize_rq3_history(rq3_ratio)
    tables["rq3_profile_counts"] = metrics.summarize_rq3_counts(rq3_valid, rq3_ratio_mask)
    tables["rq3_room_nights_supplement"] = metrics.summarize_rq3_room_nights(rq3_ratio)

    main_channels = metrics.summarize_rq4_main(rq4_main_valid)
    main_pooled = metrics.summarize_rq4_main_pooled(rq4_main_valid)
    aux_channels = metrics.summarize_rq4_aux(rq4_aux_valid)
    tables["rq4_main_channel_summary"] = main_channels
    tables["rq4_main_pooled_summary"] = main_pooled
    tables["rq4_aux_channel_summary"] = aux_channels

    ranking_blocks = [
        metrics.rq4_rank_block(
            main_channels[main_channels["hotel"] == hotel],
            source="main (booking-weighted)",
            scope=hotel,
        )
        for hotel in schema.HOTEL_ORDER
    ]
    ranking_blocks.append(
        metrics.rq4_rank_block(
            main_pooled, source="main (booking-weighted)", scope="All hotels"
        )
    )
    ranking_blocks.append(
        metrics.rq4_rank_block(
            aux_channels, source="aux (profile-weighted)", scope="All profiles"
        )
    )
    tables["rq4_channel_ranking"] = pd.concat(ranking_blocks, ignore_index=True)

    echo("[5/6] Drawing F1–F8 and building audit tables")
    dirs = paths.ensure_mode_dirs(mode, output_root)
    figure_records = figures.render_figures(
        dirs["figures"],
        {
            "mode": mode,
            "rq1_status": tables["rq1_status_counts"],
            "rq1_lead": rq1_table,
            "rq2_month": tables["rq2_month_summary"],
            "rq2_valid": rq2_valid,
            "rq3_ratio": rq3_ratio,
            "rq4_main_valid": rq4_main_valid,
            "rq4_aux_valid": rq4_aux_valid,
        },
    )
    figure_index = pd.DataFrame(figure_records)

    main_missing = audit.column_missing_report(main_load.frame, paths.MAIN_FILE)
    aux_missing = audit.column_missing_report(aux_load.frame, paths.AUX_FILE)
    numeric_audit = pd.concat(
        [
            audit.numeric_audit_table(main.numeric_audits, paths.MAIN_FILE),
            audit.numeric_audit_table(aux.numeric_audits, paths.AUX_FILE),
        ],
        ignore_index=True,
    )
    identical = pd.concat(
        [
            audit.identical_row_summary(main_load.frame, paths.MAIN_FILE),
            audit.identical_row_summary(aux_load.frame, paths.AUX_FILE),
        ],
        ignore_index=True,
    )

    inventories = [
        audit.category_inventory(
            main_load.frame["hotel"], dataset=paths.MAIN_FILE, column="hotel"
        ),
        audit.category_inventory(
            main_load.frame["reservation_status"],
            dataset=paths.MAIN_FILE,
            column="reservation_status",
        ),
        audit.category_inventory(
            main_load.frame["market_segment"],
            dataset=paths.MAIN_FILE,
            column="market_segment",
        ),
        audit.category_inventory(
            main_load.frame["distribution_channel"],
            dataset=paths.MAIN_FILE,
            column="distribution_channel",
            normalised=main.frame["channel_unified"],
        ),
        audit.category_inventory(
            main_load.frame["arrival_date_month"],
            dataset=paths.MAIN_FILE,
            column="arrival_date_month",
        ),
        audit.category_inventory(
            aux_load.frame["DistributionChannel"],
            dataset=paths.AUX_FILE,
            column="DistributionChannel",
            normalised=aux.frame["channel_unified"],
        ),
    ]
    category_inventory = pd.concat(inventories, ignore_index=True)

    unmapped_records: list[dict] = []
    for label, rows in sorted(main.unmapped_months.items()):
        unmapped_records.append(
            {
                "dataset": paths.MAIN_FILE,
                "column": "arrival_date_month",
                "label": label,
                "rows": rows,
                "mapping": "none",
                "note": "month name not recognised; arrival date cannot be built",
            }
        )
    for label, rows in sorted(main.unmapped_hotels.items()):
        unmapped_records.append(
            {
                "dataset": paths.MAIN_FILE,
                "column": "hotel",
                "label": label,
                "rows": rows,
                "mapping": "none",
                "note": "not a recognised hotel label; excluded from hotel comparisons",
            }
        )
    for label, rows in sorted(main.unmapped_statuses.items()):
        unmapped_records.append(
            {
                "dataset": paths.MAIN_FILE,
                "column": "reservation_status",
                "label": label,
                "rows": rows,
                "mapping": "none",
                "note": "not a recognised final status; excluded from RQ1",
            }
        )
    for label, rows in sorted(main.unmapped_channels.items()):
        unmapped_records.append(
            {
                "dataset": paths.MAIN_FILE,
                "column": "distribution_channel",
                "label": label,
                "rows": rows,
                "mapping": "none",
                "note": "outside the fixed common-channel mapping; kept in this audit only",
            }
        )
    for label, rows in sorted(aux.unmapped_channels.items()):
        unmapped_records.append(
            {
                "dataset": paths.AUX_FILE,
                "column": "DistributionChannel",
                "label": label,
                "rows": rows,
                "mapping": "none",
                "note": "outside the fixed common-channel mapping; kept in this audit only",
            }
        )
    unmapped_labels = audit.unmapped_label_table(unmapped_records)

    logs = [
        eligibility.exclusion_log(
            rq="RQ1",
            dataset=paths.MAIN_FILE,
            input_rows=len(main_load.frame),
            candidate_mask=rq1_scope,
            result=rq1,
        ),
        eligibility.exclusion_log(
            rq="RQ1-2016",
            dataset=paths.MAIN_FILE,
            input_rows=len(main_load.frame),
            candidate_mask=rq1_scope_2016,
            result=rq1,
        ),
        eligibility.exclusion_log(
            rq="RQ2",
            dataset=paths.MAIN_FILE,
            input_rows=len(main_load.frame),
            candidate_mask=rq2_scope,
            result=rq2_main,
        ),
        eligibility.exclusion_log(
            rq="RQ2-adr-ge-0",
            dataset=paths.MAIN_FILE,
            input_rows=len(main_load.frame),
            candidate_mask=rq2_scope,
            result=rq2_sensitivity,
        ),
        eligibility.exclusion_log(
            rq="RQ3",
            dataset=paths.AUX_FILE,
            input_rows=len(aux_load.frame),
            candidate_mask=rq3_scope,
            result=rq3,
        ),
        # RQ3 has two nested populations: the base-eligible profiles above, and
        # the subset that can actually carry a spending ratio.  Both are logged
        # so the spending tables can never be read against the wrong denominator.
        eligibility.exclusion_log(
            rq="RQ3-ratios",
            dataset=paths.AUX_FILE,
            input_rows=len(aux_load.frame),
            candidate_mask=rq3.valid,
            result=rq3_ratio_result,
        ),
        eligibility.exclusion_log(
            rq="RQ4-main",
            dataset=paths.MAIN_FILE,
            input_rows=len(main_load.frame),
            candidate_mask=rq4_main_scope,
            result=rq4_main,
        ),
        eligibility.exclusion_log(
            rq="RQ4-aux",
            dataset=paths.AUX_FILE,
            input_rows=len(aux_load.frame),
            candidate_mask=rq4_aux_scope,
            result=rq4_aux,
        ),
    ]
    exclusion_log = pd.concat(logs, ignore_index=True)
    reconciliation = audit.rq_summary_matrix(logs)

    echo("[6/6] Writing outputs")
    written: list[str] = []

    for name, table in tables.items():
        path = dirs["tables"] / f"{name}.csv"
        writers.write_table(table, path, mode=mode)
        written.append(writers.relative_to(path, dirs["base"]))

    figure_index_path = dirs["figures"] / "figure_index.csv"
    writers.write_table(figure_index, figure_index_path, mode=mode)
    written.append(writers.relative_to(figure_index_path, dirs["base"]))
    for record in figure_records:
        written.append(writers.relative_to(dirs["figures"] / record["path"], dirs["base"]))

    audit_tables = {
        "main_column_missing": main_missing,
        "aux_column_missing": aux_missing,
        "numeric_audit": numeric_audit,
        "identical_rows": identical,
        "category_inventory": category_inventory,
        "unmapped_labels": unmapped_labels,
        "channel_mapping": audit.channel_mapping_reference(),
        "exclusion_log": exclusion_log,
        "rq_reconciliation": reconciliation,
    }
    for name, table in audit_tables.items():
        path = dirs["audit"] / f"{name}.csv"
        writers.write_table(table, path, mode=mode)
        written.append(writers.relative_to(path, dirs["base"]))

    quality_summary = {
        "mode": mode,
        "data_scope": writers.scope_label(mode),
        "main": {
            "rows_read": main_load.rows,
            "columns_read": main_load.columns,
            "windows": main_load.windows,
            "identical_rows": audit.identical_row_summary(
                main_load.frame, paths.MAIN_FILE
            ).to_dict(orient="records")[0],
            "arrival_date_coverage": audit.date_coverage(main.frame["arrival_date"]),
            "adr_extremes": audit.adr_extreme_profile(
                main.frame["adr_num"], main.frame["reservation_status"]
            ),
            "unmapped_labels": {
                "hotel": main.unmapped_hotels,
                "reservation_status": main.unmapped_statuses,
                "arrival_date_month": main.unmapped_months,
                "distribution_channel": main.unmapped_channels,
            },
        },
        "aux": {
            "rows_read": aux_load.rows,
            "columns_read": aux_load.columns,
            "sheet_name": aux_load.sheet_name,
            "identical_rows": audit.identical_row_summary(
                aux_load.frame, paths.AUX_FILE
            ).to_dict(orient="records")[0],
            "unmapped_labels": {"DistributionChannel": aux.unmapped_channels},
            "room_nights_available": aux.has_room_nights,
        },
        "rq_counts": {
            "rq1_valid": int(len(rq1_valid)),
            "rq1_valid_2016": int(len(rq1_valid_2016)),
            "rq2_valid": int(len(rq2_valid)),
            "rq2_valid_adr_ge_0": int(rq2_sensitivity.valid.sum()),
            "rq3_eligible": int(len(rq3_valid)),
            "rq3_with_ratio": int(len(rq3_ratio)),
            "rq4_main_valid": int(len(rq4_main_valid)),
            "rq4_aux_valid": int(len(rq4_aux_valid)),
        },
        "reconciliation": reconciliation.to_dict(orient="records"),
    }
    summary_path = dirs["audit"] / "data_quality_summary.json"
    writers.write_json(summary_path, quality_summary)
    written.append(writers.relative_to(summary_path, dirs["base"]))

    dictionary_frame = dictionary.data_dictionary()
    dict_csv = dirs["reports"] / "data_dictionary.csv"
    writers.write_table(dictionary_frame, dict_csv, mode=mode)
    written.append(writers.relative_to(dict_csv, dirs["base"]))
    dict_md = dirs["reports"] / "data_dictionary.md"
    dictionary_intro = (
        "Units, derivations and eligibility-relevant fields. Every row of every "
        "output table is traceable to one of these fields."
    )
    if mode == "sample":
        dictionary_intro += "\n\n" + reports.SAMPLE_BANNER
    writers.write_text(
        dict_md,
        dictionary.render_markdown(
            dictionary_frame,
            title="Data dictionary — hotel project",
            intro=dictionary_intro,
        ),
    )
    written.append(writers.relative_to(dict_md, dirs["base"]))

    after = {
        "main": hashing.file_fingerprint(main_path),
        "aux": hashing.file_fingerprint(aux_path),
    }
    unchanged = (
        before["main"]["sha256"] == after["main"]["sha256"]
        and before["aux"]["sha256"] == after["aux"]["sha256"]
    )

    # A changing input makes every number untraceable: the run is failed, not
    # merely flagged.  The outputs stay on disk as failure evidence and the CLI
    # exits non-zero.
    run_status = "completed" if unchanged else "failed"
    failure: dict | None = None
    if not unchanged:
        changed_inputs = {
            role: {
                "path": str(main_path if role == "main" else aux_path),
                "sha256_before": before[role]["sha256"],
                "sha256_after": after[role]["sha256"],
                "size_bytes_before": before[role]["size_bytes"],
                "size_bytes_after": after[role]["size_bytes"],
            }
            for role in ("main", "aux")
            if before[role]["sha256"] != after[role]["sha256"]
        }
        failure = {
            "code": "input_integrity",
            "message": (
                "an input file changed between the start and the end of the run; "
                "these outputs are failure evidence, not a valid baseline"
            ),
            "changed_inputs": changed_inputs,
            "outputs_are_valid": False,
        }

    warnings: list[str] = []
    if mode == "sample":
        warnings.append(
            "SAMPLE MODE: fixed, non-random windows; not population results."
        )
    if not unchanged:
        warnings.append(
            "CRITICAL: an input file changed while the run was in progress. "
            "The numbers may not correspond to the recorded SHA-256. "
            "Run status set to failed; outputs must not be used as a baseline."
        )
    if not aux.has_room_nights:
        warnings.append(
            "RoomNights column absent: the RQ3 room-nights supplement is unavailable."
        )
    if main.unmapped_channels:
        warnings.append(
            "Unmapped distribution_channel labels present: "
            + ", ".join(sorted(main.unmapped_channels))
        )
    if aux.unmapped_channels:
        warnings.append(
            "Unmapped DistributionChannel labels present: "
            + ", ".join(sorted(aux.unmapped_channels))
        )
    adr_profile = audit.adr_extreme_profile(main.frame["adr_num"], main.frame["reservation_status"])
    if adr_profile["count_above_1000"]:
        warnings.append(
            f"{adr_profile['count_above_1000']} booking(s) with ADR above 1 000 EUR "
            "were retained, not trimmed."
        )

    generated_at, utc_offset = manifest_mod.timestamp_now()

    # The Chinese factual draft is a full-mode deliverable only: the sample
    # windows are a feasibility extract and must not carry result sentences.
    # A failed run writes a failure notice in its place, so a draft that is
    # copied on its own can never look like a usable result.
    if mode == "full":
        draft_path = dirs["reports"] / "results_draft_zh.md"
        if run_status == "failed":
            draft_text = zh_report.build_failure_notice(
                mode=mode,
                generated_at=generated_at,
                failure=failure or {},
                stage=manifest_mod.CURRENT_STAGE,
            )
        else:
            draft_text = zh_report.build_results_draft(
                tables=tables,
                quality=quality_summary,
                reconciliation=reconciliation,
                generated_at=generated_at,
            )
        writers.write_text(draft_path, draft_text)
        written.append(writers.relative_to(draft_path, dirs["base"]))

    inputs_table = pd.DataFrame(
        [
            {
                "role": "main",
                "path": str(main_path),
                "size_bytes": before["main"]["size_bytes"],
                "sha256_before": before["main"]["sha256"],
                "sha256_after": after["main"]["sha256"],
                "unchanged": before["main"]["sha256"] == after["main"]["sha256"],
            },
            {
                "role": "aux",
                "path": str(aux_path),
                "size_bytes": before["aux"]["size_bytes"],
                "sha256_before": before["aux"]["sha256"],
                "sha256_after": after["aux"]["sha256"],
                "unchanged": before["aux"]["sha256"] == after["aux"]["sha256"],
            },
        ]
    )

    windows_table = pd.DataFrame(main_load.windows) if main_load.windows else pd.DataFrame(
        columns=["record_start", "requested_rows", "returned_rows"]
    )
    read_summary = pd.DataFrame(
        [
            {
                "dataset": paths.MAIN_FILE,
                "rows_read": main_load.rows,
                "columns_read": main_load.columns,
                "note": "four fixed row windows"
                if mode == "sample"
                else "whole file",
            },
            {
                "dataset": paths.AUX_FILE,
                "rows_read": aux_load.rows,
                "columns_read": aux_load.columns,
                "note": f"worksheet {aux_load.sheet_name!r}"
                + (f", first {schema.SAMPLE_AUX_ROWS} profiles" if mode == "sample" else ""),
            },
        ]
    )

    coverage = audit.date_coverage(main.frame["arrival_date"])
    date_rows = [
        {"item": "valid arrival dates", "value": coverage["valid_dates"]},
        {"item": "earliest arrival date", "value": coverage["min"]},
        {"item": "latest arrival date", "value": coverage["max"]},
    ]
    date_rows += [
        {"item": f"arrival year {year}", "value": count}
        for year, count in coverage["by_year"].items()
    ]
    date_coverage_table = pd.DataFrame(date_rows)

    adr_rows = [
        {"item": "positive ADR values", "value": adr_profile["positive_values"]},
        {"item": "minimum positive ADR", "value": adr_profile["min"]},
        {"item": "p99 ADR", "value": adr_profile["p99"]},
        {"item": "p99.9 ADR", "value": adr_profile["p999"]},
        {"item": "maximum ADR", "value": adr_profile["max"]},
        {"item": "bookings above 1 000 EUR", "value": adr_profile["count_above_1000"]},
        {"item": "bookings above 2 000 EUR", "value": adr_profile["count_above_2000"]},
        {"item": "action", "value": adr_profile.get("action_taken", "retained")},
    ]

    quality_report_path = dirs["reports"] / "quality_report.md"
    report_text = reports.build_quality_report(
        {
            "mode": mode,
            "stage": manifest_mod.CURRENT_STAGE,
            "status": run_status,
            "failure": failure,
            "generated_at": generated_at,
            "utc_offset": utc_offset,
            "inputs": inputs_table,
            "read_summary": read_summary,
            "windows": windows_table,
            "main_missing": main_missing,
            "aux_missing": aux_missing,
            "numeric_audit": numeric_audit,
            "identical_rows": identical,
            "category_inventory": category_inventory,
            "unmapped_labels": unmapped_labels,
            "channel_mapping": audit.channel_mapping_reference(),
            "date_coverage": date_coverage_table,
            "adr_profile": pd.DataFrame(adr_rows),
            "reconciliation": reconciliation,
            "exclusion_log": exclusion_log,
            "excluded_identifier_columns": aux_load.identifier_columns_excluded,
            "outputs": written + [writers.relative_to(quality_report_path, dirs["base"])],
            "warnings": warnings,
        }
    )
    writers.write_text(quality_report_path, report_text)
    written.append(writers.relative_to(quality_report_path, dirs["base"]))

    sampling_rule = (
        {
            "main": "fixed row windows read by record position",
            "main_windows": [
                {"record_start": start, "rows": length}
                for start, length in schema.SAMPLE_MAIN_WINDOWS
            ],
            "aux": f"first {schema.SAMPLE_AUX_ROWS} customer profiles of the selected worksheet",
            "random": False,
            "population_inference_allowed": False,
        }
        if mode == "sample"
        else {
            "main": "every row of the CSV",
            "aux": "every profile of the selected worksheet",
            "random": False,
            "population_inference_allowed": True,
        }
    )

    unexpected = [
        writers.relative_to(path, dirs["base"])
        for path in sorted(dirs["base"].rglob("*"))
        if path.is_file()
        and writers.relative_to(path, dirs["base"]) not in written
        and writers.relative_to(path, dirs["base"]) != "run_manifest.json"
    ]
    if unexpected:
        warnings.append(
            "This output directory contains file(s) this run did not produce "
            "(left over from an earlier version or added by hand): "
            + ", ".join(unexpected)
            + ". They are not part of the manifest and should not be read as current output."
        )

    manifest = manifest_mod.build_manifest(
        mode=mode,
        sampling_rule=sampling_rule,
        inputs=[
            {
                "role": "main",
                "path": str(main_path),
                "size_bytes": before["main"]["size_bytes"],
                "sha256_before": before["main"]["sha256"],
                "sha256_after": after["main"]["sha256"],
            },
            {
                "role": "aux",
                "path": str(aux_path),
                "size_bytes": before["aux"]["size_bytes"],
                "sha256_before": before["aux"]["sha256"],
                "sha256_after": after["aux"]["sha256"],
            },
        ],
        inputs_unchanged=unchanged,
        excel={
            "sheet_used": aux_load.sheet_name,
            "sheet_candidates": aux_load.sheet_candidates,
            "selection_rule": "exactly one worksheet must contain every required column",
            "identifier_columns_excluded": aux_load.identifier_columns_excluded,
        },
        rows={
            "main_rows_read": main_load.rows,
            "main_columns_read": main_load.columns,
            "aux_rows_read": aux_load.rows,
            "aux_columns_read": aux_load.columns,
        },
        outputs=written,
        warnings=warnings,
        status=run_status,
        failure=failure,
    )
    written.append("run_manifest.json")
    manifest["outputs"] = written
    manifest_path = dirs["base"] / "run_manifest.json"
    writers.write_json(manifest_path, manifest)

    if failure is not None:
        echo("")
        echo(
            "FAILED: input integrity check failed — outputs kept as failure "
            "evidence and marked as failed in run_manifest.json."
        )
        raise InputIntegrityError(failure["changed_inputs"])

    echo("")
    echo(f"Done. {len(written)} output file(s) under {dirs['base']}")
    echo(f"Outputs: {', '.join(written)}")
    return manifest
