#!/usr/bin/env python3
"""Build a source-verification-aware trend report for smart-canteen tenders."""

from __future__ import annotations

import csv
import html
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable


ROOT = Path(__file__).resolve().parents[1]
DELIVERABLE = ROOT / "deliverables" / "latest"
FINAL = DELIVERABLE / "final"
PROCESS = DELIVERABLE / "process" / "recent_trend_source_verification"
TRACE = DELIVERABLE / "trace" / "recent_trend_source_verification"
INPUT = DELIVERABLE / "process" / "unified_analysis" / "unified_tender_raw.csv"
VERIFY = PROCESS / "trend_source_verification_results.csv"
HTML_OUT = FINAL / "智慧营养健康餐厅_近半年趋势同比环比分析_来源验证版.html"
SUMMARY_OUT = PROCESS / "verified_trend_compare_summary.csv"
EXAMPLES_OUT = PROCESS / "verified_trend_examples.csv"

SMART_LEVELS = {"strong", "medium"}
AMOUNT_OUTLIER_WAN = 5000
SOURCE_VERIFIED = {
    "already_a_grade_in_local_evidence",
    "verified_trusted_source",
    "verified_public_source",
}
REVIEWABLE = {"candidate_needs_manual_review"}

EDU_AUTH_RE = re.compile(r"教委|教育局|教育体育局|教体局|教育保障|教育委员会|教育事业|教育服务|教育装备")
COMPANY_PATTERNS = {
    "满客宝/正奇晟业": re.compile(r"满客宝|正奇晟业"),
    "雄伟科技/智盘": re.compile(r"雄伟|智盘|杭州雄伟"),
    "南京小牛": re.compile(r"南京小牛|小牛智能|小牛"),
    "阳光智园": re.compile(r"阳光智园"),
}


def parse_date(value: object) -> date | None:
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except Exception:
        return None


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


def parse_float(value: object) -> float:
    text = str(value or "").replace(",", "").strip()
    if not text or text in {"-", "--"}:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def pct(cur: float, base: float) -> str:
    if base == 0:
        return "无基数" if cur else "0.0%"
    return f"{(cur - base) / base * 100:+.1f}%"


def fmt_num(value: float | int) -> str:
    if isinstance(value, int) or abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,}"
    return f"{value:,.1f}"


def esc(value: object) -> str:
    return html.escape(str(value or ""))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def enrich_rows() -> tuple[list[dict[str, object]], dict[str, tuple[date, date]]]:
    rows = read_csv(INPUT)
    verification = {r["market_record_id"]: r for r in read_csv(VERIFY)}
    parsed: list[dict[str, object]] = []
    dates: list[date] = []
    for row in rows:
        d = parse_date(row.get("发布日期"))
        if not d:
            continue
        v = verification.get(row.get("market_record_id", ""), {})
        row["_date"] = d
        row["_amount"] = parse_float(row.get("金额_万元"))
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
                "源站/聚合链接",
            ]
        )
        row["_verification_status"] = v.get("verification_status", "")
        row["_verified_url"] = v.get("verified_url", "")
        row["_verification_score"] = v.get("verification_score", "")
        row["_source_verified"] = row["_verification_status"] in SOURCE_VERIFIED or str(row.get("证据等级", "")).startswith("A-")
        row["_authorized_traceable"] = row["_source_verified"] or str(row.get("证据等级", "")).startswith("B-")
        row["_reviewable"] = row["_authorized_traceable"] or row["_verification_status"] in REVIEWABLE or str(row.get("证据等级", "")).startswith("C-")
        parsed.append(row)
        dates.append(d)
    latest = max(dates)
    current_start = add_months(latest, -6) + timedelta(days=1)
    windows = {
        "current": (current_start, latest),
        "previous": (add_months(current_start, -6), current_start - timedelta(days=1)),
        "yoy": (add_months(current_start, -12), add_months(latest, -12)),
    }
    return parsed, windows


def in_window(row: dict[str, object], window: tuple[date, date]) -> bool:
    d = row["_date"]
    return isinstance(d, date) and window[0] <= d <= window[1]


def is_smart(row: dict[str, object]) -> bool:
    return str(row.get("智慧食堂相关性", "")) in SMART_LEVELS


def is_beijing(row: dict[str, object]) -> bool:
    return is_smart(row) and row.get("省") == "北京"


def is_jiangsu(row: dict[str, object]) -> bool:
    return is_smart(row) and row.get("省") == "江苏"


def is_edu_authority(row: dict[str, object]) -> bool:
    return is_smart(row) and EDU_AUTH_RE.search(str(row.get("_text", ""))) is not None


def company_filter(name: str) -> Callable[[dict[str, object]], bool]:
    pattern = COMPANY_PATTERNS[name]
    return lambda row: pattern.search(str(row.get("_text", ""))) is not None


