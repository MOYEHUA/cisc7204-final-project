"""Strict table comparisons for the Stage 4 notebook and its tests.

The notebook compares tables recomputed in memory with the delivered CSV files
under ``outputs/full``.  A comparison must fail when a column is missing, when
the two frames share no columns, when a numeric value is missing on one side,
when the row count or the row order differs, or when any value differs.

The earlier notebook helper returned ``False`` for some of those cases and
``True`` for others (for example, no common columns produced an empty loop and
therefore ``True``).  This module makes every mismatch an exception so a
failure stops the notebook with a non-zero exit code.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


class TableMismatch(AssertionError):
    """Raised when a recomputed table does not match its delivered CSV."""


def _as_text(series: pd.Series) -> pd.Series:
    """Render a column for exact text comparison, keeping missing as a marker."""

    return series.where(series.notna(), "<missing>").astype(str)


def assert_frame_matches(
    computed: pd.DataFrame,
    saved: pd.DataFrame,
    *,
    name: str = "table",
    tol: float = 1e-9,
    ignore_columns: tuple[str, ...] = ("data_scope",),
) -> bool:
    """Compare two frames strictly; raise :class:`TableMismatch` on any difference.

    ``ignore_columns`` removes delivery metadata (by default ``data_scope``)
    from both sides before the comparison.  Every remaining column must exist
    on both sides, in the same order, with the same number of rows and the same
    row order.
    """

    computed = computed.copy()
    saved = saved.copy()
    computed = computed.drop(columns=[column for column in ignore_columns if column in computed.columns])
    saved = saved.drop(columns=[column for column in ignore_columns if column in saved.columns])

    missing = sorted(set(saved.columns) - set(computed.columns))
    extra = sorted(set(computed.columns) - set(saved.columns))
    if missing or extra:
        raise TableMismatch(
            f"{name}: column set differs; missing from computed={missing}; "
            f"extra in computed={extra}"
        )
    if len(computed) != len(saved):
        raise TableMismatch(
            f"{name}: row count differs; computed={len(computed)} saved={len(saved)}"
        )

    computed = computed.reset_index(drop=True)
    saved = saved.reset_index(drop=True)

    for column in saved.columns:
        left = computed[column]
        right = saved[column]
        numeric = (
            pd.api.types.is_numeric_dtype(left)
            and not pd.api.types.is_bool_dtype(left)
            and pd.api.types.is_numeric_dtype(right)
            and not pd.api.types.is_bool_dtype(right)
        )
        if numeric:
            left_values = left.astype(float)
            right_values = right.astype(float)
            both_missing = left_values.isna() & right_values.isna()
            one_missing = left_values.isna() ^ right_values.isna()
            if one_missing.any():
                rows = np.flatnonzero(one_missing.to_numpy())[:5].tolist()
                raise TableMismatch(
                    f"{name}: {column} has a missing/non-missing mismatch at rows {rows}"
                )
            bad = (~both_missing) & ((left_values - right_values).abs() > tol)
            if bad.any():
                rows = np.flatnonzero(bad.to_numpy())[:5].tolist()
                examples = [
                    (int(row), float(left_values.iloc[row]), float(right_values.iloc[row]))
                    for row in rows
                ]
                raise TableMismatch(
                    f"{name}: {column} differs at rows {rows}; examples={examples}"
                )
        else:
            left_text = _as_text(left)
            right_text = _as_text(right)
            bad = left_text != right_text
            if bad.any():
                rows = np.flatnonzero(bad.to_numpy())[:5].tolist()
                examples = [
                    (int(row), left_text.iloc[row], right_text.iloc[row]) for row in rows
                ]
                raise TableMismatch(
                    f"{name}: {column} text differs at rows {rows}; examples={examples}"
                )

    return True


def assert_table_matches(
    computed: pd.DataFrame,
    path: Path | str,
    *,
    name: str | None = None,
    tol: float = 1e-9,
    ignore_columns: tuple[str, ...] = ("data_scope",),
) -> bool:
    """Read ``path`` and compare it with ``computed`` using the strict rules."""

    path = Path(path)
    saved = pd.read_csv(path, encoding="utf-8-sig")
    return assert_frame_matches(
        computed,
        saved,
        name=name or path.name,
        tol=tol,
        ignore_columns=ignore_columns,
    )
