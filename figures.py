"""F1–F8 static figures (300 dpi PNG, English labels, fixed ids).

Every figure is drawn from the same tables the CLI writes, so a figure can
always be checked against a CSV.  Rules enforced here:

* the id (F1 … F8) is stable and appears in the file name, the title and
  ``figures/figure_index.csv``;
* axes carry units, the y axis starts at a declared value and is never trimmed
  to make a pattern look sharper;
* box plots hide the outlier markers, the caption says so, and every eligible
  value still enters the quartiles;
* a figure with no eligible observation still gets its id and a plain
  "No eligible observations" panel — a distribution is never faked;
* sample-mode figures carry the SAMPLE marker on the canvas itself.

The layout is explicit rather than automatic: a fixed title band, a fixed
footer band and a legend inside the axes keep titles, tick labels and notes
from overlapping.
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import StrMethodFormatter  # noqa: E402

from . import schema  # noqa: E402

HOTEL_COLORS = {schema.HOTEL_CITY: "#2c6fbb", schema.HOTEL_RESORT: "#c46a1b"}
GROUP_COLORS = {schema.STAY_GROUP_ONCE: "#2c6fbb", schema.STAY_GROUP_REPEAT: "#c46a1b"}
STATUS_COLORS = {
    schema.STATUS_CHECK_OUT: "#4d7f4d",
    schema.STATUS_CANCELED: "#b23b3b",
    schema.STATUS_NO_SHOW: "#e0a33a",
}
CHANNEL_COLORS = {
    schema.CHANNEL_DIRECT: "#2c6fbb",
    schema.CHANNEL_AGENT: "#c46a1b",
    schema.CHANNEL_CORPORATE: "#4d7f4d",
}

SAMPLE_LABEL = schema.DATA_SCOPE_SAMPLE
HIDDEN_OUTLIERS_NOTE = "Outlier markers hidden; all eligible values retained"
GRID_COLOR = "#d9d9d9"
NOTE_COLOR = "#555555"


def _style() -> None:
    plt.rcParams.update(
        {
            "savefig.dpi": 300,
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.titlepad": 10,
            "axes.labelsize": 9,
            "axes.edgecolor": "#4d4d4d",
            "axes.grid": True,
            "grid.color": GRID_COLOR,
            "grid.linewidth": 0.6,
            "axes.axisbelow": True,
            "legend.frameon": False,
            "legend.fontsize": 8,
        }
    )


def _figure(width: float, height: float, *, bottom: float = 0.22, left: float = 0.10):
    fig, ax = plt.subplots(figsize=(width, height))
    fig.subplots_adjust(left=left, right=0.98, top=0.86, bottom=bottom)
    return fig, ax


def _footer(fig, *, text: str, mode: str, width: int = 110) -> None:
    wrapped = textwrap.fill(text, width=width)
    fig.text(
        0.012,
        0.012,
        wrapped,
        ha="left",
        va="bottom",
        fontsize=6.4,
        color=NOTE_COLOR,
        linespacing=1.35,
    )
    if mode == "sample":
        fig.text(
            0.5,
            0.982,
            SAMPLE_LABEL,
            ha="center",
            va="top",
            fontsize=9,
            fontweight="bold",
            color="#b30000",
        )


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300, facecolor="white")
    plt.close(fig)
    return path


def _export_context(fig, text: str | None) -> None:
    """Embed application selection context; leave fixed CLI figures unchanged."""
    if text:
        fig.text(0.012, 0.99, textwrap.fill("Current filters: " + text, width=110),
                 ha="left", va="top", fontsize=6.2, color=NOTE_COLOR, linespacing=1.2)


def _legend(ax, handles, *, outside: bool, title: str | None, loc: str, ncol: int, right: float = 0.80):
    """Place a legend inside the axes (default) or outside on the right.

    The outside layout is used by the app's PNG export: a filtered, small-n
    selection can put a median inside the legend box, so the legend is moved
    off the plotting area entirely.
    """

    if not outside:
        if handles is None:
            ax.legend(title=title, loc=loc, ncol=ncol)
        else:
            ax.legend(handles=handles, title=title, loc=loc, ncol=ncol)
        return
    figure = ax.figure
    figure.subplots_adjust(right=right)
    if handles is None:
        handles, labels = ax.get_legend_handles_labels()
    else:
        labels = [patch.get_label() for patch in handles]
    figure.legend(
        handles,
        labels,
        title=title,
        loc="center left",
        bbox_to_anchor=(right + 0.01, 0.5),
        frameon=False,
        fontsize=8,
    )


def _empty_panel(ax, message: str = "No eligible observations") -> None:
    ax.text(0.5, 0.5, message, ha="center", va="center", fontsize=10, color="#777777")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)


def _thousands(value: float) -> str:
    return f"{int(round(value)):,}"


def _clean(ax) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


# --------------------------------------------------------------------------
# F1 — final status counts per hotel
# --------------------------------------------------------------------------


def figure_f1(
    status_table: pd.DataFrame, path: Path, *, mode: str, legend_outside: bool = False
) -> Path:
    fig, ax = _figure(7.4, 4.4, bottom=0.24, left=0.13)
    hotels = [h for h in schema.HOTEL_ORDER if h in set(status_table["hotel"])] if not status_table.empty else []
    if not hotels or status_table["n"].sum() == 0:
        _empty_panel(ax)
        ax.set_title("F1 — Final status counts by hotel")
    else:
        width = 0.26
        columns = {
            schema.STATUS_CHECK_OUT: "check_out",
            schema.STATUS_CANCELED: "canceled",
            schema.STATUS_NO_SHOW: "no_show",
        }
        offsets = {status: (index - 1) * width for index, status in enumerate(schema.STATUS_ORDER)}
        highest = 0.0
        for hotel_index, hotel in enumerate(hotels):
            row = status_table[status_table["hotel"] == hotel].iloc[0]
            highest = max(highest, float(row["n"]))
            for status in schema.STATUS_ORDER:
                height = float(row[columns[status]])
                bar = ax.bar(
                    hotel_index + offsets[status],
                    height,
                    width=width,
                    color=STATUS_COLORS[status],
                    edgecolor="white",
                    linewidth=0.6,
                )
                ax.bar_label(bar, labels=[_thousands(height)], padding=2, fontsize=7)
            ax.annotate(
                f"n = {_thousands(row['n'])}\ncancel {row['cancel_rate_pct']:.2f} %"
                f"\nno-show {row['no_show_rate_pct']:.2f} %",
                xy=(hotel_index, float(row["n"])),
                xytext=(0, 16),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7,
                color="#333333",
                linespacing=1.25,
            )
        ax.set_xticks(range(len(hotels)))
        ax.set_xticklabels(hotels)
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        ax.set_ylabel("Bookings (count)")
        ax.set_ylim(0, highest * 1.38)
        ax.set_title("F1 — Final status counts by hotel (recognised states only)")
        handles = [Patch(facecolor=STATUS_COLORS[s], edgecolor="white", label=s) for s in schema.STATUS_ORDER]
        _legend(ax, handles, outside=legend_outside, title="Final status", loc="upper right", ncol=1)
        _clean(ax)
    _footer(
        fig,
        text=(
            "Denominator: bookings whose final status is Canceled, Check-Out or No-Show. "
            "is_canceled is not used as the cancellation numerator because it also counts no-shows. "
            "Source: hotel_bookings.csv."
        ),
        mode=mode,
    )
    return _save(fig, path)


# --------------------------------------------------------------------------
# F2 — cancellation proportion by lead-time bucket
# --------------------------------------------------------------------------


def figure_f2(
    lead_table: pd.DataFrame, path: Path, *, mode: str, legend_outside: bool = False,
    export_filter: str | None = None,
) -> Path:
    fig, ax = _figure(7.8, 4.5, bottom=0.27)
    _export_context(fig, export_filter)
    hotels = [h for h in schema.HOTEL_ORDER if h in set(lead_table["hotel"])] if not lead_table.empty else []
    if not hotels or lead_table["n"].sum() == 0:
        _empty_panel(ax)
        ax.set_title("F2 — Cancellation proportion by booking lead time")
    else:
        width = 0.38
        positions = np.arange(len(schema.LEAD_TIME_LABELS))
        for hotel_index, hotel in enumerate(hotels):
            subset = (
                lead_table[lead_table["hotel"] == hotel]
                .set_index("lead_time_bucket")
                .reindex(schema.LEAD_TIME_LABELS)
            )
            values = subset["cancel_rate_pct"].astype(float).to_numpy()
            ax.bar(
                positions + (hotel_index - 0.5) * width,
                values,
                width=width,
                color=HOTEL_COLORS[hotel],
                label=hotel,
                edgecolor="white",
                linewidth=0.6,
            )
            for x, value in zip(positions + (hotel_index - 0.5) * width, values):
                if np.isfinite(value):
                    ax.annotate(
                        f"{value:.1f} %",
                        xy=(x, value),
                        xytext=(0, 3),
                        textcoords="offset points",
                        ha="center",
                        va="bottom",
                        fontsize=6.6,
                        color="#333333",
                    )
        ax.set_xticks(positions)
        ax.set_xticklabels(schema.LEAD_TIME_LABELS)
        ax.set_xlabel("Booking lead time (days, inclusive bucket edges)")
        ax.set_ylabel("Cancelled bookings (%)")
        ax.set_ylim(0, 108)
        ax.set_title("F2 — Cancellation proportion by lead-time bucket and hotel")
        _legend(ax, None, outside=legend_outside, title="Hotel", loc="upper left", ncol=1)
        _clean(ax)
    _footer(
        fig,
        text=(
            "Rates use the three recognised final states as the denominator; the no-show share is a "
            "separate column in rq1_lead_time_summary.csv, where every bucket's n and small_n flag are "
            "also listed. Source: hotel_bookings.csv."
        ),
        mode=mode,
    )
    return _save(fig, path)


# --------------------------------------------------------------------------
# F3 — monthly median ADR, 2016
# --------------------------------------------------------------------------


def figure_f3(
    month_table: pd.DataFrame,
    path: Path,
    *,
    mode: str,
    adr_rule: str = "positive",
    legend_outside: bool = False,
) -> Path:
    fig, ax = _figure(8.0, 4.4, bottom=0.22)
    hotels = [h for h in schema.HOTEL_ORDER if h in set(month_table["hotel"])] if not month_table.empty else []
    if not hotels or month_table["n"].sum() == 0:
        _empty_panel(ax)
        ax.set_title("F3 — Monthly median ADR, 2016")
    else:
        months = list(range(1, 13))
        covered = {hotel: set() for hotel in hotels}
        for hotel in hotels:
            subset = (
                month_table[month_table["hotel"] == hotel]
                .set_index("arr_month_num")
                .reindex(months)
            )
            values = subset["median"].astype(float).to_numpy()
            covered[hotel] = {month for month, value in zip(months, values) if np.isfinite(value)}
            ax.plot(
                months,
                values,
                marker="o",
                markersize=4.5,
                linewidth=1.8,
                color=HOTEL_COLORS[hotel],
                label=hotel,
            )
        # A gap in one line already shows that hotel has no eligible booking in
        # that month; annotate only months where no hotel has any, so the note
        # is never printed twice on top of itself.
        for month in months:
            if not any(month in covered[hotel] for hotel in hotels):
                ax.annotate(
                    "no data",
                    xy=(month, 0),
                    xytext=(0, 6),
                    textcoords="offset points",
                    ha="center",
                    fontsize=6.5,
                    color="#999999",
                )
        ax.set_xticks(months)
        ax.set_xticklabels([str(month) for month in months])
        ax.set_xlim(0.5, 12.5)
        ax.set_ylim(bottom=0)
        ax.set_xlabel("Arrival month (1 = January … 12 = December)")
        ax.set_ylabel("Median ADR (EUR per night)")
        ax.set_title("F3 — Monthly median ADR by hotel, 2016 Check-Out bookings")
        _legend(ax, None, outside=legend_outside, title="Hotel", loc="upper left", ncol=2)
        _clean(ax)
    _footer(
        fig,
        text=(
            "2016 only. A month without eligible bookings is left empty (annotated 'no data') and is "
            "never drawn as 0. Monthly n for each hotel is listed in tables/rq2_month_summary.csv. "
            + ("ADR >= 0 (sensitivity rule). " if adr_rule == "non_negative" else "")
            + "ADR is an average daily rate per night, not cumulative spending. Source: hotel_bookings.csv."
        ),
        mode=mode,
    )
    return _save(fig, path)


# --------------------------------------------------------------------------
# Box plots (F4–F8)
# --------------------------------------------------------------------------


def _boxes(ax, entries, positions, *, width: float) -> None:
    for position, entry in zip(positions, entries):
        _label, _group, values, colour = entry
        if values.size == 0:
            continue
        box = ax.boxplot(
            [values],
            positions=[position],
            widths=width,
            patch_artist=True,
            showfliers=False,
            whis=1.5,
            manage_ticks=False,
        )
        for patch in box["boxes"]:
            patch.set_facecolor(colour)
            patch.set_alpha(0.8)
            patch.set_edgecolor("#333333")
            patch.set_linewidth(0.8)
        for median in box["medians"]:
            median.set_color("#111111")
            median.set_linewidth(1.4)
        for element in ("whiskers", "caps"):
            for line in box[element]:
                line.set_color("#333333")
                line.set_linewidth(0.8)


def _stay_label(nights: float) -> str | None:
    if not np.isfinite(nights):
        return None
    for label, low, high in schema.STAY_BUCKETS:
        if high is None and nights >= low:
            return label
        if high is not None and low <= nights <= high:
            return label
    return None


def _whisker_top(values: np.ndarray) -> float:
    """Upper whisker that matplotlib would draw (Q3 + 1.5 x IQR, capped)."""

    if values.size == 0:
        return 0.0
    q1, q3 = np.quantile(values, 0.25), np.quantile(values, 0.75)
    return float(min(values.max(), q3 + 1.5 * (q3 - q1)))


def _finite(values) -> np.ndarray:
    array = np.asarray(values, dtype="float64")
    return array[np.isfinite(array)]


def figure_f4(
    frame: pd.DataFrame,
    path: Path,
    *,
    mode: str,
    month: int | None = None,
    adr_rule: str = "positive",
    stay_bucket: str | None = None,
    legend_outside: bool = False,
    export_filter: str | None = None,
) -> Path:
    """ADR by length-of-stay group, one box pair per group (2016)."""

    fig, ax = _figure(7.8, 4.5, bottom=0.30)
    _export_context(fig, export_filter)
    working = frame
    if month is not None:
        working = frame[frame["arr_month_num"].round() == month]
    working = working.assign(stay_bucket=working["total_nights"].map(_stay_label))

    usable = working[working["stay_bucket"].isin(schema.STAY_LABELS)]
    if usable.empty:
        _empty_panel(ax)
        ax.set_title("F4 — ADR by length-of-stay group")
    else:
        entries, positions, ticks, ticklabels = [], [], [], []
        for group_index, label in enumerate(schema.STAY_LABELS):
            subset = usable[usable["stay_bucket"] == label]
            city_n = int((subset["hotel"] == schema.HOTEL_CITY).sum())
            resort_n = int((subset["hotel"] == schema.HOTEL_RESORT).sum())
            positions.append(group_index - 0.17)
            entries.append((f"{label} — City", label, _finite(subset.loc[subset["hotel"] == schema.HOTEL_CITY, "adr_num"]), HOTEL_COLORS[schema.HOTEL_CITY]))
            positions.append(group_index + 0.17)
            entries.append((f"{label} — Resort", label, _finite(subset.loc[subset["hotel"] == schema.HOTEL_RESORT, "adr_num"]), HOTEL_COLORS[schema.HOTEL_RESORT]))
            ticks.append(group_index)
            ticklabels.append(f"{label}\nCity {city_n:,} · Resort {resort_n:,}")
        _boxes(ax, entries, positions, width=0.3)
        ax.set_xticks(ticks)
        ax.set_xticklabels(ticklabels)
        top = max(_whisker_top(entry[2]) for entry in entries)
        ax.set_ylim(0, top * 1.18)
        ax.set_xlabel("Length of stay (nights) — n per hotel")
        ax.set_ylabel("ADR (EUR per night)")
        suffix = "" if month is None else f" — arrival month {month}"
        ax.set_title(f"F4 — ADR by length-of-stay group and hotel, 2016{suffix}")
        if stay_bucket is not None:
            ax.set_title(f"F4 — ADR, {stay_bucket} nights, 2016{suffix}")
        handles = [Patch(facecolor=HOTEL_COLORS[h], edgecolor="#333333", label=h) for h in schema.HOTEL_ORDER]
        _legend(ax, handles, outside=legend_outside, title="Hotel", loc="upper right", ncol=1)
        _clean(ax)
    _footer(
        fig,
        text=(
            "2016 Check-Out bookings with "
            + ("ADR >= 0 (sensitivity rule). " if adr_rule == "non_negative" else "ADR > 0. ")
            + "The y axis starts at 0 and every drawn whisker is "
            "visible in full; the box is Q1–Q3 with the median and the whiskers extend to the most "
            "extreme observation within 1.5 x IQR. "
            f"{HIDDEN_OUTLIERS_NOTE}. Per-hotel medians and quartiles: rq2_stay_summary.csv. "
            "Source: hotel_bookings.csv."
        ),
        mode=mode,
    )
    return _save(fig, path)


def figure_f5(
    frame: pd.DataFrame, path: Path, *, mode: str, legend_outside: bool = False,
    export_filter: str | None = None,
) -> Path:
    fig, ax = _figure(6.6, 4.3, bottom=0.30, left=0.15)
    _export_context(fig, export_filter)
    if export_filter is not None:
        # A single selected group may leave the other tick at the autoscale
        # boundary, clipping its label. Keep both displayed groups inside.
        ax.set_xlim(-0.5, len(schema.STAY_GROUP_ORDER) - 0.5)
    entries, positions, ticks, labels = [], [], [], []
    for index, group in enumerate(schema.STAY_GROUP_ORDER):
        values = _finite(frame.loc[frame["stay_group"] == group, "spending_per_completed_booking"])
        entries.append((group, group, values, GROUP_COLORS[group]))
        positions.append(index)
        ticks.append(index)
        labels.append(f"{group}\nn={values.size:,}")
    if all(values.size == 0 for _, _, values, _ in entries):
        _empty_panel(ax)
        ax.set_title("F5 — Spending per completed booking")
    else:
        _boxes(ax, entries, positions, width=0.45)
        ax.set_xticks(ticks)
        ax.set_xticklabels(labels)
        ax.set_ylim(bottom=0)
        ax.set_ylabel("Spending per completed booking (EUR)")
        ax.set_xlabel("Completed bookings per profile")
        ax.set_title("F5 — Spending per completed booking by stay group")
        _clean(ax)
    _footer(
        fig,
        text=(
            "Per customer profile: (LodgingRevenue + OtherRevenue) / BookingsCheckedIn. Profiles with "
            "0 completed bookings or 0 total spending have no ratio and are excluded. "
            f"{HIDDEN_OUTLIERS_NOTE}. Source: HotelCustomersDataset.xlsx."
        ),
        mode=mode,
    )
    return _save(fig, path)


def figure_f6(
    frame: pd.DataFrame, path: Path, *, mode: str, legend_outside: bool = False
) -> Path:
    fig, ax = _figure(6.6, 4.3, bottom=0.30, left=0.15)
    entries, positions, ticks, labels = [], [], [], []
    for index, group in enumerate(schema.STAY_GROUP_ORDER):
        values = _finite(frame.loc[frame["stay_group"] == group, "non_lodging_share_pct"])
        entries.append((group, group, values, GROUP_COLORS[group]))
        positions.append(index)
        ticks.append(index)
        labels.append(f"{group}\nn={values.size:,}")
    if all(values.size == 0 for _, _, values, _ in entries):
        _empty_panel(ax)
        ax.set_title("F6 — Non-lodging spending share")
    else:
        _boxes(ax, entries, positions, width=0.45)
        ax.set_xticks(ticks)
        ax.set_xticklabels(labels)
        ax.set_ylim(0, 105)
        ax.set_ylabel("Non-lodging share of total spending (%)")
        ax.set_xlabel("Completed bookings per profile")
        ax.set_title("F6 — Non-lodging spending share by stay group")
        _clean(ax)
    _footer(
        fig,
        text=(
            "Per customer profile: OtherRevenue / (LodgingRevenue + OtherRevenue) x 100. Only profiles "
            "with positive total spending have a defined share. "
            f"{HIDDEN_OUTLIERS_NOTE}. Source: HotelCustomersDataset.xlsx."
        ),
        mode=mode,
    )
    return _save(fig, path)


def figure_f7(
    frame: pd.DataFrame,
    path: Path,
    *,
    mode: str,
    year: int | None = None,
    legend_outside: bool = False,
    export_filter: str | None = None,
) -> Path:
    fig, ax = _figure(8.0, 4.5, bottom=0.28)
    _export_context(fig, export_filter)
    channels = [c for c in schema.CHANNEL_ORDER if (frame["channel_unified"] == c).any()] if not frame.empty else []
    if not channels:
        _empty_panel(ax)
        ax.set_title("F7 — Lead time by booking channel")
    else:
        entries, positions, ticks, ticklabels = [], [], [], []
        for index, channel in enumerate(channels):
            subset = frame[frame["channel_unified"] == channel]
            city_n = int((subset["hotel"] == schema.HOTEL_CITY).sum())
            resort_n = int((subset["hotel"] == schema.HOTEL_RESORT).sum())
            positions.append(index - 0.17)
            entries.append((
                f"{channel} — City",
                channel,
                _finite(subset.loc[subset["hotel"] == schema.HOTEL_CITY, "lead_time_num"]),
                HOTEL_COLORS[schema.HOTEL_CITY],
            ))
            positions.append(index + 0.17)
            entries.append((
                f"{channel} — Resort",
                channel,
                _finite(subset.loc[subset["hotel"] == schema.HOTEL_RESORT, "lead_time_num"]),
                HOTEL_COLORS[schema.HOTEL_RESORT],
            ))
            ticks.append(index)
            ticklabels.append(f"{channel}\nCity {city_n:,} · Resort {resort_n:,}")
        _boxes(ax, entries, positions, width=0.3)
        ax.set_xticks(ticks)
        ax.set_xticklabels(ticklabels)
        top = max(_whisker_top(entry[2]) for entry in entries)
        ax.set_ylim(0, top * 1.18)
        ax.set_xlabel("Unified booking channel")
        ax.set_ylabel("Booking lead time (days)")
        period = "all years" if year is None else f"arrival year {year}"
        ax.set_title(f"F7 — Lead time by common channel and hotel (booking-weighted, {period})")
        handles = [Patch(facecolor=HOTEL_COLORS[h], edgecolor="#333333", label=h) for h in schema.HOTEL_ORDER]
        _legend(ax, handles, outside=legend_outside, title="Hotel", loc="upper right", ncol=1)
        _clean(ax)
    _footer(
        fig,
        text=(
            "One observation = one booking, so the box is the booking-weighted lead-time distribution. "
            + ("" if year is None else f"Arrival year filter: {year}. ")
            + "Unmapped channels are excluded and listed in unmapped_labels.csv. "
            f"{HIDDEN_OUTLIERS_NOTE}. Source: hotel_bookings.csv."
        ),
        mode=mode,
    )
    return _save(fig, path)


def figure_f8(
    frame: pd.DataFrame,
    path: Path,
    *,
    mode: str,
    legend_outside: bool = False,
) -> Path:
    fig, ax = _figure(6.8, 4.3, bottom=0.28, left=0.13)
    channels = [c for c in schema.CHANNEL_ORDER if (frame["channel_unified"] == c).any()] if not frame.empty else []
    if not channels:
        _empty_panel(ax)
        ax.set_title("F8 — Average lead time by customer channel")
    else:
        entries, positions, labels = [], [], []
        for index, channel in enumerate(channels):
            values = _finite(frame.loc[frame["channel_unified"] == channel, "AverageLeadTime_num"])
            entries.append((channel, channel, values, CHANNEL_COLORS[channel]))
            positions.append(index)
            labels.append(f"{channel}\nn={values.size:,}")
        _boxes(ax, entries, positions, width=0.5)
        ax.set_xticks(positions)
        ax.set_xticklabels(labels)
        ax.set_ylim(bottom=0)
        ax.set_xlabel("Unified customer channel")
        ax.set_ylabel("Average booking lead time (days)")
        ax.set_title("F8 — Average lead time by customer channel (profile-weighted)")
        _clean(ax)
    _footer(
        fig,
        text=(
            "One observation = one customer profile; AverageLeadTime is the average over that profile's "
            "history. A 0-day value with booking activity is valid. "
            f"{HIDDEN_OUTLIERS_NOTE}. Source: HotelCustomersDataset.xlsx."
        ),
        mode=mode,
    )
    return _save(fig, path)


# --------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------

FIGURE_SPECS = (
    {"id": "F1", "file": "F1_status_counts.png", "title": "Final status counts by hotel", "source_table": "tables/rq1_status_counts.csv"},
    {"id": "F2", "file": "F2_cancel_rate_by_lead_time.png", "title": "Cancellation proportion by lead-time bucket", "source_table": "tables/rq1_lead_time_summary.csv"},
    {"id": "F3", "file": "F3_monthly_adr.png", "title": "Monthly median ADR, 2016", "source_table": "tables/rq2_month_summary.csv"},
    {"id": "F4", "file": "F4_adr_by_stay_group.png", "title": "ADR by length-of-stay group", "source_table": "tables/rq2_stay_summary.csv"},
    {"id": "F5", "file": "F5_spending_per_booking.png", "title": "Spending per completed booking", "source_table": "tables/rq3_group_summary.csv"},
    {"id": "F6", "file": "F6_non_lodging_share.png", "title": "Non-lodging spending share", "source_table": "tables/rq3_group_summary.csv"},
    {"id": "F7", "file": "F7_channel_lead_time_main.png", "title": "Lead time by channel (bookings)", "source_table": "tables/rq4_main_channel_summary.csv"},
    {"id": "F8", "file": "F8_channel_lead_time_aux.png", "title": "Average lead time by channel (profiles)", "source_table": "tables/rq4_aux_channel_summary.csv"},
)


def render_figures(figures_dir: Path, context: dict) -> list[dict]:
    """Draw F1–F8 and return one record per figure."""

    _style()
    figures_dir = Path(figures_dir)
    figures_dir.mkdir(parents=True, exist_ok=True)
    mode = context["mode"]

    drawn = {
        "F1": figure_f1(context["rq1_status"], figures_dir / "F1_status_counts.png", mode=mode),
        "F2": figure_f2(context["rq1_lead"], figures_dir / "F2_cancel_rate_by_lead_time.png", mode=mode),
        "F3": figure_f3(context["rq2_month"], figures_dir / "F3_monthly_adr.png", mode=mode),
        "F4": figure_f4(context["rq2_valid"], figures_dir / "F4_adr_by_stay_group.png", mode=mode),
        "F5": figure_f5(context["rq3_ratio"], figures_dir / "F5_spending_per_booking.png", mode=mode),
        "F6": figure_f6(context["rq3_ratio"], figures_dir / "F6_non_lodging_share.png", mode=mode),
        "F7": figure_f7(context["rq4_main_valid"], figures_dir / "F7_channel_lead_time_main.png", mode=mode),
        "F8": figure_f8(context["rq4_aux_valid"], figures_dir / "F8_channel_lead_time_aux.png", mode=mode),
    }

    return [
        {**spec, "path": drawn[spec["id"]].name, "file_size_bytes": drawn[spec["id"]].stat().st_size}
        for spec in FIGURE_SPECS
    ]
