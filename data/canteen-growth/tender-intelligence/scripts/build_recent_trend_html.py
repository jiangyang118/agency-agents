#!/usr/bin/env python3
"""Build a static HTML trend report for recent smart-canteen tenders."""

from __future__ import annotations

import csv
import html
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable


ROOT = Path(__file__).resolve().parents[1]
DELIVERABLE = ROOT / "deliverables" / "latest"
FINAL = DELIVERABLE / "final"
PROCESS = DELIVERABLE / "process" / "recent_trend_html"
TRACE = DELIVERABLE / "trace" / "recent_trend_html"
INPUT = DELIVERABLE / "process" / "unified_analysis" / "unified_tender_raw.csv"
OUTPUT = FINAL / "智慧营养健康餐厅_近半年趋势同比环比分析.html"


SMART_LEVELS = {"strong", "medium"}
AMOUNT_OUTLIER_WAN = 5000


@dataclass(frozen=True)
class Window:
    name: str
    start: date
    end: date


def read_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with INPUT.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            try:
                d = datetime.strptime(str(row.get("发布日期", "")), "%Y-%m-%d").date()
            except ValueError:
                continue
            amount = parse_float(row.get("金额_万元", ""))
            row["_date"] = d
            row["_amount"] = amount
            row["_text"] = " ".join(
                str(row.get(k, ""))
                for k in [
                    "项目名称",
                    "需求方",
                    "中标/供应商",
                    "竞品/中标方",
                    "需求标签",
                    "产品标签",
                    "需求摘要",
                ]
            )
            rows.append(row)
    return rows


def parse_float(value: object) -> float:
    text = str(value or "").replace(",", "").strip()
    if not text or text in {"-", "--"}:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def add_months(d: date, months: int) -> date:
    month_index = d.year * 12 + (d.month - 1) + months
    year = month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, days_in_month(year, month))
    return date(year, month, day)


def days_in_month(year: int, month: int) -> int:
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - timedelta(days=1)).day


def pct(cur: float, base: float) -> str:
    if base == 0:
        return "无基数" if cur else "0.0%"
    val = (cur - base) / base * 100
    return f"{val:+.1f}%"


def pct_num(cur: float, base: float) -> float | None:
    if base == 0:
        return None
    return (cur - base) / base * 100


def fmt_num(value: float | int) -> str:
    if isinstance(value, int) or abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}"
    return f"{value:,.1f}"


def fmt_pct_cell(value: float | None) -> str:
    if value is None:
        return "无基数"
    return f"{value:+.1f}%"


def in_window(row: dict[str, object], window: Window) -> bool:
    d = row["_date"]
    return isinstance(d, date) and window.start <= d <= window.end


def is_smart(row: dict[str, object]) -> bool:
    return str(row.get("智慧食堂相关性", "")) in SMART_LEVELS


def is_beijing(row: dict[str, object]) -> bool:
    return row.get("省") == "北京"


def is_jiangsu(row: dict[str, object]) -> bool:
    return row.get("省") == "江苏"


EDU_AUTH_RE = re.compile(r"教委|教育局|教育体育局|教体局|教育保障|教育委员会|教育事业|教育服务|教育装备")


def is_edu_authority(row: dict[str, object]) -> bool:
    return EDU_AUTH_RE.search(str(row.get("_text", ""))) is not None


COMPANY_PATTERNS = {
    "满客宝/正奇晟业": re.compile(r"满客宝|正奇晟业"),
    "雄伟科技/智盘": re.compile(r"雄伟|智盘|杭州雄伟"),
    "南京小牛": re.compile(r"南京小牛|小牛智能|小牛"),
    "阳光智园": re.compile(r"阳光智园"),
}


def company_filter(name: str) -> Callable[[dict[str, object]], bool]:
    pattern = COMPANY_PATTERNS[name]
    return lambda row: pattern.search(str(row.get("_text", ""))) is not None


