#!/usr/bin/env python3
"""Build one integrated smart-canteen market, tender, competitor, and product workbook.

The workbook is intentionally organized around the user's reference competitor
research structure: market trend, buyer/channel, company, product, front hall,
back kitchen, hardware, cases, then raw tender evidence.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, PieChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo


ROOT = Path(__file__).resolve().parents[1]
DELIVERABLE = ROOT / "deliverables" / "latest"
PROCESS = DELIVERABLE / "process"
FINAL = DELIVERABLE / "final"
UNIFIED_PROCESS = PROCESS / "unified_analysis"
UNIFIED_TRACE = DELIVERABLE / "trace" / "unified_analysis"


INPUTS = {
    "market": PROCESS / "market_project_dashboard.csv",
    "detail": PROCESS / "bottom_up_deep_dive" / "bottom_up_tender_detail_full.csv",
    "source_log": PROCESS / "bottom_up_deep_dive" / "source_fetch_log.csv",
    "attachment_log": PROCESS / "bottom_up_deep_dive" / "attachment_index.csv",
    "coverage": PROCESS / "bottom_up_deep_dive" / "coverage_summary.csv",
    "product_signal": PROCESS / "bottom_up_deep_dive" / "product_item_signal_full.csv",
    "buyer_summary": PROCESS / "buyer_demand_summary.csv",
    "product_summary": PROCESS / "product_signal_summary.csv",
    "competitor_summary": PROCESS / "competitor_signal_summary.csv",
    "reference_company": PROCESS / "competitor_research" / "reference_company_overview.csv",
    "reference_modules": PROCESS / "competitor_research" / "reference_modules_long.csv",
    "strategy": PROCESS / "competitor_research" / "strategy_synthesis.csv",
    "tender_item_matrix": PROCESS / "competitor_research" / "tender_item_matrix.csv",
    "haidian_findings": PROCESS / "school_food_safety_cases" / "key_findings.csv",
    "haidian_items": PROCESS / "school_food_safety_cases" / "haidian_items.csv",
    "haidian_software": PROCESS / "school_food_safety_cases" / "haidian_software_requirements.csv",
    "haidian_key_points": PROCESS / "school_food_safety_cases" / "haidian_bid_key_points.csv",
    "haidian_competitors": PROCESS / "school_food_safety_cases" / "haidian_competitors.csv",
    "haidian_gap_actions": PROCESS / "school_food_safety_cases" / "haidian_gap_actions.csv",
    "yangguang_projects": PROCESS / "school_food_safety_cases" / "yangguang_projects.csv",
    "yangguang_functions": PROCESS / "school_food_safety_cases" / "yangguang_function_pool.csv",
    "product_clusters": PROCESS / "school_food_safety_cases" / "product_clusters.csv",
    "reference_workbook": DELIVERABLE
    / "trace"
    / "user_reference_files"
    / "智慧营养健康餐厅竞品公司调研汇总表.xlsx",
}


OUTPUT = FINAL / "智慧营养健康餐厅_招投标竞品产品统一分析总表.xlsx"


HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
SUBHEADER_FILL = PatternFill("solid", fgColor="D9EAF7")
ACCENT_FILL = PatternFill("solid", fgColor="FFF2CC")
GREEN_FILL = PatternFill("solid", fgColor="E2F0D9")
RED_FILL = PatternFill("solid", fgColor="FCE4D6")
WHITE_FONT = Font(color="FFFFFF", bold=True)
BOLD = Font(bold=True)
TITLE_FONT = Font(size=16, bold=True, color="1F4E78")
THIN = Side(style="thin", color="D9E2F3")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0].keys()) if rows else []
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def clean(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def short(text: str, limit: int = 240) -> str:
    text = clean(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


def to_number(value: Any) -> float:
    text = clean(value).replace(",", "")
    if not text or text in {"-", "--", "None"}:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def amount_wan(value: Any) -> float:
    return round(to_number(value) / 10000, 2)


def split_terms(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"[；;、,，|/]+", clean(text)) if x.strip()]


def buyer_segment(row: dict[str, str]) -> str:
    text = " ".join(
        [
            row.get("buyer_name", ""),
            row.get("project_name", ""),
            row.get("demand_tags", ""),
            row.get("keyword_tags", ""),
        ]
    )
    rules = [
        ("教育/学校", r"学校|学院|大学|教育|教委|教体|幼儿园|中学|小学|职校|高校"),
        ("政府/机关事业", r"机关|政府|事务|公安|法院|检察|局|中心|管理处"),
        ("金融/银行", r"银行|建行|农行|中行|工行|邮储|招行|农商|保险|金融"),
        ("医院/医疗", r"医院|医科|卫生|疾控|护理"),
        ("企业园区/物业", r"公司|集团|园区|物业|产业园|工厂|厂区|职工"),
        ("军队/部队", r"部队|某单位|军|武警|营区"),
        ("社区/养老", r"社区|养老|助餐|街道"),
        ("餐饮供应链", r"餐饮|食材|原材料|配送|供应链"),
    ]
    for label, pattern in rules:
        if re.search(pattern, text):
            return label
    return "其他"


def product_domain(text: str) -> str:
    text = clean(text)
    rules = [
        ("前厅-结算/支付/消费", r"结算|消费|支付|收银|餐台|餐盘|称重|自助|点餐|订餐|充值|一卡通|人脸|扫码|取餐|叫号"),
        ("前厅-营养健康", r"营养|健康|膳食|体测|体成分|运动|饮食报告|推荐"),
        ("后厨-食安监管", r"食安|食品安全|晨检|留样|消毒|陪餐|废弃物|农残|卫生|巡检|明厨亮灶"),
        ("后厨-采购进销存", r"进销存|采购|供应商|库存|入库|出库|盘点|验收|订单|商品|价格|经费|食材"),
        ("后厨-视频AI/物联", r"摄像|视频|AI|行为|传感|温湿度|烟雾|燃气|物联|网关|算法|NVR|交换机"),
        ("平台-监管/集成/大屏", r"平台|系统|监管|驾驶舱|大屏|中台|接口|集成|数据|报表|多端|教委|教育局"),
        ("硬件-厨具/设备", r"蒸烤箱|炒菜机|洗消|餐柜|留样柜|验货机|手持机|闸机|终端|路由器|硬盘|机柜|设备"),
    ]
    for label, pattern in rules:
        if re.search(pattern, text, re.I):
            return label
    return "未分类"


def evidence_grade(detail: dict[str, str]) -> str:
    tier = detail.get("best_evidence_tier", "")
    status = detail.get("deep_dive_status", "")
    if tier in {"source_origin_public_fetch", "local_public_raw_html"}:
        return "A-源站/本地公开正文"
    if detail.get("attachment_count") not in {"", "0", 0}:
        return "A-附件证据"
    if tier == "authorized_export_body":
        return "B-授权导出正文"
    if tier == "origin_candidate_snippet":
        return "C-聚合页/候选线索"
    if status == "no_detail_evidence":
        return "D-无可验证详情"
    return "C-待复核证据"


def normalize_competitor_name(name: str) -> str:
    text = clean(name)
    aliases = [
        ("南京小牛", "南京小牛"),
        ("小牛", "南京小牛"),
        ("雄伟", "雄伟科技/智盘"),
        ("智盘", "雄伟科技/智盘"),
        ("云澎", "浙江云澎"),
        ("校联", "浙江校联"),
        ("满客宝", "满客宝"),
        ("正奇晟业", "满客宝"),
        ("朴食", "朴食科技"),
        ("派客", "朴食科技"),
        ("优信", "北京优信无限"),
        ("平安云厨", "平安云厨"),
        ("阳光智园", "阳光智园"),
        ("正元智慧", "正元智慧"),
        ("海康", "海康威视"),
        ("新开普", "新开普"),
    ]
    for key, val in aliases:
        if key in text:
            return val
    return text.split(" ")[0].split("\n")[0]


def reference_sheet_index(path: Path) -> list[dict[str, Any]]:
    """Read sheet names and dimensions directly from xlsx XML, avoiding bad styles."""
    from zipfile import ZipFile
    import xml.etree.ElementTree as ET

    if not path.exists():
        return []
    ns = {
        "a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
        "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    }
    rel_ns = {"pr": "http://schemas.openxmlformats.org/package/2006/relationships"}
    rows: list[dict[str, Any]] = []
    with ZipFile(path) as z:
        workbook = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        relmap = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels.findall("pr:Relationship", rel_ns)}
        for sheet in workbook.findall("a:sheets/a:sheet", ns):
            rid = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            target = "xl/" + relmap[rid].lstrip("/").replace("../", "")
            sheet_xml = ET.fromstring(z.read(target))
            row_count = len(sheet_xml.findall("a:sheetData/a:row", ns))
            max_col = 0
            for row in sheet_xml.findall("a:sheetData/a:row", ns):
                max_col = max(max_col, len(row.findall("a:c", ns)))
            rows.append(
                {
                    "sheet_name": sheet.attrib["name"],
                    "row_count": row_count,
                    "max_col_count": max_col,
                    "source": "用户参考Excel",
                }
            )
    return rows


def compact_counter(counter: Counter[str], limit: int = 8) -> str:
    return "；".join(f"{k}({v})" for k, v in counter.most_common(limit) if k)


def write_table(
    ws,
    title: str,
    rows: list[dict[str, Any]],
    fields: list[str] | None = None,
    start_row: int = 1,
    table_name: str | None = None,
    max_width: int = 60,
) -> int:
    ws.cell(start_row, 1, title)
    ws.cell(start_row, 1).font = TITLE_FONT
    start = start_row + 1
    if fields is None:
        fields = list(rows[0].keys()) if rows else []
    for c, field in enumerate(fields, 1):
        cell = ws.cell(start, c, field)
        cell.fill = HEADER_FILL
        cell.font = WHITE_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    for r_idx, row in enumerate(rows, start + 1):
        for c_idx, field in enumerate(fields, 1):
            val = row.get(field, "")
            cell = ws.cell(r_idx, c_idx, val)
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = BORDER
            if isinstance(val, (int, float)):
                cell.number_format = "#,##0.00" if isinstance(val, float) else "#,##0"
    if rows and table_name:
        end = start + len(rows)
        ref = f"A{start}:{get_column_letter(len(fields))}{end}"
        tab = Table(displayName=table_name, ref=ref)
        tab.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        ws.add_table(tab)
    ws.freeze_panes = f"A{start + 1}"
    for i, field in enumerate(fields, 1):
        sample = [str(row.get(field, "")) for row in rows[:80]]
        width = min(max_width, max(10, min(35, len(str(field)) + 4), max((min(len(x), max_width) for x in sample), default=10) + 2))
        ws.column_dimensions[get_column_letter(i)].width = width
    return start + len(rows) + 3


def style_sheet(ws, zoom: int = 85) -> None:
    ws.sheet_view.zoomScale = zoom
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = cell.alignment.copy(vertical="top", wrap_text=True)


def add_metric_block(ws, metrics: list[tuple[str, Any, str]], start_row: int = 2) -> None:
    ws.cell(1, 1, "智慧营养健康餐厅统一分析总览")
    ws.cell(1, 1).font = TITLE_FONT
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=8)
    for idx, (label, value, note) in enumerate(metrics):
        row = start_row + (idx // 4) * 4
        col = 1 + (idx % 4) * 2
        ws.cell(row, col, label)
        ws.cell(row + 1, col, value)
        ws.cell(row + 2, col, note)
        ws.merge_cells(start_row=row, start_column=col, end_row=row, end_column=col + 1)
        ws.merge_cells(start_row=row + 1, start_column=col, end_row=row + 1, end_column=col + 1)
        ws.merge_cells(start_row=row + 2, start_column=col, end_row=row + 2, end_column=col + 1)
        for r in range(row, row + 3):
            for c in range(col, col + 2):
                ws.cell(r, c).border = BORDER
                ws.cell(r, c).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.cell(row, col).fill = HEADER_FILL
        ws.cell(row, col).font = WHITE_FONT
        ws.cell(row + 1, col).font = Font(size=14, bold=True, color="1F4E78")
        ws.cell(row + 2, col).fill = SUBHEADER_FILL


def main() -> None:
    FINAL.mkdir(parents=True, exist_ok=True)
    UNIFIED_PROCESS.mkdir(parents=True, exist_ok=True)
    UNIFIED_TRACE.mkdir(parents=True, exist_ok=True)

    market = read_csv(INPUTS["market"])
    details = read_csv(INPUTS["detail"])
    detail_by_id = {r.get("market_record_id", ""): r for r in details}
    product_signals = read_csv(INPUTS["product_signal"])
    competitor_summary = read_csv(INPUTS["competitor_summary"])
    buyer_summary = read_csv(INPUTS["buyer_summary"])
    product_summary = read_csv(INPUTS["product_summary"])
    reference_companies = read_csv(INPUTS["reference_company"])
    reference_modules = read_csv(INPUTS["reference_modules"])
    strategy_rows = read_csv(INPUTS["strategy"])
    tender_item_matrix = read_csv(INPUTS["tender_item_matrix"])
    haidian_findings = read_csv(INPUTS["haidian_findings"])
    haidian_items = read_csv(INPUTS["haidian_items"])
    haidian_software = read_csv(INPUTS["haidian_software"])
    haidian_key_points = read_csv(INPUTS["haidian_key_points"])
    haidian_competitors = read_csv(INPUTS["haidian_competitors"])
    haidian_gap_actions = read_csv(INPUTS["haidian_gap_actions"])
    yangguang_projects = read_csv(INPUTS["yangguang_projects"])
    yangguang_functions = read_csv(INPUTS["yangguang_functions"])
    product_clusters = read_csv(INPUTS["product_clusters"])
    source_log = read_csv(INPUTS["source_log"])
    attachment_log = read_csv(INPUTS["attachment_log"])
    coverage = read_csv(INPUTS["coverage"])
    ref_sheet_index = reference_sheet_index(INPUTS["reference_workbook"])

    unified_tenders: list[dict[str, Any]] = []
    for row in market:
        rid = row.get("market_record_id", "")
        detail = detail_by_id.get(rid, {})
        merged = {
            "market_record_id": rid,
            "发布日期": row.get("publish_date_latest", ""),
            "阶段": row.get("current_stage", ""),
            "省": row.get("province", ""),
            "市": row.get("city", ""),
            "区县": row.get("district", ""),
            "需求方": row.get("buyer_name", ""),
            "需求方类型": buyer_segment(row),
            "中标/供应商": row.get("winner_name", ""),
            "金额_万元": amount_wan(row.get("amount_yuan", "")),
            "项目名称": row.get("project_name", ""),
            "市场标签": row.get("keyword_tags", ""),
            "需求标签": row.get("demand_tags", ""),
            "产品标签": row.get("product_tags", ""),
            "智慧食堂相关性": detail.get("smart_relevance_level", ""),
            "详情状态": detail.get("deep_dive_status", ""),
            "证据等级": evidence_grade(detail),
            "最佳证据层": detail.get("best_evidence_tier", ""),
            "需求摘要": detail.get("requirements_summary", ""),
            "参数摘要": detail.get("parameter_summary", ""),
            "前厅软件": detail.get("front_hall_software", ""),
            "前厅硬件": detail.get("front_hall_hardware", ""),
            "后厨软件": detail.get("back_kitchen_software", ""),
            "后厨硬件": detail.get("back_kitchen_hardware", ""),
            "平台集成": detail.get("platform_integration", ""),
            "AI/数据能力": detail.get("ai_data_capability", ""),
            "参数触发词": detail.get("parameter_terms", ""),
            "硬件设备触发词": detail.get("hardware_device_mentions", ""),
            "软件模块触发词": detail.get("software_module_mentions", ""),
            "竞品/中标方": detail.get("competitor_or_winner", "") or row.get("competitor_match", ""),
            "源站/聚合链接": detail.get("source_urls", "") or row.get("source_urls", ""),
            "原始候选链接": detail.get("origin_urls", ""),
            "附件路径": detail.get("attachment_paths", ""),
            "追溯说明": detail.get("trace_note", ""),
        }
        unified_tenders.append(merged)

    status_counter = Counter(r["详情状态"] for r in unified_tenders)
    grade_counter = Counter(r["证据等级"] for r in unified_tenders)
    relevance_counter = Counter(r["智慧食堂相关性"] for r in unified_tenders)
    segment_counter = Counter(r["需求方类型"] for r in unified_tenders)
    stage_counter = Counter(r["阶段"] for r in unified_tenders)
    province_counter = Counter(r["省"] for r in unified_tenders)

    month_summary: dict[str, dict[str, Any]] = {}
    for r in unified_tenders:
        date = r["发布日期"]
        month = date[:7] if re.match(r"\d{4}-\d{2}", date) else "未知"
        bucket = month_summary.setdefault(
            month,
            {"月份": month, "项目数": 0, "金额_万元": 0.0, "强相关": 0, "已抽详情": 0, "招标/采购阶段": 0, "中标/合同阶段": 0},
        )
        bucket["项目数"] += 1
        bucket["金额_万元"] += r["金额_万元"]
        if r["智慧食堂相关性"] == "strong":
            bucket["强相关"] += 1
        if r["详情状态"] == "detail_extracted":
            bucket["已抽详情"] += 1
        if any(x in r["阶段"] for x in ["招标", "采购", "意向", "征集"]):
            bucket["招标/采购阶段"] += 1
        if any(x in r["阶段"] for x in ["中标", "合同", "候选"]):
            bucket["中标/合同阶段"] += 1
    month_rows = sorted(month_summary.values(), key=lambda x: x["月份"])

    segment_rows = []
    segment_stage = defaultdict(Counter)
    segment_amount = defaultdict(float)
    segment_examples: dict[str, str] = {}
    for r in unified_tenders:
        seg = r["需求方类型"]
        segment_stage[seg][r["阶段"]] += 1
        segment_amount[seg] += r["金额_万元"]
        segment_examples.setdefault(seg, r["项目名称"])
    for seg, count in segment_counter.most_common():
        segment_rows.append(
            {
                "需求方类型": seg,
                "项目数": count,
                "金额_万元": round(segment_amount[seg], 2),
                "阶段结构": compact_counter(segment_stage[seg]),
                "代表项目": segment_examples.get(seg, ""),
            }
        )

    province_rows = [
        {"省份": k or "未知", "项目数": v, "金额_万元": round(sum(r["金额_万元"] for r in unified_tenders if (r["省"] or "未知") == (k or "未知")), 2)}
        for k, v in province_counter.most_common(30)
    ]
    stage_rows = [
        {"阶段": k or "未知", "项目数": v, "金额_万元": round(sum(r["金额_万元"] for r in unified_tenders if (r["阶段"] or "未知") == (k or "未知")), 2)}
        for k, v in stage_counter.most_common(30)
    ]

    product_domain_counter: Counter[str] = Counter()
    product_examples: dict[str, str] = {}
    for r in product_signals:
        text = " ".join([r.get("item_name", ""), r.get("category_guess", ""), r.get("project_name", "")])
        domain = product_domain(text)
        product_domain_counter[domain] += 1
        product_examples.setdefault(domain, r.get("item_name", "") or r.get("project_name", ""))
    for r in unified_tenders:
        for field in ["前厅软件", "前厅硬件", "后厨软件", "后厨硬件", "平台集成", "AI/数据能力", "硬件设备触发词", "软件模块触发词"]:
            if clean(r.get(field, "")):
                domain = product_domain(r[field])
                product_domain_counter[domain] += 1
                product_examples.setdefault(domain, short(r[field], 120))
    product_domain_rows = [
        {"产品域": k, "信号数": v, "代表信号": product_examples.get(k, "")}
        for k, v in product_domain_counter.most_common()
    ]

    competitor_ref: dict[str, dict[str, str]] = {}
    for row in reference_companies:
        key = normalize_competitor_name(row.get("competitor_short") or row.get("competitor") or row.get("alias", ""))
        competitor_ref[key] = row
    competitor_rows: list[dict[str, Any]] = []
    seen_competitors = set()
    for row in competitor_summary:
        key = normalize_competitor_name(row.get("company_name", "") or row.get("matched_alias", ""))
        ref = competitor_ref.get(key, {})
        seen_competitors.add(key)
        competitor_rows.append(
            {
                "公司/品牌": key,
                "市场项目数": to_number(row.get("project_count")),
                "市场金额_万元": amount_wan(row.get("amount_total_yuan")),
                "最新日期": row.get("latest_publish_date", ""),
                "竞品类型": row.get("competitor_class", ""),
                "招投标细分": row.get("segment", ""),
                "样例项目": row.get("sample_project", ""),
                "参考表定位": ref.get("positioning", ""),
                "参考表产品线": ref.get("product_lines", ""),
                "参考表价格": ref.get("pricing", ""),
                "优势": ref.get("strengths", ""),
                "弱点": ref.get("weaknesses", ""),
                "康比特切入动作": ref.get("cpt_entry", ""),
                "证据状态": row.get("review_status", ""),
            }
        )
    for key, ref in competitor_ref.items():
        if key not in seen_competitors:
            competitor_rows.append(
                {
                    "公司/品牌": key,
                    "市场项目数": 0,
                    "市场金额_万元": 0,
                    "最新日期": "",
                    "竞品类型": "参考表竞品",
                    "招投标细分": "",
                    "样例项目": "",
                    "参考表定位": ref.get("positioning", ""),
                    "参考表产品线": ref.get("product_lines", ""),
                    "参考表价格": ref.get("pricing", ""),
                    "优势": ref.get("strengths", ""),
                    "弱点": ref.get("weaknesses", ""),
                    "康比特切入动作": ref.get("cpt_entry", ""),
                    "证据状态": "from_user_reference",
                }
            )

    module_rows = []
    for row in reference_modules:
        text = row.get("evidence_text", "")
        module_rows.append(
            {
                "来源": "用户竞品参考表",
                "维度": row.get("domain", ""),
                "产品域": product_domain(text),
                "模块/证据": text,
                "来源sheet": row.get("source_sheet", ""),
                "行号": row.get("row_no", ""),
            }
        )
    for row in product_signals:
        module_rows.append(
            {
                "来源": "全量招投标详情",
                "维度": row.get("category_guess", ""),
                "产品域": product_domain(row.get("item_name", "") + " " + row.get("category_guess", "")),
                "模块/证据": row.get("item_name", ""),
                "来源sheet": row.get("project_name", ""),
                "行号": row.get("market_record_id", ""),
            }
        )
    for row in haidian_software:
        module_rows.append(
            {
                "来源": "海淀校园食安项目",
                "维度": row.get("cluster", ""),
                "产品域": product_domain(row.get("requirement", "") + " " + row.get("module", "")),
                "模块/证据": short(row.get("module", "") + " | " + row.get("requirement", ""), 900),
                "来源sheet": row.get("source_sheet", ""),
                "行号": row.get("row_no", ""),
            }
        )
    for row in yangguang_functions:
        module_rows.append(
            {
                "来源": "阳光智园8项目",
                "维度": row.get("cluster", ""),
                "产品域": product_domain(row.get("requirement_text", "") + " " + row.get("module", "")),
                "模块/证据": short(row.get("module", "") + " | " + row.get("requirement_text", ""), 900),
                "来源sheet": row.get("project", ""),
                "行号": row.get("row_no", ""),
            }
        )

    front_rows = [r for r in module_rows if "前厅" in r["维度"] or r["产品域"].startswith("前厅")]
    back_rows = [
        r
        for r in module_rows
        if any(x in r["维度"] + r["产品域"] for x in ["后厨", "食安", "进销存", "采购", "明厨", "监管", "物联"])
    ]

    hardware_rows: list[dict[str, Any]] = []
    for row in haidian_items:
        text = " ".join([row.get("item_name", ""), row.get("item_type", ""), row.get("key_parameters", "")])
        if "硬件" in text or product_domain(text).startswith("硬件") or "视频AI" in row.get("cluster", ""):
            hardware_rows.append(
                {
                    "来源": "海淀4800万级项目",
                    "设备/产品": row.get("item_name", ""),
                    "分类": row.get("item_type", ""),
                    "品牌/厂商": " / ".join(x for x in [row.get("brand", ""), row.get("manufacturer", "")] if x),
                    "型号": row.get("model", ""),
                    "单价": to_number(row.get("unit_price_yuan")),
                    "数量": to_number(row.get("quantity")),
                    "金额": to_number(row.get("amount_yuan")),
                    "参数/要求": row.get("key_parameters", ""),
                    "产品域": product_domain(text),
                }
            )
    for row in unified_tenders:
        text = row.get("硬件设备触发词", "") or row.get("前厅硬件", "") or row.get("后厨硬件", "")
        if clean(text):
            hardware_rows.append(
                {
                    "来源": "全量招投标详情",
                    "设备/产品": short(text, 160),
                    "分类": "招投标触发词",
                    "品牌/厂商": row.get("竞品/中标方", ""),
                    "型号": "",
                    "单价": "",
                    "数量": "",
                    "金额": "",
                    "参数/要求": short(row.get("参数摘要", "") or row.get("需求摘要", ""), 500),
                    "产品域": product_domain(text),
                }
            )

    case_rows: list[dict[str, Any]] = []
    for row in haidian_findings:
        case_rows.append(
            {
                "案例": "海淀区校园食安项目",
                "问题": row.get("question", ""),
                "结论": row.get("answer", ""),
                "证据": row.get("evidence", ""),
                "动作": row.get("action", ""),
            }
        )
    for row in yangguang_projects:
        case_rows.append(
            {
                "案例": "阳光智园-" + row.get("project", ""),
                "问题": "产品形态",
                "结论": row.get("product_shape", ""),
                "证据": row.get("top_clusters", ""),
                "动作": "按教育局监管型校园食安平台拆模块、拆角色、拆硬件接口。",
            }
        )

    opportunity_rows = [
        {
            "优先级": "P0",
            "机会主题": "前厅结算入口 + 营养健康差异化",
            "证据": "参考表显示竞品普遍以前厅结算为入口；全量招投标中智慧食堂/软件平台/硬件设备信号高频。",
            "判断": "只做营养不够，需要把营养嵌入结算、订餐、报告和运营闭环。",
            "销售/产品动作": "形成基础结算包、营养增强包、食安进销存扩展包三档报价。",
        },
        {
            "优先级": "P0",
            "机会主题": "校园食安监管平台",
            "证据": "海淀项目和阳光智园8项目均指向教育局端、学校端、供应商端、家长端、多端监管。",
            "判断": "校园项目不是单一食堂收银，而是监管平台 + 食安日常台账 + 采购经费 + 明厨亮灶。",
            "销售/产品动作": "按教育局监管、学校执行、供应商履约、家长透明四类角色准备方案。",
        },
        {
            "优先级": "P1",
            "机会主题": "硬件参数库和集成商生态",
            "证据": "海淀项目中海康、正元、鼎合思锐、灵孩等分工明显，硬件参数成为评分/交付门槛。",
            "判断": "硬件不是附属清单，而是投标评分、项目预算和交付风险的核心。",
            "销售/产品动作": "建立摄像机、留样柜、验货秤、网关、行为算法终端、库管手持机参数库。",
        },
        {
            "优先级": "P1",
            "机会主题": "银行/保险/金融渠道共建",
            "证据": "参考表提到银行/保险投资方；市场记录中银行、建行、中行、农行、邮储等智慧食堂场景多次出现。",
            "判断": "部分客户购买力来自金融场景建设，不应只找学校/机关后勤。",
            "销售/产品动作": "准备金融机构联合场景包：设备投放、支付结算、健康服务、数据看板。",
        },
    ]

    source_rows = []
    for row in source_log:
        source_rows.append(
            {
                "类型": "源站页面",
                "状态": row.get("fetch_status", ""),
                "HTTP": row.get("http_status", ""),
                "URL": row.get("origin_url", ""),
                "交付包路径": row.get("deliverable_local_path", "") or row.get("local_path", ""),
                "SHA256": row.get("sha256", ""),
                "说明": row.get("evidence_reason", ""),
            }
        )
    for row in attachment_log:
        source_rows.append(
            {
                "类型": "附件",
                "状态": row.get("fetch_status", ""),
                "HTTP": row.get("http_status", ""),
                "URL": row.get("attachment_url", ""),
                "交付包路径": row.get("deliverable_local_path", "") or row.get("local_path", ""),
                "SHA256": row.get("sha256", ""),
                "说明": row.get("project_name", ""),
            }
        )

    workbook = Workbook()
    default = workbook.active
    workbook.remove(default)

    ws = workbook.create_sheet("00_统一总览")
    metrics = [
        ("市场记录", len(unified_tenders), "原始招投标项目去重后记录"),
        ("强相关项目", relevance_counter.get("strong", 0), "智慧食堂强相关"),
        ("已抽详情", status_counter.get("detail_extracted", 0), "可直接阅读需求/参数"),
        ("产品信号", len(product_signals), "软件/硬件/模块信号"),
        ("源站成功", sum(1 for r in source_log if r.get("fetch_status") == "ok"), "公开源站页面落地"),
        ("附件成功", sum(1 for r in attachment_log if r.get("fetch_status") == "ok"), "公开附件或候选落地"),
        ("竞品公司", len(competitor_rows), "参考表 + 招投标合并"),
        ("案例功能行", len(haidian_software) + len(yangguang_functions), "海淀 + 阳光智园"),
    ]
    add_metric_block(ws, metrics)
    next_row = 11
    next_row = write_table(ws, "怎么读这份表", [
        {"步骤": "1", "看什么": "先看 00_统一总览", "说明": "这里回答方向、机会、缺口，不需要翻过程文件。"},
        {"步骤": "2", "看什么": "01_市场趋势分析 到 07_硬件设备参数库", "说明": "这几张是按你参考Excel的趋势、公司、产品、前厅、后厨、硬件逻辑重组后的分析。"},
        {"步骤": "3", "看什么": "08_重点项目案例", "说明": "海淀4800万级项目和阳光智园8项目合并成案例证据。"},
        {"步骤": "4", "看什么": "09_原始招投标总表 / 10_逐标详情证据 / 11_来源追溯", "说明": "需要验证时再看原始数据、证据等级、源站和附件路径。"},
    ], start_row=next_row, table_name="ReadPath")
    next_row = write_table(ws, "当前判断与反向缺口", [
        {"类型": "暂定结论", "内容": "市场不是只买一个智慧食堂软件，而是在买前厅结算入口、后厨食安监管、采购进销存、视频AI/物联硬件、营养健康能力的组合。"},
        {"类型": "支持证据", "内容": "参考Excel的竞品结构、海淀项目53项软硬件、阳光智园8项目功能池、5017条招投标和429条产品信号相互印证。"},
        {"类型": "反向缺口", "内容": "仍有2762条 no_detail_evidence，不能把聚合页标题当作完整公告；需要继续补源站/附件/授权正文。"},
        {"类型": "更稳妥判断", "内容": "用于战略和产品聚类足够；用于逐标报价或客户跟进时，只能优先使用 detail_extracted 和 A/B 级证据。"},
    ], start_row=next_row, table_name="LogicCheck")
    write_table(ws, "机会动作", opportunity_rows, start_row=next_row, table_name="OpportunityActions")
    style_sheet(ws)

    ws = workbook.create_sheet("01_市场趋势分析")
    nr = write_table(ws, "按月份趋势", month_rows, table_name="MonthlyTrend")
    if month_rows:
        chart = BarChart()
        chart.title = "项目数月度趋势"
        chart.y_axis.title = "项目数"
        chart.x_axis.title = "月份"
        data = Reference(ws, min_col=2, min_row=2, max_row=1 + len(month_rows))
        cats = Reference(ws, min_col=1, min_row=3, max_row=1 + len(month_rows))
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.height = 7
        chart.width = 14
        ws.add_chart(chart, "I2")
    nr = write_table(ws, "按阶段", stage_rows, start_row=nr, table_name="StageSummary")
    nr = write_table(ws, "按省份TOP30", province_rows, start_row=nr, table_name="ProvinceSummary")
    style_sheet(ws)

    ws = workbook.create_sheet("02_需求方渠道分析")
    nr = write_table(ws, "需求方类型", segment_rows, table_name="BuyerSegments")
    if segment_rows:
        pie = PieChart()
        pie.title = "需求方类型项目数"
        data = Reference(ws, min_col=2, min_row=2, max_row=1 + len(segment_rows))
        labels = Reference(ws, min_col=1, min_row=3, max_row=1 + len(segment_rows))
        pie.add_data(data, titles_from_data=True)
        pie.set_categories(labels)
        pie.height = 7
        pie.width = 10
        ws.add_chart(pie, "G2")
    nr = write_table(ws, "需求方TOP", buyer_summary[:120], start_row=nr, table_name="BuyerTop")
    style_sheet(ws)

    ws = workbook.create_sheet("03_竞品公司分析")
    write_table(ws, "竞品公司：参考表 + 招投标信号合并", competitor_rows, table_name="CompetitorAnalysis", max_width=80)
    style_sheet(ws)

    ws = workbook.create_sheet("04_产品分析总览")
    nr = write_table(ws, "产品域信号汇总", product_domain_rows, table_name="ProductDomainSummary")
    nr = write_table(ws, "市场产品标签汇总", product_summary, start_row=nr, table_name="MarketProductTags")
    nr = write_table(ws, "产品形态聚类：海淀 + 阳光智园", product_clusters, start_row=nr, table_name="CaseProductClusters", max_width=80)
    nr = write_table(ws, "招投标产品设备矩阵", tender_item_matrix, start_row=nr, table_name="TenderItemMatrix", max_width=80)
    style_sheet(ws)

    ws = workbook.create_sheet("05_前厅软件硬件")
    write_table(ws, "前厅：参考功能矩阵 + 招投标详情 + 案例证据", front_rows, table_name="FrontHall", max_width=90)
    style_sheet(ws)

    ws = workbook.create_sheet("06_后厨食安进销存")
    write_table(ws, "后厨：食安监管/进销存/明厨亮灶/教育监管平台", back_rows, table_name="BackKitchen", max_width=90)
    style_sheet(ws)

    ws = workbook.create_sheet("07_硬件设备参数库")
    write_table(ws, "硬件设备与参数：海淀项目清单 + 全量招投标触发词", hardware_rows, table_name="HardwareParams", max_width=90)
    style_sheet(ws)

    ws = workbook.create_sheet("08_重点项目案例")
    nr = write_table(ws, "案例结论：海淀4800万级项目 + 阳光智园8项目", case_rows, table_name="CaseFindings", max_width=90)
    nr = write_table(ws, "海淀投标关键点", haidian_key_points, start_row=nr, table_name="HaidianBidKeys", max_width=90)
    nr = write_table(ws, "海淀竞品公司线索", haidian_competitors, start_row=nr, table_name="HaidianCompetitors", max_width=80)
    nr = write_table(ws, "海淀我方差异动作", haidian_gap_actions, start_row=nr, table_name="HaidianGapActions", max_width=90)
    nr = write_table(ws, "阳光智园8项目概览", yangguang_projects, start_row=nr, table_name="YangguangProjects", max_width=90)
    style_sheet(ws)

    ws = workbook.create_sheet("09_原始招投标总表")
    tender_fields = list(unified_tenders[0].keys()) if unified_tenders else []
    write_table(ws, "原始招投标总表：市场字段 + 详情状态 + 证据等级", unified_tenders, fields=tender_fields, table_name="UnifiedTenderRaw", max_width=80)
    style_sheet(ws, 75)

    detail_rows = [
        {
            "market_record_id": r.get("market_record_id", ""),
            "项目名称": r.get("项目名称", ""),
            "需求方": r.get("需求方", ""),
            "阶段": r.get("阶段", ""),
            "金额_万元": r.get("金额_万元", ""),
            "智慧食堂相关性": r.get("智慧食堂相关性", ""),
            "详情状态": r.get("详情状态", ""),
            "证据等级": r.get("证据等级", ""),
            "需求摘要": r.get("需求摘要", ""),
            "参数摘要": r.get("参数摘要", ""),
            "前厅软件": r.get("前厅软件", ""),
            "前厅硬件": r.get("前厅硬件", ""),
            "后厨软件": r.get("后厨软件", ""),
            "后厨硬件": r.get("后厨硬件", ""),
            "平台集成": r.get("平台集成", ""),
            "AI/数据能力": r.get("AI/数据能力", ""),
            "源站/聚合链接": r.get("源站/聚合链接", ""),
            "附件路径": r.get("附件路径", ""),
        }
        for r in unified_tenders
    ]
    ws = workbook.create_sheet("10_逐标详情证据")
    write_table(ws, "逐标详情证据：只看需求、参数、前厅后厨、证据等级", detail_rows, table_name="TenderDetailEvidence", max_width=90)
    style_sheet(ws, 75)

    ws = workbook.create_sheet("11_来源追溯")
    nr = write_table(ws, "源站/附件落地与SHA256", source_rows, table_name="SourceTrace", max_width=90)
    nr = write_table(ws, "覆盖率摘要", coverage, start_row=nr, table_name="CoverageSummary", max_width=80)
    nr = write_table(ws, "用户参考Excel结构", ref_sheet_index, start_row=nr, table_name="ReferenceWorkbookStructure", max_width=80)
    style_sheet(ws, 75)

    ws = workbook.create_sheet("12_口径说明")
    write_table(
        ws,
        "口径说明",
        [
            {"口径": "统一总表", "说明": "不是把旧文件简单合并，而是按用户参考Excel的分析框架重排：趋势、公司、产品、前厅、后厨、硬件、案例、原始证据。"},
            {"口径": "证据等级A", "说明": "公开源站、本地公开正文或附件证据，适合优先用于逐标判断。"},
            {"口径": "证据等级B", "说明": "授权导出正文，适合做需求和产品聚类，但逐标细节仍建议回源核验。"},
            {"口径": "证据等级C", "说明": "聚合页/候选线索，只能做发现和排队，不能当作完整公告。"},
            {"口径": "证据等级D", "说明": "当前无可验证详情，不能宣称已完整下载。"},
            {"口径": "产品域", "说明": "按关键词规则归入前厅结算、营养健康、后厨食安、采购进销存、视频AI/物联、平台监管、硬件设备。"},
            {"口径": "原始文件", "说明": "用户上传的参考Excel、海淀项目、阳光智园项目均保留在 trace/user_reference_files。"},
        ],
        table_name="MethodNotes",
        max_width=100,
    )
    style_sheet(ws)

    for ws in workbook.worksheets:
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_view.showGridLines = False

    workbook.save(OUTPUT)

    write_csv(UNIFIED_PROCESS / "unified_tender_raw.csv", unified_tenders)
    write_csv(UNIFIED_PROCESS / "competitor_analysis.csv", competitor_rows)
    write_csv(UNIFIED_PROCESS / "product_domain_summary.csv", product_domain_rows)
    write_csv(UNIFIED_PROCESS / "front_hall_module_pool.csv", front_rows)
    write_csv(UNIFIED_PROCESS / "back_kitchen_module_pool.csv", back_rows)
    write_csv(UNIFIED_PROCESS / "hardware_parameter_pool.csv", hardware_rows)
    write_csv(UNIFIED_PROCESS / "case_findings_unified.csv", case_rows)
    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "output": str(OUTPUT),
        "input_files": {k: str(v) for k, v in INPUTS.items()},
        "row_counts": {
            "unified_tenders": len(unified_tenders),
            "product_signals": len(product_signals),
            "competitor_rows": len(competitor_rows),
            "front_rows": len(front_rows),
            "back_rows": len(back_rows),
            "hardware_rows": len(hardware_rows),
            "case_rows": len(case_rows),
            "source_trace_rows": len(source_rows),
        },
        "evidence_grade_counts": dict(grade_counter),
        "deep_dive_status_counts": dict(status_counter),
    }
    (UNIFIED_TRACE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