def count_rows(rows: list[dict[str, object]], window: tuple[date, date], filt: Callable[[dict[str, object]], bool], tier: str) -> list[dict[str, object]]:
    selected = [r for r in rows if in_window(r, window) and filt(r)]
    if tier == "source_verified":
        selected = [r for r in selected if r["_source_verified"]]
    elif tier == "authorized_traceable":
        selected = [r for r in selected if r["_authorized_traceable"]]
    elif tier == "reviewable":
        selected = [r for r in selected if r["_reviewable"]]
    return selected


def calc(rows: list[dict[str, object]], windows: dict[str, tuple[date, date]], filt: Callable[[dict[str, object]], bool], tier: str) -> dict[str, object]:
    out: dict[str, object] = {}
    for key, window in windows.items():
        selected = count_rows(rows, window, filt, tier)
        out[key] = selected
        out[f"{key}_count"] = len(selected)
        out[f"{key}_amount_clean"] = round(sum(float(r["_amount"]) for r in selected if 0 < float(r["_amount"]) <= AMOUNT_OUTLIER_WAN), 2)
    return out


def compact_counter(rows: list[dict[str, object]], field: str, limit: int = 5) -> str:
    c = Counter(str(r.get(field, "") or "未知") for r in rows)
    return "；".join(f"{k}({v})" for k, v in c.most_common(limit))


def table(headers: list[str], rows: list[list[object]]) -> str:
    th = "".join(f"<th>{esc(h)}</th>" for h in headers)
    trs = []
    for row in rows:
        trs.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"