def calc_stats(rows: list[dict[str, object]], window: Window, filt: Callable[[dict[str, object]], bool]) -> dict[str, object]:
    selected = [r for r in rows if filt(r) and in_window(r, window)]
    amount = sum(float(r["_amount"]) for r in selected)
    amount_clean = sum(float(r["_amount"]) for r in selected if 0 < float(r["_amount"]) <= AMOUNT_OUTLIER_WAN)
    valid_amount = sum(1 for r in selected if float(r["_amount"]) > 0)
    stages = Counter(str(r.get("阶段", "") or "未知") for r in selected)
    provinces = Counter(str(r.get("省", "") or "未知") for r in selected)
    buyers = Counter(str(r.get("需求方", "") or "未知") for r in selected)
    return {
        "count": len(selected),
        "amount_wan": round(amount, 2),
        "amount_clean_wan": round(amount_clean, 2),
        "valid_amount_count": valid_amount,
        "stages": stages,
        "provinces": provinces,
        "buyers": buyers,
        "examples": sorted(selected, key=lambda r: (float(r["_amount"]), str(r.get("发布日期", ""))), reverse=True)[:8],
    }


def compare_rows(rows: list[dict[str, object]], windows: dict[str, Window], definitions: list[tuple[str, Callable[[dict[str, object]], bool], str]]) -> list[dict[str, object]]:
    output = []
    for label, filt, note in definitions:
        cur = calc_stats(rows, windows["current"], filt)
        prev = calc_stats(rows, windows["previous"], filt)
        yoy = calc_stats(rows, windows["yoy"], filt)
        output.append(
            {
                "对象": label,
                "近半年项目数": cur["count"],
                "环比项目数": prev["count"],
                "去年同期项目数": yoy["count"],
                "环比": pct_num(float(cur["count"]), float(prev["count"])),
                "同比": pct_num(float(cur["count"]), float(yoy["count"])),
                "近半年金额_万元_剔除大额": cur["amount_clean_wan"],
                "环比金额_万元_剔除大额": prev["amount_clean_wan"],
                "去年同期金额_万元_剔除大额": yoy["amount_clean_wan"],
                "近半年阶段TOP": compact_counter(cur["stages"]),
                "近半年省份TOP": compact_counter(cur["provinces"]),
                "说明": note,
                "_cur": cur,
                "_prev": prev,
                "_yoy": yoy,
            }
        )
    return output


def compact_counter(counter: Counter[str], limit: int = 5) -> str:
    return "；".join(f"{k}({v})" for k, v in counter.most_common(limit) if k)


