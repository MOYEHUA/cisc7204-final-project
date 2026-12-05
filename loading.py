"""Read-only loading of both source files.

* The CSV is read as text so that parsing problems are counted instead of
  silently becoming NaN, and so that a value such as ``0123`` is not altered.
* The workbook is inspected sheet by sheet; exactly one worksheet containing
  every required column is accepted.  Zero or several candidates raise a
  message that lists each sheet and what it is missing.
* ``sample`` mode reads fixed row windows, never random rows; ``full`` mode
  reads everything.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import schema
from .errors import InputError, SchemaError, SheetSelectionError

CSV_ENCODING = "utf-8"


@dataclass
class MainLoadResult:
    frame: pd.DataFrame
    rows: int
    columns: int
    source: str
    windows: list[dict] = field(default_factory=list)


@dataclass
class AuxLoadResult:
    frame: pd.DataFrame
    rows: int
    columns: int
    source: str
    sheet_name: str
    sheet_candidates: list[dict] = field(default_factory=list)
    identifier_columns_excluded: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------
# Main CSV
# --------------------------------------------------------------------------


def read_main_csv(path: Path | str, mode: str) -> MainLoadResult:
    """Read the booking-level CSV as text without writing to it."""

    resolved = Path(path)
    if mode == "full":
        frame = pd.read_csv(resolved, dtype=str, encoding=CSV_ENCODING)
        result = MainLoadResult(
            frame=frame,
            rows=len(frame),
            columns=frame.shape[1],
            source=str(resolved),
            windows=[],
        )
    elif mode == "sample":
        windows: list[dict] = []
        parts: list[pd.DataFrame] = []
        for start, length in schema.SAMPLE_MAIN_WINDOWS:
            skip = range(1, start + 1) if start else None
            part = pd.read_csv(
                resolved,
                dtype=str,
                encoding=CSV_ENCODING,
                skiprows=skip,
                nrows=length,
            )
            windows.append(
                {
                    "record_start": start,
                    "requested_rows": length,
                    "returned_rows": int(len(part)),
                }
            )
            if not part.empty:
                parts.append(part)
        if not parts:
            raise InputError(
                f"{resolved}: none of the sampling windows returned data. "
                "Check that the file still contains at least 80,000 records."
            )
        frame = pd.concat(parts, ignore_index=True)
        result = MainLoadResult(
            frame=frame,
            rows=len(frame),
            columns=frame.shape[1],
            source=str(resolved),
            windows=windows,
        )
    else:  # pragma: no cover - guarded by the CLI
        raise ValueError(f"Unknown mode {mode!r}")

    if result.rows == 0:
        raise InputError(f"{resolved}: the file was read but contains no data rows.")
    missing = [c for c in schema.MAIN_REQUIRED_COLUMNS if c not in result.frame.columns]
    if missing:
        raise SchemaError(str(resolved), missing, list(result.frame.columns))
    return result


# --------------------------------------------------------------------------
# Auxiliary workbook
# --------------------------------------------------------------------------


def list_sheet_headers(path: Path | str) -> dict[str, list[str]]:
    """Read only the header row of every worksheet."""

    from openpyxl import load_workbook

    resolved = Path(path)
    try:
        workbook = load_workbook(resolved, read_only=True, data_only=True)
    except Exception as error:  # noqa: BLE001 - re-raised as a project error
        raise InputError(f"{resolved}: cannot be opened as an .xlsx workbook ({error})")
    try:
        headers: dict[str, list[str]] = {}
        for sheet in workbook.sheetnames:
            worksheet = workbook[sheet]
            first_row = next(worksheet.iter_rows(min_row=1, max_row=1, values_only=True), None)
            headers[sheet] = [
                str(value).strip() for value in (first_row or ()) if value is not None
            ]
        return headers
    finally:
        workbook.close()


def _sheet_candidates(headers: dict[str, list[str]]) -> list[dict]:
    required = list(schema.AUX_REQUIRED_COLUMNS)
    return [
        {
            "sheet": sheet,
            "column_count": len(columns),
            "present_required": [c for c in required if c in columns],
            "missing": [c for c in required if c not in columns],
            "usable": all(c in columns for c in required),
        }
        for sheet, columns in headers.items()
    ]


def _choose_sheet(path: Path, headers: dict[str, list[str]]) -> tuple[str, list[dict]]:
    if not headers:
        raise InputError(f"{path}: the workbook contains no worksheets.")
    candidates = _sheet_candidates(headers)
    usable = [c for c in candidates if c["usable"]]
    if len(usable) != 1:
        raise SheetSelectionError(str(path), candidates, list(schema.AUX_REQUIRED_COLUMNS))
    return usable[0]["sheet"], candidates


def select_aux_sheet(path: Path | str) -> tuple[str, list[dict]]:
    """Return the single worksheet that satisfies the required schema."""

    resolved = Path(path)
    return _choose_sheet(resolved, list_sheet_headers(resolved))


def read_aux_excel(path: Path | str, mode: str) -> AuxLoadResult:
    """Read the selected worksheet; sample mode keeps the first 2000 profiles.

    Identifier columns are excluded through ``usecols``, so they are not part
    of the frame this project ever holds; nothing here "drops them later".
    """

    resolved = Path(path)
    headers = list_sheet_headers(resolved)
    sheet_name, candidates = _choose_sheet(resolved, headers)
    available = headers[sheet_name]
    excluded = [c for c in schema.AUX_EXCLUDED_COLUMNS if c in available]
    read_columns = [c for c in available if c not in excluded]
    nrows = schema.SAMPLE_AUX_ROWS if mode == "sample" else None
    frame = pd.read_excel(
        resolved,
        sheet_name=sheet_name,
        dtype=str,
        nrows=nrows,
        usecols=read_columns,
        engine="openpyxl",
    )
    frame.columns = [str(column).strip() for column in frame.columns]
    if len(frame) == 0:
        raise InputError(f"{resolved} [{sheet_name}]: the sheet contains no data rows.")
    missing = [c for c in schema.AUX_REQUIRED_COLUMNS if c not in frame.columns]
    if missing:
        raise SchemaError(f"{resolved} [{sheet_name}]", missing, list(frame.columns))
    return AuxLoadResult(
        frame=frame,
        rows=len(frame),
        columns=frame.shape[1],
        source=str(resolved),
        sheet_name=sheet_name,
        sheet_candidates=candidates,
        identifier_columns_excluded=excluded,
    )