def main() -> None:
    rows, windows = enrich_rows()
    definitions: list[tuple[str, Callable[[dict[str, object]], bool], str]] = [
        ("全国智慧食堂/智慧餐厅相关", is_smart, "strong+medium 相关性"),
        ("北京", is_beijing, "省份=北京且智慧食堂相关"),
        ("江苏", is_jiangsu, "省份=江苏且智慧食堂相关"),
        ("教委/教育局/教育主管", is_edu_authority, "文本命中教委/教育局/教体局等"),
    ]
    for name in COMPANY_PATTERNS:
        definitions.append((name, company_filter(name), "竞品/供应商/正文文本命中"))

    tiers = [
        ("old_mixed", "旧版混合口径"),
        ("source_verified", "源站已验证/A类"),
        ("authorized_traceable", "A类+B授权正文可追溯"),
        ("reviewable", "A+B+C候选待复核"),
    ]

    summary_rows: list[dict[str, object]] = []
    for label, filt, note in definitions:
        for tier_key, tier_label in tiers:
            stat = calc(rows, windows, filt, tier_key)
            cur = int(stat["current_count"])
            prev = int(stat["previous_count"])
            yoy = int(stat["yoy_count"])
            summary_rows.append(
                {
                    "对象": label,
                    "口径": tier_label,
                    "近半年项目数": cur,
                    "上一半年项目数": prev,
                    "去年同期项目数": yoy,
                    "环比": pct(cur, prev),
                    "同比": pct(cur, yoy),
                    "近半年金额_万元_剔除大额": stat["current_amount_clean"],
                    "近半年阶段TOP": compact_counter(stat["current"], "阶段"),
                    "近半年省份TOP": compact_counter(stat["current"], "省"),
                    "说明": note,
                }
            )

    fields = list(summary_rows[0].keys())
    write_csv(SUMMARY_OUT, summary_rows, fields)

    examples: list[dict[str, object]] = []
    focus_filter = is_smart
    for row in count_rows(rows, windows["current"], focus_filter, "reviewable"):
        examples.append(
            {
                "发布日期": row.get("发布日期", ""),
                "省": row.get("省", ""),
                "项目名称": row.get("项目名称", ""),
                "需求方": row.get("需求方", ""),
                "金额_万元": row.get("金额_万元", ""),
                "证据等级": row.get("证据等级", ""),
                "验证状态": row.get("_verification_status", ""),
                "验证URL": row.get("_verified_url", ""),
                "源站/聚合链接": row.get("源站/聚合链接", ""),
                "追溯说明": row.get("追溯说明", ""),
            }
        )
    write_csv(EXAMPLES_OUT, examples, list(examples[0].keys()) if examples else ["项目名称"])

    status_counts = Counter(str(r.get("_verification_status", "") or "not_in_verification_scope") for r in rows)
    current_smart = count_rows(rows, windows["current"], is_smart, "old_mixed")
    cur_status_counts = Counter(str(r.get("_verification_status", "") or "not_in_verification_scope") for r in current_smart)

    summary_table_rows = []
    for item in summary_rows:
        if item["口径"] in {"旧版混合口径", "源站已验证/A类", "A类+B授权正文可追溯"}:
            summary_table_rows.append(
                [
                    esc(item["对象"]),
                    esc(item["口径"]),
                    fmt_num(item["近半年项目数"]),
                    fmt_num(item["上一半年项目数"]),
                    fmt_num(item["去年同期项目数"]),
                    esc(item["环比"]),
                    esc(item["同比"]),
                    fmt_num(item["近半年金额_万元_剔除大额"]),
                ]
            )

    status_rows = [[esc(k), fmt_num(v)] for k, v in status_counts.most_common()]
    cur_status_rows = [[esc(k), fmt_num(v)] for k, v in cur_status_counts.most_common()]

    example_rows = []
    for ex in examples[:80]:
        url = str(ex.get("验证URL") or ex.get("源站/聚合链接") or "")
        link = f'<a href="{esc(url)}">打开</a>' if url.startswith("http") else ""
        example_rows.append(
            [
                esc(ex["发布日期"]),
                esc(ex["省"]),
                esc(ex["项目名称"]),
                esc(ex["需求方"]),
                esc(ex["证据等级"]),
                esc(ex["验证状态"]),
                link,
            ]
        )

    generated_at = datetime.now().isoformat(timespec="seconds")
    css = """
    body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;margin:0;background:#f8fafc;color:#0f172a}
    main{max-width:1180px;margin:0 auto;padding:32px 22px 56px}
    h1{font-size:30px;margin:0 0 8px}
    h2{font-size:20px;margin:34px 0 12px}
    p{line-height:1.7;color:#334155}
    .warn{background:#fff7ed;border:1px solid #fed7aa;padding:14px 16px;border-radius:8px;color:#7c2d12}
    .grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:18px 0}
    .metric{background:white;border:1px solid #e2e8f0;border-radius:8px;padding:14px}
    .metric .v{font-size:26px;font-weight:700;margin-top:6px}
    .metric .k{color:#475569;font-size:13px}
    table{width:100%;border-collapse:collapse;background:white;border:1px solid #e2e8f0;border-radius:8px;overflow:hidden;font-size:13px}
    th,td{padding:9px 10px;border-bottom:1px solid #e2e8f0;text-align:left;vertical-align:top}
    th{background:#e2e8f0;color:#0f172a}
    tr:last-child td{border-bottom:0}
    a{color:#075985;text-decoration:none}
    .small{font-size:12px;color:#64748b}
    @media(max-width:800px){.grid{grid-template-columns:1fr}main{padding:22px 14px}table{font-size:12px}}
    """
    HTML_OUT.write_text(
        f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>智慧营养健康餐厅趋势分析：来源验证版</title>
  <style>{css}</style>
</head>
<body>
<main>
  <h1>智慧营养健康餐厅：近半年趋势同比环比分析（来源验证版）</h1>
  <p class="small">生成时间：{esc(generated_at)}；窗口：近半年 {windows['current'][0]} 至 {windows['current'][1]}，上一半年 {windows['previous'][0]} 至 {windows['previous'][1]}，去年同期 {windows['yoy'][0]} 至 {windows['yoy'][1]}。</p>
  <div class="warn">这版报告不再把所有乙方宝/千里马授权导出数据直接当成“已源站验证”。旧版混合口径用于看市场线索规模；源站已验证/A类用于看确定事实；A+B授权正文可追溯用于保留销售情报，但必须接受“未回到官方源站”的限制。</div>
  <div class="grid">
    <div class="metric"><div class="k">近半年旧版混合口径智慧食堂项目数</div><div class="v">{fmt_num(len(current_smart))}</div></div>
    <div class="metric"><div class="k">近半年源站已验证/A类</div><div class="v">{fmt_num(len(count_rows(rows, windows['current'], is_smart, 'source_verified')))}</div></div>
    <div class="metric"><div class="k">近半年 A+B 授权正文可追溯</div><div class="v">{fmt_num(len(count_rows(rows, windows['current'], is_smart, 'authorized_traceable')))}</div></div>
  </div>
  <h2>核心对比</h2>
  {table(['对象','口径','近半年','上一半年','去年同期','环比','同比','近半年金额(万元,剔除大额)'], summary_table_rows)}
  <h2>验证状态总览</h2>
  {table(['验证状态','全量行数'], status_rows)}
  <h2>近半年智慧食堂样本验证状态</h2>
  {table(['验证状态','近半年行数'], cur_status_rows)}
  <h2>近半年可追溯样本明细（前80条）</h2>
  {table(['日期','省份','项目名称','需求方','证据等级','验证状态','链接'], example_rows)}
  <p class="small">过程文件：{esc(SUMMARY_OUT)}；样本明细：{esc(EXAMPLES_OUT)}；源站验证结果：{esc(VERIFY)}。</p>
</main>
</body>
</html>
""",
        encoding="utf-8",
    )
    manifest = {
        "generated_at": generated_at,
        "html": str(HTML_OUT),
        "summary_csv": str(SUMMARY_OUT),
        "examples_csv": str(EXAMPLES_OUT),
        "input": str(INPUT),
        "verification": str(VERIFY),
        "windows": {k: {"start": str(v[0]), "end": str(v[1])} for k, v in windows.items()},
        "status_counts": dict(status_counts),
        "current_smart_status_counts": dict(cur_status_counts),
    }
    (TRACE / "verified_trend_report_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
