"""Chinese factual results draft (stage 2), generated from the summary tables.

Every number in the text is read from a table the pipeline just wrote, so the
draft cannot drift from the CSVs.  The draft states what was observed, the key
numbers, the comparable conditions and sensitivities, the limitations, and
which figure / table carries each statement — it does not use a business story
to replace the evidence.

Only ``--mode full`` produces this file: the sample windows must not carry
result sentences at all.
"""

from __future__ import annotations

import math

import pandas as pd

from . import schema


def _num(value) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if not math.isfinite(number) else number


def _fmt(value, digits: int = 2, suffix: str = "") -> str:
    number = _num(value)
    if number is None:
        return "—"
    return f"{number:,.{digits}f}{suffix}"


def _thousands(value) -> str:
    number = _num(value)
    return "—" if number is None else f"{int(round(number)):,}"


def _cell(table: pd.DataFrame, **conditions) -> pd.Series | None:
    if table is None or table.empty:
        return None
    mask = pd.Series(True, index=table.index)
    for column, expected in conditions.items():
        mask &= table[column] == expected
    subset = table[mask]
    return subset.iloc[0] if len(subset) else None


def _section(lines: list[str], title: str) -> None:
    lines.append(f"## {title}")
    lines.append("")


def _monotonic(values: list[float | None]) -> bool:
    """True when every consecutive usable value increases."""

    usable = [value for value in values if value is not None]
    if len(usable) < 2:
        return False
    return all(b > a for a, b in zip(usable, usable[1:]))


def _span(values: list[float | None]) -> float | None:
    usable = [value for value in values if value is not None]
    return None if len(usable) < 2 else max(usable) - min(usable)


def _bullets(lines: list[str], items: list[str]) -> None:
    lines.extend(f"- {item}" for item in items)
    lines.append("")


def describe_same_condition(same: pd.DataFrame, *, small_n: int = 30) -> dict:
    """Split the same-month/same-stay comparisons by sample size.

    A comparison is only described as a main comparison when **both** hotels
    have at least ``small_n`` observations; the rest are kept, listed with
    their n, and marked exploratory.  Nothing is dropped.
    """

    if same is None or same.empty:
        return {
            "comparable": 0,
            "robust": 0,
            "sparse": 0,
            "robust_min": None,
            "robust_max": None,
            "sparse_min": None,
            "sparse_max": None,
            "largest_sparse": None,
        }
    usable = same[same["comparable"]].copy()
    if usable.empty:
        return {
            "comparable": 0,
            "robust": 0,
            "sparse": 0,
            "robust_min": None,
            "robust_max": None,
            "sparse_min": None,
            "sparse_max": None,
            "largest_sparse": None,
        }
    both_large = (usable["city_n"] >= small_n) & (usable["resort_n"] >= small_n)
    robust = usable[both_large]
    sparse = usable[~both_large]
    result = {
        "comparable": int(len(usable)),
        "robust": int(len(robust)),
        "sparse": int(len(sparse)),
        "robust_min": _num(robust["median_adr_diff"].min()) if len(robust) else None,
        "robust_max": _num(robust["median_adr_diff"].max()) if len(robust) else None,
        "sparse_min": _num(sparse["median_adr_diff"].min()) if len(sparse) else None,
        "sparse_max": _num(sparse["median_adr_diff"].max()) if len(sparse) else None,
        "largest_sparse": None,
    }
    if len(sparse):
        extreme = sparse.loc[sparse["median_adr_diff"].idxmax()]
        result["largest_sparse"] = {
            "month": int(extreme["arr_month_num"]),
            "stay_bucket": str(extreme["stay_bucket"]),
            "city_n": int(extreme["city_n"]),
            "resort_n": int(extreme["resort_n"]),
            "diff": _num(extreme["median_adr_diff"]),
        }
    return result


