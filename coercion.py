"""Strict numeric conversion with an audit trail.

Values that cannot be parsed and infinite values are counted separately, and
callers decide what to do with them.  Illegal counts are never truncated or
rounded into shape here: they stay invalid and the eligibility rules exclude
them explicitly.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class NumericAudit:
    """One record per converted column."""

    column: str
    rows: int
    non_null: int
    unparseable: int
    infinite: int
    negative: int
    zero: int
    non_integer: int

    def as_dict(self) -> dict:
        return asdict(self)


def as_text(series: pd.Series) -> pd.Series:
    """Normalised text view used for parsing and for category inventories."""

    text = series.astype("string")
    text = text.str.strip()
    return text.mask(text == "")


def coerce_numeric(
    series: pd.Series,
    *,
    column: str,
    integer_like: bool = False,
) -> tuple[pd.Series, NumericAudit]:
    """Convert a column to float64 and report exactly what was not usable.

    ``integer_like`` only adds the ``non_integer`` counter; it never repairs a
    value.  Infinite values are kept in the returned series so the audit can
    report them, and eligibility rules exclude them through ``np.isfinite``.
    """

    text = as_text(series)
    non_null = text.notna()
    numeric = pd.to_numeric(text, errors="coerce").astype("float64")

    finite = np.isfinite(numeric)
    infinite = numeric.notna() & ~finite
    unparseable = non_null & numeric.isna()
    non_integer = 0
    if integer_like:
        non_integer = int((finite & (np.mod(numeric, 1) != 0)).sum())

    audit = NumericAudit(
        column=column,
        rows=int(len(numeric)),
        non_null=int(non_null.sum()),
        unparseable=int(unparseable.sum()),
        infinite=int(infinite.sum()),
        negative=int((finite & (numeric < 0)).sum()),
        zero=int((finite & (numeric == 0)).sum()),
        non_integer=non_integer,
    )
    return numeric, audit


def is_valid_count(values: pd.Series) -> pd.Series:
    """Finite, non-negative and whole number — the rule for counts and nights."""

    finite = values.notna() & np.isfinite(values)
    whole = finite & (np.mod(values, 1) == 0)
    return whole & (values >= 0)


def is_finite_non_negative(values: pd.Series) -> pd.Series:
    """Finite and >= 0 — the rule for money and average lead time."""

    finite = values.notna() & np.isfinite(values)
    return finite & (values >= 0)


def is_finite_positive(values: pd.Series) -> pd.Series:
    finite = values.notna() & np.isfinite(values)
    return finite & (values > 0)


def safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """Element-wise division that yields NaN (never 0% or infinity) on 0/0."""

    result = numerator.astype("float64") / denominator.astype("float64")
    result = result.where(denominator != 0)
    result = result.replace([np.inf, -np.inf], np.nan)
    return result