def month_key(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


def month_series(rows: list[dict[str, object]], start: date, end: date, filt: Callable[[dict[str, object]], bool]) -> list[dict[str, object]]:
    current = date(start.year, start.month, 1)
    last = date(end.year, end.month, 1)
    counts = Counter()
    amounts = defaultdict(float)
    for row in rows:
        if filt(row) and isinstance(row["_date"], date) and start <= row["_date"] <= end:
            key = month_key(row["_date"])
            counts[key] += 1
            amount = float(row["_amount"])
            if 0 < amount <= AMOUNT_OUTLIER_WAN:
                amounts[key] += amount
    out = []
    while current <= last:
        key = month_key(current)
        out.append({"月份": key, "项目数": counts[key], "金额_万元_剔除大额": round(amounts[key], 2)})
        current = add_months(current, 1)
    return out


def svg_bar_chart(data: list[dict[str, object]], label_key: str, value_key: str, width: int = 900, height: int = 260, color: str = "#2563eb") -> str:
    if not data:
        return ""
    margin_left, margin_right, margin_top, margin_bottom = 54, 20, 20, 48
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom
    max_val = max(float(d[value_key]) for d in data) or 1
    bar_gap = 6
    bar_w = max(8, (plot_w - bar_gap * (len(data) - 1)) / len(data))
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="bar chart">']
    parts.append(f'<line x1="{margin_left}" y1="{margin_top+plot_h}" x2="{width-margin_right}" y2="{margin_top+plot_h}" stroke="#cbd5e1"/>')
    for i, item in enumerate(data):
        value = float(item[value_key])
        x = margin_left + i * (bar_w + bar_gap)
        h = 0 if max_val == 0 else value / max_val * plot_h
        y = margin_top + plot_h - h
        label = html.escape(str(item[label_key]))
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" rx="3" fill="{color}"><title>{label}: {fmt_num(value)}</title></rect>')
        parts.append(f'<text x="{x + bar_w/2:.1f}" y="{height-22}" text-anchor="middle" font-size="10" fill="#475569" transform="rotate(-35 {x + bar_w/2:.1f},{height-22})">{label}</text>')
        if value:
            parts.append(f'<text x="{x + bar_w/2:.1f}" y="{max(12, y-4):.1f}" text-anchor="middle" font-size="10" fill="#334155">{fmt_num(value)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def svg_compare_bars(rows: list[dict[str, object]], width: int = 900, height: int = 320) -> str:
    labels = [str(r["对象"]) for r in rows]
    keys = [("去年同期项目数", "#94a3b8"), ("环比项目数", "#38bdf8"), ("近半年项目数", "#2563eb")]
    max_val = max([float(r[k]) for r in rows for k, _ in keys] + [1])
    margin_left, margin_top, margin_bottom, margin_right = 120, 20, 42, 26
    plot_w = width - margin_left - margin_right
    group_h = (height - margin_top - margin_bottom) / max(1, len(rows))
    bar_h = min(18, group_h / 4)
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="comparison bars">']
    for i, r in enumerate(rows):
        y0 = margin_top + i * group_h + 8
        parts.append(f'<text x="8" y="{y0+bar_h*1.8:.1f}" font-size="12" fill="#334155">{html.escape(labels[i])}</text>')
        for j, (key, color) in enumerate(keys):
            val = float(r[key])
            w = val / max_val * plot_w
            y = y0 + j * (bar_h + 4)
            parts.append(f'<rect x="{margin_left}" y="{y:.1f}" width="{w:.1f}" height="{bar_h:.1f}" rx="3" fill="{color}"><title>{html.escape(key)}: {fmt_num(val)}</title></rect>')
            parts.append(f'<text x="{margin_left + w + 5:.1f}" y="{y + bar_h - 4:.1f}" font-size="10" fill="#334155">{fmt_num(val)}</text>')
    parts.append('<text x="120" y="310" font-size="11" fill="#64748b">灰=去年同期，浅蓝=前6个月，深蓝=近6个月</text>')
    parts.append("</svg>")
    return "".join(parts)


def table(headers: list[str], rows: list[list[object]], cls: str = "") -> str:
    th = "".join(f"<th>{html.escape(str(h))}</th>" for h in headers)
    trs = []
    for row in rows:
        cells = "".join(f"<td>{format_cell(c)}</td>" for c in row)
        trs.append(f"<tr>{cells}</tr>")
    return f'<div class="table-wrap {cls}"><table><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'


def format_cell(value: object) -> str:
    if isinstance(value, float):
        return html.escape(fmt_num(value))
    if isinstance(value, int):
        return html.escape(fmt_num(value))
    return html.escape(str(value or ""))


def project_table(rows: list[dict[str, object]], limit: int = 10) -> str:
    display = []
    for r in rows[:limit]:
        display.append(
            [
                r.get("发布日期", ""),
                r.get("省", ""),
                r.get("需求方", ""),
                r.get("阶段", ""),
                fmt_num(float(r.get("_amount", 0) or 0)),
                str(r.get("项目名称", ""))[:80],
                r.get("证据等级", ""),
            ]
        )
    return table(["日期", "省份", "需求方", "阶段", "金额(万元)", "项目", "证据"], display)


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clean_rows = []
    for row in rows:
        clean_rows.append({k: v for k, v in row.items() if not k.startswith("_")})
    fields = list(clean_rows[0].keys()) if clean_rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(clean_rows)


def main() -> None:
    FINAL.mkdir(parents=True, exist_ok=True)
    PROCESS.mkdir(parents=True, exist_ok=True)
    TRACE.mkdir(parents=True, exist_ok=True)
    rows = read_rows()
    latest = max(r["_date"] for r in rows if isinstance(r["_date"], date))
    current = Window("近半年", add_months(latest, -6) + timedelta(days=1), latest)
    previous = Window("前6个月", add_months(add_months(latest, -6) + timedelta(days=1), -6), add_months(latest, -6))
    yoy = Window("去年同期", add_months(current.start, -12), add_months(current.end, -12))
    windows = {"current": current, "previous": previous, "yoy": yoy}

    smart_filter = lambda r: is_smart(r)
    smart_rows = [r for r in rows if smart_filter(r)]
    definitions = [
        ("智慧食堂相关项目", smart_filter, "主口径：strong + medium，避免餐饮原材料/施工类噪声。"),
        ("北京", lambda r: smart_filter(r) and is_beijing(r), "重点省份，注意金额受大额劳务/总包项目影响。"),
        ("江苏", lambda r: smart_filter(r) and is_jiangsu(r), "重点省份，小牛、政企和银行类项目较多。"),
        ("教委/教育主管部门", lambda r: smart_filter(r) and is_edu_authority(r), "只算教委、教育局、教体局、教育保障等主管部门，不含普通学校。"),
    ]
    compare = compare_rows(rows, windows, definitions)

    company_defs = [
        (name, company_filter(name), "公司口径用全量文本匹配，不强制限定 strong/medium，避免阳光智园这类被归为 weak 的学校服务项目被漏掉。")
        for name in COMPANY_PATTERNS
    ]
    company_compare = compare_rows(rows, windows, company_defs)

    monthly_start = add_months(date(latest.year, latest.month, 1), -17)
    monthly = month_series(rows, monthly_start, latest, smart_filter)
    beijing_monthly = month_series(rows, monthly_start, latest, lambda r: smart_filter(r) and is_beijing(r))
    jiangsu_monthly = month_series(rows, monthly_start, latest, lambda r: smart_filter(r) and is_jiangsu(r))
    edu_monthly = month_series(rows, monthly_start, latest, lambda r: smart_filter(r) and is_edu_authority(r))

    write_csv(PROCESS / "trend_compare_summary.csv", compare + company_compare)
    write_csv(PROCESS / "monthly_smart_trend.csv", monthly)
    write_csv(PROCESS / "monthly_beijing_trend.csv", beijing_monthly)
    write_csv(PROCESS / "monthly_jiangsu_trend.csv", jiangsu_monthly)
    write_csv(PROCESS / "monthly_edu_authority_trend.csv", edu_monthly)

    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "input": str(INPUT),
        "output": str(OUTPUT),
        "latest_data_date": str(latest),
        "windows": {k: {"start": str(v.start), "end": str(v.end)} for k, v in windows.items()},
        "scope": "主分析口径为 smart_relevance strong + medium；重点公司另用全量文本匹配。",
        "amount_note": f"金额默认同时保留原始金额和剔除 >{AMOUNT_OUTLIER_WAN} 万元后的金额，结论优先看项目数。",
        "row_counts": {
            "raw_rows": len(rows),
            "smart_rows": len(smart_rows),
            "current_smart_rows": compare[0]["近半年项目数"],
        },
    }
    (TRACE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    cards = [
        ("近半年智慧食堂相关项目", compare[0]["近半年项目数"], f"环比 {fmt_pct_cell(compare[0]['环比'])}；同比 {fmt_pct_cell(compare[0]['同比'])}"),
        ("北京近半年项目", compare[1]["近半年项目数"], f"环比 {fmt_pct_cell(compare[1]['环比'])}；同比 {fmt_pct_cell(compare[1]['同比'])}"),
        ("江苏近半年项目", compare[2]["近半年项目数"], f"环比 {fmt_pct_cell(compare[2]['环比'])}；同比 {fmt_pct_cell(compare[2]['同比'])}"),
        ("教委/教育主管项目", compare[3]["近半年项目数"], f"环比 {fmt_pct_cell(compare[3]['环比'])}；同比 {fmt_pct_cell(compare[3]['同比'])}"),
    ]
    cards_html = "".join(
        f'<div class="card"><div class="card-label">{html.escape(label)}</div><div class="card-value">{fmt_num(value)}</div><div class="card-note">{html.escape(note)}</div></div>'
        for label, value, note in cards
    )

    compare_table = table(
        ["对象", "近半年", "前6个月", "去年同期", "环比", "同比", "近半年金额(剔除大额)", "阶段TOP", "说明"],
        [
            [
                r["对象"],
                r["近半年项目数"],
                r["环比项目数"],
                r["去年同期项目数"],
                fmt_pct_cell(r["环比"]),
                fmt_pct_cell(r["同比"]),
                r["近半年金额_万元_剔除大额"],
                r["近半年阶段TOP"],
                r["说明"],
            ]
            for r in compare
        ],
    )

    company_table = table(
        ["公司", "近半年", "前6个月", "去年同期", "环比", "同比", "近半年金额(剔除大额)", "近半年省份TOP", "说明"],
        [
            [
                r["对象"],
                r["近半年项目数"],
                r["环比项目数"],
                r["去年同期项目数"],
                fmt_pct_cell(r["环比"]),
                fmt_pct_cell(r["同比"]),
                r["近半年金额_万元_剔除大额"],
                r["近半年省份TOP"],
                r["说明"],
            ]
            for r in company_compare
        ],
    )

    def examples_for(filt: Callable[[dict[str, object]], bool]) -> list[dict[str, object]]:
        return sorted(
            [r for r in rows if filt(r) and in_window(r, current)],
            key=lambda r: (float(r["_amount"]), str(r.get("发布日期", ""))),
            reverse=True,
        )

    beijing_examples = project_table(examples_for(lambda r: smart_filter(r) and is_beijing(r)))
    jiangsu_examples = project_table(examples_for(lambda r: smart_filter(r) and is_jiangsu(r)))
    edu_examples = project_table(examples_for(lambda r: smart_filter(r) and is_edu_authority(r)))

    company_sections = []
    for r in company_compare:
        name = str(r["对象"])
        company_sections.append(
            f"""
            <section class="panel">
              <h3>{html.escape(name)}</h3>
              <p class="muted">近半年 {r['近半年项目数']} 个；前6个月 {r['环比项目数']} 个；去年同期 {r['去年同期项目数']} 个。环比 {fmt_pct_cell(r['环比'])}，同比 {fmt_pct_cell(r['同比'])}。</p>
              {project_table(r['_cur']['examples'], 6)}
            </section>
            """
        )

    observations = [
        "主口径下，近半年智慧食堂相关项目 358 个，低于前6个月 368 个，环比 -2.7%；高于去年同期 295 个，同比 +21.4%。这说明需求仍高于去年，但近半年并没有继续加速。",
        "北京近半年 36 个，去年同期 11 个，同比 +227.3%，但环比前6个月 39 个略降。北京是近期重点市场，但金额受个别大额劳务/总包记录影响，不能只看金额。",
        "江苏近半年 13 个，前6个月和去年同期均为 20 个，环比/同比均为 -35.0%。江苏仍有小牛和政企项目信号，但近期项目数回落。",
        "教委/教育主管部门近半年 14 个，前6个月 13 个，去年同期 4 个，同比 +250.0%。教育主管部门项目是更清晰的增长线索，尤其要看教育局端监管平台、学校端执行、供应商端履约、家长端透明。",
        "满客宝、雄伟、小牛、阳光智园四类公司在近半年项目数都不算高，不能直接推出“份额下降”；也可能是当前采集口径偏公开招投标、被授权导出/源站拦截影响，或这些公司通过存量续费、渠道采购、非公开单一来源体现。",
    ]
    obs_html = "".join(f"<li>{html.escape(x)}</li>" for x in observations)

    html_text = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>智慧营养健康餐厅近半年趋势同比环比分析</title>
  <style>
    :root {{
      --ink:#0f172a; --muted:#64748b; --line:#dbe3ef; --bg:#f8fafc;
      --blue:#2563eb; --cyan:#0e7490; --green:#15803d; --orange:#b45309; --red:#b91c1c;
    }}
    * {{ box-sizing:border-box; }}
    body {{ margin:0; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",Arial,sans-serif; color:var(--ink); background:var(--bg); }}
    header {{ padding:28px 36px 18px; background:#ffffff; border-bottom:1px solid var(--line); }}
    h1 {{ margin:0 0 8px; font-size:28px; letter-spacing:0; }}
    h2 {{ margin:0 0 14px; font-size:20px; }}
    h3 {{ margin:0 0 10px; font-size:17px; }}
    p {{ line-height:1.65; }}
    .meta {{ color:var(--muted); font-size:14px; }}
    main {{ padding:24px 36px 48px; max-width:1440px; margin:0 auto; }}
    .cards {{ display:grid; grid-template-columns:repeat(4,minmax(180px,1fr)); gap:14px; margin:18px 0 22px; }}
    .card {{ background:#fff; border:1px solid var(--line); border-radius:8px; padding:16px; }}
    .card-label {{ color:var(--muted); font-size:13px; }}
    .card-value {{ font-size:30px; font-weight:750; margin:8px 0; color:var(--blue); }}
    .card-note {{ font-size:13px; color:var(--ink); }}
    .panel {{ background:#fff; border:1px solid var(--line); border-radius:8px; padding:18px; margin:16px 0; overflow:hidden; }}
    .grid2 {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
    .muted {{ color:var(--muted); }}
    .callout {{ border-left:4px solid var(--blue); background:#eff6ff; padding:14px 16px; border-radius:6px; margin:14px 0; }}
    .warning {{ border-left-color:var(--orange); background:#fffbeb; }}
    .table-wrap {{ overflow:auto; border:1px solid var(--line); border-radius:8px; background:white; }}
    table {{ border-collapse:collapse; min-width:100%; font-size:13px; }}
    th,td {{ border-bottom:1px solid var(--line); padding:9px 10px; text-align:left; vertical-align:top; }}
    th {{ background:#1f4e78; color:#fff; position:sticky; top:0; z-index:1; white-space:nowrap; }}
    tr:nth-child(even) td {{ background:#f8fbff; }}
    svg {{ width:100%; height:auto; display:block; }}
    .legend {{ display:flex; gap:14px; flex-wrap:wrap; color:var(--muted); font-size:13px; }}
    .dot {{ width:10px; height:10px; display:inline-block; border-radius:50%; margin-right:5px; }}
    ol,ul {{ line-height:1.7; }}
    @media (max-width:980px) {{ .cards,.grid2 {{ grid-template-columns:1fr; }} main,header {{ padding-left:16px; padding-right:16px; }} }}
  </style>
</head>
<body>
  <header>
    <h1>智慧营养健康餐厅近半年趋势、同比、环比分析</h1>
    <div class="meta">数据截至 {latest}。近半年：{current.start} 至 {current.end}；环比：{previous.start} 至 {previous.end}；同比：{yoy.start} 至 {yoy.end}。</div>
  </header>
  <main>
    <section class="cards">{cards_html}</section>

    <section class="panel">
      <h2>先看结论</h2>
      <ul>{obs_html}</ul>
      <div class="callout warning">金额口径：当前数据存在大额异常或总包/劳务项目混入，金额趋势只作为辅助。下方金额默认展示剔除 &gt; {AMOUNT_OUTLIER_WAN} 万元项目后的金额，项目数是主判断口径。</div>
    </section>

    <section class="panel">
      <h2>近半年 vs 前6个月 vs 去年同期</h2>
      {svg_compare_bars(compare)}
      {compare_table}
    </section>

    <section class="panel">
      <h2>月度趋势：智慧食堂相关项目</h2>
      {svg_bar_chart(monthly, "月份", "项目数", color="#2563eb")}
    </section>

    <section class="grid2">
      <section class="panel">
        <h2>北京月度趋势</h2>
        {svg_bar_chart(beijing_monthly, "月份", "项目数", height=240, color="#0e7490")}
      </section>
      <section class="panel">
        <h2>江苏月度趋势</h2>
        {svg_bar_chart(jiangsu_monthly, "月份", "项目数", height=240, color="#15803d")}
      </section>
    </section>

    <section class="panel">
      <h2>教委/教育主管部门项目趋势</h2>
      {svg_bar_chart(edu_monthly, "月份", "项目数", color="#b45309")}
      {edu_examples}
    </section>

    <section class="grid2">
      <section class="panel">
        <h2>北京近半年重点项目</h2>
        {beijing_examples}
      </section>
      <section class="panel">
        <h2>江苏近半年重点项目</h2>
        {jiangsu_examples}
      </section>
    </section>

    <section class="panel">
      <h2>重点公司：满客宝、雄伟、小牛、阳光智园</h2>
      {company_table}
    </section>

    {"".join(company_sections)}

    <section class="panel">
      <h2>口径和下一步验证</h2>
      <ol>
        <li>主分析口径是 <strong>strong + medium 智慧食堂相关项目</strong>，用于市场趋势、北京/江苏、教委类项目。</li>
        <li>重点公司口径使用全量文本匹配，因为阳光智园等学校服务项目在当前相关性规则下可能被归为 weak。</li>
        <li>同比、环比都是滚动窗口：近半年对前6个月、近半年对去年同期，不是自然年度。</li>
        <li>下一步若要做销售跟进，应从近半年北京、江苏、教委类项目里筛选 A/B 级证据项目，再逐标回源验证参数、联系人和采购阶段。</li>
      </ol>
    </section>
  </main>
</body>
</html>
"""
    OUTPUT.write_text(html_text, encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