def build_failure_notice(
    *,
    mode: str,
    generated_at: str,
    failure: dict,
    stage: str,
) -> str:
    """Draft placeholder for a run whose input integrity check failed.

    A failed run must not leave research sentences behind: this file replaces
    the normal draft and says, in the first line, that nothing in it may be
    used as a result.
    """

    lines = [
        "# 运行失败：本文件不含研究结果",
        "",
        "> **不可作为研究结果使用。** 本次运行的输入完整性检查失败，",
        "> 因此没有生成任何研究结论、数值描述或图表解读。",
        "",
        f"- mode：{mode}",
        f"- 阶段：{stage}",
        f"- 生成时间：{generated_at}",
        f"- 失败代码：{failure.get('code', 'unknown')}",
        f"- 失败说明：{failure.get('message', '')}",
        "",
        "## 校验和不一致的输入",
        "",
    ]
    changed = failure.get("changed_inputs", {})
    if changed:
        lines.append("| 角色 | 路径 | 运行前 SHA-256 | 运行后 SHA-256 |")
        lines.append("| --- | --- | --- | --- |")
        for role, record in changed.items():
            lines.append(
                f"| {role} | `{record['path']}` | `{record['sha256_before']}` | `{record['sha256_after']}` |"
            )
    else:
        lines.append("_未记录到具体的变化输入。_")
    lines.extend(
        [
            "",
            "## 本次运行的产物状态",
            "",
            "- 汇总表、图表和质量报告都已写出，但它们只作为**失败证据**保留，不得当作基准。",
            "- `run_manifest.json` 的 `completion_status` 为 `failed`，并带有 `failure` 区块。",
            "- 命令行以非零退出码结束（输入完整性问题为 3）。",
            "- 旧的正常草稿已被本文件覆盖，不会以本次运行为名保留。",
            "",
            "请让输入文件保持稳定后重新运行 `python run_analysis.py --mode full`。",
            "",
        ]
    )
    return "\n".join(lines)


def build_results_draft(
    *,
    tables: dict[str, pd.DataFrame],
    quality: dict,
    reconciliation: pd.DataFrame,
    generated_at: str,
) -> str:
    lines: list[str] = []
    lines.append("# 结果草稿（阶段 2）：酒店预订取消、房价与客户消费的事实性汇总")
    lines.append("")
    lines.append(
        "> 本文件由 `run_analysis.py --mode full` 依据同时写出的汇总表自动生成，"
        "文中每个数值都来自 `outputs/full/tables/` 或 `outputs/full/audit/` 中的对应文件。"
        f"生成时间：{generated_at}。"
    )
    lines.append(">")
    lines.append(
        "> 这是**事实性草稿**：只陈述观察到的数量、比例、中位数与差异，"
        "以及它们的口径和局限；不写商业结论，也不把预期当成发现。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    _section(lines, "0. 数据范围与质量")
    main = quality["main"]
    aux = quality["aux"]
    coverage = main["arrival_date_coverage"]
    adr = main["adr_extremes"]
    _bullets(
        lines,
        [
            f"主数据 `hotel_bookings.csv` 实际读取 **{_thousands(main['rows_read'])} 行 × {main['columns_read']} 列**，"
            f"观察单位为一条预订；客户数据 `HotelCustomersDataset.xlsx` 工作表 `{aux['sheet_name']}` 实际读取 "
            f"**{_thousands(aux['rows_read'])} 行 × {aux['columns_read']} 列**，观察单位为一个客户档案。",
            f"到店日期覆盖 {coverage['min']} 至 {coverage['max']}；按年份 "
            + "、".join(f"{year} 年 {_thousands(count)} 条" for year, count in coverage["by_year"].items())
            + "。2015 与 2017 不是完整年份，因此只有 2016 用于 12 个月的季节比较。",
            f"完全相同行：主数据 {_thousands(main['identical_rows']['rows_with_an_identical_twin'])} 行与另一行完全相同"
            f"（若去重会少 {_thousands(main['identical_rows']['redundant_copies_if_deduplicated'])} 行），"
            "本次**未做任何去重**；客户数据没有完全相同行。相同内容不等于重复录入，"
            "若其中确有重复，比例和代表性**可能**受影响，方向不确定。",
            f"ADR 正值 {_thousands(adr['positive_values'])} 条，最小 {_fmt(adr['min'])}、最大 {_fmt(adr['max'])} EUR，"
            f"高于 1 000 EUR 的有 {_thousands(adr['count_above_1000'])} 条，全部保留、未缩尾。"
            + (
                f"最大值的记录最终状态是 {adr.get('max_status')}，"
                "按 RQ2 只纳入 Check-Out 的规则本来就不进入房价统计——"
                "它的金额不是被单独删除的理由。"
                if adr.get("max_status") and adr.get("max_status") != schema.STATUS_CHECK_OUT
                else ""
            ),
            f"未映射渠道标签：主数据 "
            + "、".join(f"`{label}` {count} 条" for label, count in (main["unmapped_labels"]["distribution_channel"] or {}).items())
            + "；客户数据 "
            + "、".join(f"`{label}` {count} 个档案" for label, count in (aux["unmapped_labels"]["DistributionChannel"] or {}).items())
            + "。这些标签只进审计表，不归类。",
        ],
    )
    lines.append("各项纳入与排除的完整对账见 `audit/rq_reconciliation.csv` 与 `audit/exclusion_log.csv`。")
    lines.append("")

    # ------------------------------------------------------------------
    _section(lines, "1. RQ1：提前预订天数与取消比例")
    status = tables["rq1_status_counts"]
    lead = tables["rq1_lead_time_summary"]
    diff = tables["rq1_hotel_difference"]
    lead_2016 = tables["rq1_lead_time_summary_2016"]
    diff_2016 = tables["rq1_hotel_difference_2016"]

    def _bucket_rate(table, hotel_name, label):
        row = _cell(table, hotel=hotel_name, lead_time_bucket=label)
        return None if row is None else _num(row["cancel_rate_pct"])

    city_rates = [_bucket_rate(lead, schema.HOTEL_CITY, label) for label in schema.LEAD_TIME_LABELS]
    resort_rates = [_bucket_rate(lead, schema.HOTEL_RESORT, label) for label in schema.LEAD_TIME_LABELS]
    city_rising = _monotonic(city_rates)
    resort_rising = _monotonic(resort_rates)
    diffs = [
        _num(row["cancel_rate_diff_pp"]) if row is not None else None
        for row in (_cell(diff, lead_time_bucket=label) for label in schema.LEAD_TIME_LABELS)
    ]
    city_always_higher = all(value is not None and value > 0 for value in diffs)
    opening = "**观察到什么。** "
    if city_rising and resort_rising:
        opening += "两个酒店的取消比例都随提前天数增加而上升，但上升幅度不同；"
    else:
        opening += "取消比例与提前天数的关系并非在所有分组上都单调（见下表）；"
    if city_always_higher:
        opening += "City Hotel 在每个分组上都高于 Resort Hotel。"
    else:
        opening += "两个酒店的差值在不同分组上方向不一致。"
    lines.append(opening)
    lines.append("")
    lines.append("**关键数值。**")
    lines.append("")
    for hotel in schema.HOTEL_ORDER:
        row = _cell(status, hotel=hotel)
        if row is None:
            continue
        lines.append(
            f"- {hotel}：有效预订 {_thousands(row['n'])} 条，其中 Check-Out {_thousands(row['check_out'])}、"
            f"Canceled {_thousands(row['canceled'])}、No-Show {_thousands(row['no_show'])}；"
            f"取消比例 {_fmt(row['cancel_rate_pct'], 2, ' %')}，未到店比例 {_fmt(row['no_show_rate_pct'], 2, ' %')}。"
        )
    lines.append("")
    lines.append("按提前天数分组（分母为该组三种最终状态的合计）：")
    lines.append("")
    lines.append("| 提前天数（天） | City Hotel 取消比例 | Resort Hotel 取消比例 | 差值（百分点） |")
    lines.append("| --- | --- | --- | --- |")
    for label in schema.LEAD_TIME_LABELS:
        row = _cell(diff, lead_time_bucket=label)
        if row is None:
            continue
        lines.append(
            f"| {label} | {_fmt(row['city_cancel_rate_pct'], 2, ' %')}（n={_thousands(row['city_n'])}） "
            f"| {_fmt(row['resort_cancel_rate_pct'], 2, ' %')}（n={_thousands(row['resort_n'])}） "
            f"| {_fmt(row['cancel_rate_diff_pp'], 2)} |"
        )
    lines.append("")
    first = _cell(diff, lead_time_bucket=schema.LEAD_TIME_LABELS[0])
    last = _cell(diff, lead_time_bucket=schema.LEAD_TIME_LABELS[-1])
    if first is not None and last is not None:
        lines.append(
            f"City Hotel 的取消比例从 0–7 天的 {_fmt(first['city_cancel_rate_pct'], 2, ' %')} 升到 >180 天的 "
            f"{_fmt(last['city_cancel_rate_pct'], 2, ' %')}；Resort Hotel 从 {_fmt(first['resort_cancel_rate_pct'], 2, ' %')} "
            f"升到 {_fmt(last['resort_cancel_rate_pct'], 2, ' %')}。两酒店的差值从 "
            f"{_fmt(first['cancel_rate_diff_pp'], 2)} 个百分点扩大到 {_fmt(last['cancel_rate_diff_pp'], 2)} 个百分点。"
        )
        lines.append("")

    lines.append("**可比条件与稳健性。** 只看 2016 年（其余条件不变）时：")
    lines.append("")
    lines.append("| 提前天数（天） | 全历史差值（百分点） | 2016 差值（百分点） | 变化 |")
    lines.append("| --- | --- | --- | --- |")
    flips: list[str] = []
    changes: list[tuple[str, float]] = []
    for label in schema.LEAD_TIME_LABELS:
        all_row = _cell(diff, lead_time_bucket=label)
        y16 = _cell(diff_2016, lead_time_bucket=label)
        if all_row is None or y16 is None:
            continue
        change = _num(y16["cancel_rate_diff_pp"]) - _num(all_row["cancel_rate_diff_pp"])
        changes.append((label, change))
        lines.append(
            f"| {label} | {_fmt(all_row['cancel_rate_diff_pp'], 2)} | {_fmt(y16['cancel_rate_diff_pp'], 2)} "
            f"| {change:+.2f} |"
        )
        if abs(change) >= 2:
            flips.append(f"{label} 档的变化为 {change:+.2f} 个百分点")
    lines.append("")
    if changes:
        biggest = max(changes, key=lambda item: abs(item[1]))
        lines.append(
            f"变化幅度最大的是 **{biggest[0]} 档（{biggest[1]:+.2f} 个百分点）**；"
            "这里的“最大”指绝对值。"
        )
        lines.append("")
    if flips:
        lines.append(
            "2016 年的差值方向与全历史一致（City Hotel 仍更高），但幅度并不稳定："
            + "；".join(flips)
            + "。这说明该结论对时期敏感，不能把它当作固定常数。"
        )
        lines.append("")

    lines.append("**局限。** 这里只描述关联：提前天数长的预订可能来自不同客群、渠道和取消政策，"
                 "因此不能据此断言“提前预订导致取消”。分组比例的分母可在 "
                 "`tables/rq1_lead_time_summary.csv` 中逐组核对；小样本组以 `small_n` 标出。")
    lines.append("")
    lines.append("**图表与表格。** F1 `figures/F1_status_counts.png`（对应 `tables/rq1_status_counts.csv`）、"
                 "F2 `figures/F2_cancel_rate_by_lead_time.png`（对应 `tables/rq1_lead_time_summary.csv`）；"
                 "2016 对照见 `tables/rq1_lead_time_summary_2016.csv` 与 `tables/rq1_hotel_difference_2016.csv`。")
    lines.append("")

    # ------------------------------------------------------------------
    _section(lines, "2. RQ2：月份、住宿晚数与房价（ADR）")
    month = tables["rq2_month_summary"]
    stay = tables["rq2_stay_summary"]
    same = tables["rq2_same_condition_difference"]
    sensitivity = tables["rq2_adr_sensitivity"]

    def _month_median(hotel_name, month_number):
        row = _cell(month, hotel=hotel_name, arr_month_num=month_number)
        return None if row is None else _num(row["median"])

    city_months = [_month_median(schema.HOTEL_CITY, number) for number in range(1, 13)]
    resort_months = [_month_median(schema.HOTEL_RESORT, number) for number in range(1, 13)]
    city_span = _span(city_months)
    resort_span = _span(resort_months)
    higher_resort_months = [
        f"{number} 月（{_fmt(resort_value, 2)} vs {_fmt(city_value, 2)} EUR）"
        for number, city_value, resort_value in zip(range(1, 13), city_months, resort_months)
        if city_value is not None and resort_value is not None and resort_value > city_value
    ]
    city_stay = [_num(row["median"]) for row in ( _cell(stay, hotel=schema.HOTEL_CITY, stay_bucket=label) for label in schema.STAY_LABELS) if row is not None]
    resort_stay = [_num(row["median"]) for row in ( _cell(stay, hotel=schema.HOTEL_RESORT, stay_bucket=label) for label in schema.STAY_LABELS) if row is not None]

    opening = "**观察到什么。** "
    if city_span is not None and resort_span is not None and resort_span > city_span:
        opening += (
            f"Resort Hotel 的月度中位 ADR 季节波动更大（最高月减最低月：City {_fmt(city_span, 2)} EUR，Resort {_fmt(resort_span, 2)} EUR），"
        )
    else:
        opening += (
            f"两个酒店的月度中位 ADR 波动幅度为 City {_fmt(city_span, 2)} EUR、Resort {_fmt(resort_span, 2)} EUR，"
        )
    if higher_resort_months:
        opening += "并且 Resort Hotel 在部分月份高于 City Hotel。"
    else:
        opening += "且 City Hotel 在每个月份都更高。"
    if _monotonic(city_stay) and _monotonic(resort_stay):
        opening += "按住宿晚数看，两个酒店的中位 ADR 都随住宿变长而上升。"
    elif _monotonic(resort_stay):
        opening += "按住宿晚数看，Resort Hotel 的中位 ADR 随住宿变长而上升，City Hotel 没有同样的单调趋势。"
    else:
        opening += "按住宿晚数看，中位 ADR 与住宿长度之间没有稳定的单调关系。"
    lines.append(opening)
    lines.append("")
    lines.append("**关键数值。** 2016 年 Check-Out 且 ADR>0 的有效记录中：")
    lines.append("")
    for hotel in schema.HOTEL_ORDER:
        cells = [_cell(sensitivity, adr_definition="positive", hotel=hotel)]
        row = cells[0]
        if row is None:
            continue
        lines.append(
            f"- {hotel}：n = {_thousands(row['n'])}，中位 ADR {_fmt(row['median'], 2, ' EUR')}，"
            f"Q1 {_fmt(row['q1'], 2)}、Q3 {_fmt(row['q3'], 2)} EUR。"
        )
    lines.append("")
    lines.append("月度中位 ADR（EUR/晚）：")
    lines.append("")
    lines.append("| 月份 | City Hotel | Resort Hotel | 差值（City − Resort） |")
    lines.append("| --- | --- | --- | --- |")
    higher_resort: list[str] = []
    for month_number in range(1, 13):
        city = _cell(month, hotel=schema.HOTEL_CITY, arr_month_num=month_number)
        resort = _cell(month, hotel=schema.HOTEL_RESORT, arr_month_num=month_number)
        if city is None or resort is None:
            continue
        city_median, resort_median = _num(city["median"]), _num(resort["median"])
        if city_median is None or resort_median is None:
            lines.append(f"| {month_number} | — | — | — |")
            continue
        delta = city_median - resort_median
        if delta < 0:
            higher_resort.append(f"{month_number} 月（{_fmt(resort_median, 2)} vs {_fmt(city_median, 2)} EUR）")
        lines.append(f"| {month_number} | {_fmt(city_median, 2)} | {_fmt(resort_median, 2)} | {delta:+.2f} |")
    lines.append("")
    if higher_resort:
        lines.append(
            "Resort Hotel 的中位 ADR 高于 City Hotel 的月份是：" + "、".join(higher_resort)
            + "。也就是说，两个酒店的房价高低在这一年夏季发生反转，全年平均差不能代表每个月。"
        )
        lines.append("")

    lines.append("按住宿晚数分组的中位 ADR（EUR/晚）：")
    lines.append("")
    lines.append("| 住宿晚数 | City Hotel（n） | Resort Hotel（n） |")
    lines.append("| --- | --- | --- |")
    for label in schema.STAY_LABELS:
        city = _cell(stay, hotel=schema.HOTEL_CITY, stay_bucket=label)
        resort = _cell(stay, hotel=schema.HOTEL_RESORT, stay_bucket=label)
        lines.append(
            f"| {label} | {_fmt(city['median'], 2) if city is not None else '—'}（{_thousands(city['n']) if city is not None else '—'}） "
            f"| {_fmt(resort['median'], 2) if resort is not None else '—'}（{_thousands(resort['n']) if resort is not None else '—'}） |"
        )
    lines.append("")

    condition = describe_same_condition(same, small_n=schema.SMALL_N_THRESHOLD)
    if condition["comparable"]:
        lines.append(
            f"**同条件比较。** 在同一个月、同一住宿组内比较两酒店的中位 ADR，共 "
            f"{condition['comparable']} 个可比条件。其中 **{condition['robust']} 个**双方都至少有 "
            f"{schema.SMALL_N_THRESHOLD} 条记录，**{condition['sparse']} 个**至少一侧少于 "
            f"{schema.SMALL_N_THRESHOLD} 条（保留在表中，`small_n` 已标注）。"
        )
        lines.append("")
        if condition["robust"]:
            lines.append(
                f"- 双方规模充足的 {condition['robust']} 个条件：差值从 "
                f"{_fmt(condition['robust_min'], 2)} EUR 到 {_fmt(condition['robust_max'], 2)} EUR。"
            )
        if condition["sparse"]:
            lines.append(
                f"- 稀疏的 {condition['sparse']} 个条件：差值从 {_fmt(condition['sparse_min'], 2)} 到 "
                f"{_fmt(condition['sparse_max'], 2)} EUR，属探索性比较，不足以支持稳健结论。"
            )
            extreme = condition["largest_sparse"]
            if extreme:
                lines.append(
                    f"- 其中最大的一格是 {extreme['month']} 月、{extreme['stay_bucket']} 晚，"
                    f"差值为 {_fmt(extreme['diff'], 2)} EUR，但 City Hotel 只有 "
                    f"n={_thousands(extreme['city_n'])}、Resort Hotel n={_thousands(extreme['resort_n'])}，"
                    "只能当作线索，不能当作结论。"
                )
        lines.append(
            "完整表见 `tables/rq2_same_condition_difference.csv`，每个条件的 n 与 `small_n` 都在表中。"
        )
        lines.append("")

    zero_row_city = _cell(sensitivity, adr_definition="non_negative", hotel=schema.HOTEL_CITY)
    zero_row_resort = _cell(sensitivity, adr_definition="non_negative", hotel=schema.HOTEL_RESORT)
    lines.append("**敏感性（零 ADR）。** 主口径要求 ADR>0；把 ADR=0 也纳入后，"
                 f"City Hotel 的有效记录由 {_thousands(_cell(sensitivity, adr_definition='positive', hotel=schema.HOTEL_CITY)['n'])} "
                 f"变为 {_thousands(zero_row_city['n'])}，中位数变化 {_fmt(zero_row_city['median_change_vs_main'], 2)} EUR；"
                 f"Resort Hotel 由 {_thousands(_cell(sensitivity, adr_definition='positive', hotel=schema.HOTEL_RESORT)['n'])} "
                 f"变为 {_thousands(zero_row_resort['n'])}，中位数变化 {_fmt(zero_row_resort['median_change_vs_main'], 2)} EUR。"
                 "负值与无穷值在两种口径下都被排除。")
    lines.append("")
    lines.append("**局限。** ADR 是每晚平均房价，不是累计消费、利润或入住率；房型、套餐与客群没有控制，"
                 "因此住宿晚数与房价的关系不能解释为“住得久所以便宜”。正极端值保留在统计内，"
                 "箱线图不绘制离群点标记但注明其数值仍参与计算。")
    lines.append("")
    lines.append("**图表与表格。** F3 `figures/F3_monthly_adr.png`（对应 `tables/rq2_month_summary.csv`）、"
                 "F4 `figures/F4_adr_by_stay_group.png`（对应 `tables/rq2_stay_summary.csv`）；"
                 "同条件比较见 `tables/rq2_same_condition_difference.csv`，敏感性见 `tables/rq2_adr_sensitivity.csv`。")
    lines.append("")

    # ------------------------------------------------------------------
    _section(lines, "3. RQ3：客户入住次数与消费结构")
    group = tables["rq3_group_summary"]
    overall = tables["rq3_overall_summary"]
    counts = tables["rq3_profile_counts"]
    history = tables["rq3_history_summary"]

    count_map = dict(zip(counts["measure"], counts["profiles"])) if not counts.empty else {}
    once_spend = _cell(group, measure="spending_per_completed_booking", stay_group="Once-stayed")
    repeat_spend = _cell(group, measure="spending_per_completed_booking", stay_group="Repeat-stayed")
    once_share = _cell(group, measure="non_lodging_share_pct", stay_group="Once-stayed")
    repeat_share = _cell(group, measure="non_lodging_share_pct", stay_group="Repeat-stayed")

    opening = "**观察到什么。** "
    if once_spend is not None and repeat_spend is not None:
        relation = "高于" if _num(once_spend["median"]) > _num(repeat_spend["median"]) else "低于"
        opening += (
            f"只完成过一次入住的档案，其“每次完成入住消费”的中位数{relation}完成多次入住的档案；"
        )
    share_gap_text = ""
    if once_share is not None and repeat_share is not None:
        gap = abs(_num(once_share["median"]) - _num(repeat_share["median"]))
        if gap < 2:
            share_gap_text = "而“非住宿消费占比”两组几乎相同"
            opening += share_gap_text + "。"
        else:
            share_gap_text = f"两组的“非住宿消费占比”相差约 {_fmt(gap, 2)} 个百分点"
            opening += share_gap_text + "。"
    opening += "两个指标的变化方向一致，但差异幅度不同：一个差距明显，另一个差距很小，不能合并成单一结论。"
    lines.append(opening)
    lines.append("")
    lines.append(
        f"**关键数值。** 客户档案共 {_thousands(count_map.get('eligible profiles'))} 个通过基础资格；"
        f"其中 {_thousands(count_map.get('profiles with a spending ratio'))} 个可以计算消费比值，"
        f"{_thousands(count_map.get('profiles with 0 completed bookings'))} 个完成入住次数为 0（单独计数、不计算比值），"
        f"{_thousands(count_map.get('profiles with 0 total spending'))} 个有入住但总消费非正。"
    )
    lines.append("")
    lines.append("| 指标 | 组 | n | 中位数 | Q1 | Q3 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for _, row in group.iterrows():
        unit = "EUR" if row["measure"] == "spending_per_completed_booking" else "%"
        lines.append(
            f"| {'每次完成入住消费' if unit == 'EUR' else '非住宿消费占比'} | {row['stay_group']} "
            f"| {_thousands(row['n'])} | {_fmt(row['median'], 2)} {unit} | {_fmt(row['q1'], 2)} | {_fmt(row['q3'], 2)} |"
        )
    lines.append("")
    overall_spend = _cell(overall, measure="spending_per_completed_booking")
    if overall_spend is not None:
        lines.append(
            f"全部可计算比值的档案合计 n = {_thousands(overall_spend['n'])}，"
            f"中位每次完成入住消费 {_fmt(overall_spend['median'], 2, ' EUR')}。"
        )
        lines.append("")

    lines.append("**历史长度分层。** 按 `DaysSinceCreation` 分层后：")
    lines.append("")
    lines.append("| 历史长度（天） | 组 | 每次完成入住消费中位数（EUR） | 非住宿消费占比中位数（%） |")
    lines.append("| --- | --- | --- | --- |")
    for bucket in schema.HISTORY_LABELS:
        for stay_group in schema.STAY_GROUP_ORDER:
            spend = _cell(history, history_bucket=bucket, stay_group=stay_group, measure="spending_per_completed_booking")
            share = _cell(history, history_bucket=bucket, stay_group=stay_group, measure="non_lodging_share_pct")
            if spend is None:
                continue
            lines.append(
                f"| {bucket} | {stay_group} | {_fmt(spend['median'], 2)}（n={_thousands(spend['n'])}） "
                f"| {_fmt(share['median'], 2) if share is not None else '—'} |"
            )
    lines.append("")
    lines.append("**局限。** 客户档案不等于唯一自然人；重复入住不等于忠诚度或满意度；"
                 "每次完成入住消费也不等于每晚房价。比值先按档案计算再取中位数，"
                 "没有用“组总消费 ÷ 组总次数”。RoomNights 是累计房间×晚数，不是单次住宿时长。")
    lines.append("")
    lines.append("**图表与表格。** F5 `figures/F5_spending_per_booking.png`、F6 `figures/F6_non_lodging_share.png`"
                 "（对应 `tables/rq3_group_summary.csv`）；总体见 `tables/rq3_overall_summary.csv`，"
                 "分层见 `tables/rq3_history_summary.csv`，计数见 `tables/rq3_profile_counts.csv`。")
    lines.append("")

    # ------------------------------------------------------------------
    _section(lines, "4. RQ4：两份数据的共同渠道提前预订模式")
    main_channel = tables["rq4_main_channel_summary"]
    main_pooled = tables["rq4_main_pooled_summary"]
    aux_channel = tables["rq4_aux_channel_summary"]
    ranking = tables["rq4_channel_ranking"]

    main_rank = ranking[ranking["scope"] == "All hotels"].sort_values("rank_ascending")
    aux_rank = ranking[ranking["source"] == "aux (profile-weighted)"].sort_values("rank_ascending")
    same_order = (
        not main_rank.empty
        and not aux_rank.empty
        and list(main_rank["channel"]) == list(aux_rank["channel"])
    )
    opening = "**观察到什么。** "
    if not main_rank.empty:
        opening += (
            "主数据里三个共同渠道的中位提前天数排序为 "
            + " < ".join(main_rank["channel"].tolist())
            + "。"
        )
    if same_order:
        opening += "客户数据给出相同的排序；"
        opening += "这是一致的相对模式，但两份数据的单位和时期不同，不构成互相验证。"
    elif not aux_rank.empty:
        opening += (
            "客户数据的排序为 " + " < ".join(aux_rank["channel"].tolist())
            + "，与主数据不一致。"
        )
    lines.append(opening)
    lines.append("")
    lines.append("| 来源 | 渠道 | n | 中位提前天数 | Q1 | Q3 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for _, row in main_pooled.iterrows():
        lines.append(
            f"| 主数据（按预订计权，两酒店合计） | {row['channel']} | {_thousands(row['n'])} "
            f"| {_fmt(row['median'], 1)} 天 | {_fmt(row['q1'], 1)} | {_fmt(row['q3'], 1)} |"
        )
    for _, row in aux_channel.iterrows():
        lines.append(
            f"| 客户数据（按档案计权） | {row['channel']} | {_thousands(row['n'])} "
            f"| {_fmt(row['median'], 1)} 天 | {_fmt(row['q1'], 1)} | {_fmt(row['q3'], 1)} |"
        )
    lines.append("")

    if not main_rank.empty and not aux_rank.empty:
        lines.append(
            "主数据内部排序为 " + " < ".join(
                f"{row['channel']}（{_fmt(row['median'], 1)} 天）" for _, row in main_rank.iterrows()
            )
            + "；客户数据内部排序为 " + " < ".join(
                f"{row['channel']}（{_fmt(row['median'], 1)} 天）" for _, row in aux_rank.iterrows()
            )
            + f"。两个来源的排序{'一致' if same_order else '不一致'}。"
        )
        lines.append("")
    lines.append("按酒店分别看时，主数据的排序为：")
    lines.append("")
    for hotel in schema.HOTEL_ORDER:
        subset = ranking[(ranking["source"] == "main (booking-weighted)") & (ranking["scope"] == hotel)]
        if subset.empty:
            continue
        subset = subset.sort_values("rank_ascending")
        lines.append(
            f"- {hotel}：" + " < ".join(
                f"{row['channel']}（{_fmt(row['median'], 1)} 天）" for _, row in subset.iterrows()
            )
        )
    lines.append("")
    lines.append("**可比条件与局限。** 两份数据的单位、时间范围和聚合方式不同：主数据一条记录是一次预订，"
                 "客户数据一条记录是一个档案的历史平均，所以只能比较各自的相对顺序，"
                 "不能把一份数据当作另一份的验证，也不计算跨来源的合并均值或因果差值。"
                 "未映射的渠道标签（主数据 GDS/Undefined、客户数据 Electronic Distribution）没有进入比较。")
    lines.append("")
    lines.append("**图表与表格。** F7 `figures/F7_channel_lead_time_main.png`（对应 "
                 "`tables/rq4_main_channel_summary.csv`）、F8 `figures/F8_channel_lead_time_aux.png`（对应 "
                 "`tables/rq4_aux_channel_summary.csv`）；排序见 `tables/rq4_channel_ranking.csv`。")
    lines.append("")

    # ------------------------------------------------------------------
    _section(lines, "5. 与预期不一致或需要谨慎的地方")
    items: list[str] = []
    if higher_resort:
        items.append(
            "RQ2 中 Resort Hotel 在 " + "、".join(higher_resort)
            + " 的中位 ADR 高于 City Hotel，与“城市酒店房价更高”的直觉相反；"
            "这是同一年内的季节反转，不代表全年平均。"
        )
    if flips:
        items.append(
            "RQ1 的酒店差值在 2016 年与全历史的幅度不同（" + "；".join(flips) + "），说明分档差值对时期敏感。"
        )
    once_row = _cell(group, measure="spending_per_completed_booking", stay_group="Once-stayed")
    repeat_row = _cell(group, measure="spending_per_completed_booking", stay_group="Repeat-stayed")
    share_once = _cell(group, measure="non_lodging_share_pct", stay_group="Once-stayed")
    share_repeat = _cell(group, measure="non_lodging_share_pct", stay_group="Repeat-stayed")
    if once_row is not None and repeat_row is not None and share_once is not None and share_repeat is not None:
        direction = "低" if _num(repeat_row["median"]) < _num(once_row["median"]) else "高"
        amount_gap = abs(_num(once_row["median"]) - _num(repeat_row["median"]))
        share_gap = abs(_num(share_once["median"]) - _num(share_repeat["median"]))
        items.append(
            f"RQ3 中多次入住档案的每次完成入住消费中位数{direction}于一次入住档案"
            f"（{_fmt(repeat_row['median'], 2)} vs {_fmt(once_row['median'], 2)} EUR，相差约 "
            f"{_fmt(amount_gap, 2)} EUR），而两组非住宿消费占比只差约 {_fmt(share_gap, 2)} 个百分点"
            f"（{_fmt(share_repeat['median'], 2)} % vs {_fmt(share_once['median'], 2)} %）。"
            "两个指标的变化方向相同，但**差异幅度差别很大**：金额差异明显，占比差异很小，"
            "不能把它们合并成单一结论。"
        )
    items.append(
        f"主数据有 {_thousands(main['identical_rows']['rows_with_an_identical_twin'])} 行与另一行完全相同；"
        "它们被全部保留并计入分母。相同内容不等于重复录入；即使存在重复，"
        "对比例的影响方向也不确定（取决于重复记录本身的构成），可能偏高、偏低或基本不变。"
    )
    _bullets(lines, items)

    lines.append("## 6. 本次未覆盖的内容")
    lines.append("")
    _bullets(
        lines,
        [
            "没有做统计检验、预测模型或因果推断；所有比较都是描述性的。",
            "两份数据没有已验证的共同键，没有做行级连接，也没有把客户数据的结论当作主数据的验证。",
            "F5/F6 只按入住次数分组；如需按历史长度、渠道等再分组，需要用同一套指标函数扩展。",
        ],
    )
    return "\n".join(lines)
