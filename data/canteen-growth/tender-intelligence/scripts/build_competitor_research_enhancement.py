#!/usr/bin/env python3
"""Build an enhanced smart-canteen competitor and industry research workbook.

This script treats the user's competitor workbook as a reference input and
combines it with the project's tender intelligence outputs. It reads xlsx data
through OOXML directly because the reference workbook has non-standard style
records that some spreadsheet libraries reject.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
DELIVERABLE_ROOT = WORKSPACE_ROOT / "deliverables" / "latest"
REFERENCE_FILE = DELIVERABLE_ROOT / "trace" / "user_reference_files" / "智慧营养健康餐厅竞品公司调研汇总表.xlsx"
OUTPUT_RUN_ROOT = WORKSPACE_ROOT / "runs" / "competitor_research_enhancement"
LOCAL_DEEP_DETAIL = DELIVERABLE_ROOT / "process" / "deep_detail" / "local_public_smart_canteen_details.csv"
LOCAL_DEEP_ITEMS = DELIVERABLE_ROOT / "process" / "deep_detail" / "local_public_smart_canteen_items.csv"
MARKET_DASHBOARD = DELIVERABLE_ROOT / "process" / "market_project_dashboard.csv"
COMPETITOR_SIGNAL = DELIVERABLE_ROOT / "process" / "competitor_signal_summary.csv"
PRODUCT_SIGNAL = DELIVERABLE_ROOT / "process" / "product_signal_summary.csv"

NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pkgrel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def now_shanghai() -> dt.datetime:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))


def clean(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).replace("\r", "\n")).strip()


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def col_to_idx(ref: str) -> int:
    letters = "".join(ch for ch in ref if ch.isalpha())
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch.upper()) - 64
    return n


def load_xlsx_rows(path: Path) -> dict[str, list[list[str]]]:
    out: dict[str, list[list[str]]] = {}
    with zipfile.ZipFile(path) as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("main:si", NS):
                texts = [node.text or "" for node in si.findall(".//main:t", NS)]
                shared.append("".join(texts))

        workbook = ET.fromstring(zf.read("xl/workbook.xml"))
        rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rid_to_target = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}
        for sheet in workbook.findall("main:sheets/main:sheet", NS):
            name = sheet.attrib["name"]
            rid = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
            target = rid_to_target[rid]
            sheet_path = "xl/" + target if not target.startswith("/") else target[1:]
            root = ET.fromstring(zf.read(sheet_path))
            rows: list[list[str]] = []
            for row in root.findall(".//main:sheetData/main:row", NS):
                values: list[str] = []
                for cell in row.findall("main:c", NS):
                    ref = cell.attrib.get("r", "")
                    while len(values) < col_to_idx(ref) - 1:
                        values.append("")
                    ctype = cell.attrib.get("t")
                    value_node = cell.find("main:v", NS)
                    inline_node = cell.find("main:is", NS)
                    value = ""
                    if ctype == "s" and value_node is not None and value_node.text is not None:
                        idx = int(value_node.text)
                        value = shared[idx] if idx < len(shared) else ""
                    elif ctype == "inlineStr" and inline_node is not None:
                        value = "".join(node.text or "" for node in inline_node.findall(".//main:t", NS))
                    elif value_node is not None and value_node.text is not None:
                        value = value_node.text
                    values.append(clean(value))
                while values and values[-1] == "":
                    values.pop()
                rows.append(values)
            out[name] = rows
    return out


def sheet_index(rows_by_sheet: dict[str, list[list[str]]]) -> list[dict[str, Any]]:
    return [
        {
            "sheet_name": name,
            "row_count": len(rows),
            "max_col_count": max((len(row) for row in rows), default=0),
            "topic_inferred": infer_sheet_topic(name),
        }
        for name, rows in rows_by_sheet.items()
    ]


def infer_sheet_topic(name: str) -> str:
    if "前厅" in name:
        return "前厅软件功能"
    if "食安" in name:
        return "后厨食安监管"
    if "进销存" in name:
        return "后厨采购进销存"
    if "硬件" in name:
        return "硬件产品"
    if "营养" in name:
        return "营养健康能力"
    if "招投标" in name or "业绩" in name:
        return "业绩与招投标"
    if "Q&A" in name:
        return "竞品问答"
    if "公司汇总" in name or "总览" in name:
        return "公司总览"
    return "补充资料"


def extract_company_overview(rows_by_sheet: dict[str, list[list[str]]]) -> list[dict[str, str]]:
    rows = rows_by_sheet.get("1-公司汇总", [])
    if len(rows) < 4:
        return []
    header = rows[3]
    wanted = {
        "公司名称": "competitor",
        "上半年（1-6月）业绩": "h1_amount",
        "去年同期": "prior_h1_amount",
        "同比": "yoy",
        "资料汇总": "alias",
        "数据来源链接": "source",
        "渠道变化趋势": "channel_trend",
        "主要销售渠道": "main_channels",
        "渠道细分": "channel_segments",
        "项目覆盖区域": "regions",
        "定位卖点": "positioning",
        "品线": "product_lines",
        "业绩贡献主要产品": "main_revenue_products",
        "产品线变化趋势": "product_trend",
        "补充品线": "extension_lines",
        "价格策略": "pricing",
        "优势/差异点": "strengths",
        "劣势": "weaknesses",
        "对标劣势CPT切入点": "cpt_entry",
    }
    idx = {wanted.get(name, name): i for i, name in enumerate(header) if name in wanted}
    out = []
    stop_names = {"", "智盘", "数据来源"}
    for row in rows[4:]:
        if not row:
            continue
        name = row[0] if len(row) > 0 else ""
        if not name or name in stop_names or "数据来源" in name:
            continue
        if not any(keyword in name for keyword in ["有限公司", "科技", "满客宝", "平安", "优信"]):
            continue
        record = {}
        for key, i in idx.items():
            record[key] = row[i] if i < len(row) else ""
        record["competitor_short"] = short_competitor(record.get("competitor", ""))
        out.append(record)
    return out


def short_competitor(value: str) -> str:
    mapping = {
        "杭州雄伟": "雄伟科技/智盘",
        "南京小牛": "南京小牛",
        "浙江云澎": "浙江云澎",
        "浙江校联": "浙江校联",
        "派客朴食": "朴食科技",
        "满客宝": "满客宝",
        "平安": "平安云厨",
        "优信": "优信无限",
    }
    for key, short in mapping.items():
        if key in value:
            return short
    first = value.split("\n")[0]
    return first[:18]


def extract_reference_modules(rows_by_sheet: dict[str, list[list[str]]]) -> list[dict[str, str]]:
    target_sheets = [
        "（202511更新）竞对公司软件功能比对总览（前厅）",
        "（202512更新）竞对公司软件功能比对总览(食安)",
        "（202512更新）竞对公司软件功能比对总览(进销存)",
        "竞对公司软件系统功能模块细分",
        "竞对公司硬件分类比对总览",
        "竞对公司硬件分类比对总览(后厨)",
        "营养功能矩阵",
        "硬件产品汇总",
        "食安监管竞对",
        "电子价签分析",
    ]
    records: list[dict[str, str]] = []
    for sheet in target_sheets:
        for idx, row in enumerate(rows_by_sheet.get(sheet, []), start=1):
            text = " | ".join(cell for cell in row if cell)
            if len(text) < 8:
                continue
            if idx <= 2 or any(term in text for term in ["系统", "功能", "硬件", "营养", "食安", "进销存", "结算", "留样", "称重", "电子价签", "采购", "库存"]):
                records.append(
                    {
                        "source_sheet": sheet,
                        "row_no": str(idx),
                        "domain": infer_module_domain(sheet, text),
                        "evidence_text": text[:1800],
                    }
                )
    return records[:800]


def infer_module_domain(sheet: str, text: str) -> str:
    if "前厅" in sheet or any(term in text for term in ["结算", "点餐", "叫号", "消费", "价签", "菜品展示"]):
        return "前厅"
    if "食安" in sheet or any(term in text for term in ["留样", "消毒", "明厨亮灶", "监管", "晨检"]):
        return "后厨-食安"
    if "进销存" in sheet or any(term in text for term in ["采购", "库存", "验货", "出库", "供应商"]):
        return "后厨-进销存"
    if "硬件" in sheet or any(term in text for term in ["设备", "硬件", "终端", "摄像", "传感器"]):
        return "硬件"
    if "营养" in sheet or "营养" in text:
        return "营养健康"
    return "其他"


def summarize_market_dashboard(rows: list[dict[str, str]]) -> dict[str, Any]:
    smart_terms = ["智慧食堂", "智慧餐厅", "食堂信息化", "数字食堂", "明厨亮灶", "食安智慧化", "智慧后厨"]
    level_counter = Counter()
    buyer_counter = Counter()
    product_counter = Counter()
    channel_counter = Counter()
    for row in rows:
        text = "\n".join([row.get("project_name", ""), row.get("keyword_tags", ""), row.get("demand_tags", ""), row.get("product_tags", "")])
        if any(term in text for term in smart_terms):
            level_counter["strong_or_explicit_smart_canteen"] += 1
        elif any(term in text for term in ["食堂", "餐厅", "餐饮", "厨房"]):
            level_counter["foodservice_related"] += 1
        else:
            level_counter["other_or_noise"] += 1
        buyer = row.get("buyer_name", "")
        if buyer:
            buyer_counter[buyer] += 1
        for tag in re.split(r"[；;,，/ ]+", row.get("product_tags", "")):
            if tag:
                product_counter[tag] += 1
        for tag in re.split(r"[；;,，/ ]+", row.get("demand_tags", "")):
            if tag:
                channel_counter[tag] += 1
    return {
        "market_row_count": len(rows),
        "relevance_counter": level_counter,
        "top_buyers": buyer_counter.most_common(20),
        "top_product_tags": product_counter.most_common(30),
        "top_demand_tags": channel_counter.most_common(30),
    }


def aggregate_item_matrix(items: list[dict[str, str]]) -> list[dict[str, str]]:
    counter = Counter()
    projects = defaultdict(set)
    for item in items:
        name = item.get("item_name", "")
        category = item.get("category_guess", "未分类")
        if not name:
            continue
        counter[(category, name)] += 1
        projects[(category, name)].add(item.get("project_name", ""))
    return [
        {
            "category": category,
            "item_name": name,
            "mention_count": count,
            "project_examples": "；".join(sorted(projects[(category, name)])[:3]),
        }
        for (category, name), count in counter.most_common()
    ]


def build_strategy_rows(company_rows: list[dict[str, str]], market_summary: dict[str, Any], item_matrix: list[dict[str, str]]) -> list[dict[str, str]]:
    return [
        {
            "theme": "主战场",
            "finding": "竞品普遍围绕前厅结算形成入口，再向后厨食安、进销存、营养健康延展。",
            "evidence": "用户参考表的品线/功能矩阵；本地公开详情中出现智慧食堂管理系统、智慧餐厅服务系统、智能留样柜、智能验货秤、智能扫码出库机、智慧食堂数据中台等。",
            "recommended_action": "把前厅结算闭环作为一期主线：称重/视觉/订餐/叫号/消费结算 + 营养报告；后厨作为二期增强包。",
        },
        {
            "theme": "差异化",
            "finding": "单纯营养价值容易被弱化；运动营养+健康管理更容易形成康比特差异化。",
            "evidence": "用户参考表提出“运动营养智慧餐厅”；云澎、校联、小牛等均已布局营养或健康模块，但运动营养专业壁垒相对不足。",
            "recommended_action": "把“营养分析”升级为“运动营养指导”：餐前推荐、餐后报告、体测/体成分/训练目标联动。",
        },
        {
            "theme": "渠道优先级",
            "finding": "高校/职校、机关事业单位、企业园区是高频渠道；三四线和北方区域竞争压力可能更低。",
            "evidence": f"用户参考表渠道建议；现有市场看板共 {market_summary['market_row_count']} 条项目记录，需求标签高频包括 {', '.join(k for k, _ in market_summary['top_demand_tags'][:6])}。",
            "recommended_action": "先选有合作基础的职校/高校做样板，再复制到机关和企业园区；银行/保险可作为建设投资方或联合方案方。",
        },
        {
            "theme": "产品打包",
            "finding": "竞品报价上软件往往低价或模块化，硬件供应链完整；客户真正买的是整体可交付方案。",
            "evidence": "用户参考表记录小牛基础软件+升级模块、智盘软件低价、硬件从 5.8k/6.5k 到高端视觉设备不等。",
            "recommended_action": "形成三档包：基础结算包、营养增强包、后厨食安/进销存扩展包；价格锚定小牛和智盘之间。",
        },
        {
            "theme": "证据缺口",
            "finding": "乙方宝/千里马聚合页适合找线索，但详情页被拦截或需附件时不能算已下载。",
            "evidence": "千里马公开详情验证批次返回 http_418/http_419；可追溯深挖目前来自本地 raw/daily 公开 HTML。",
            "recommended_action": "后续深挖优先源站公告、招标文件附件、授权导出正文；每条保留 source_file/source_url/source_hash。",
        },
    ]


def append_sheet(wb: Workbook, title: str, rows: list[dict[str, Any]], columns: list[tuple[str, str]]) -> None:
    ws = wb.create_sheet(title[:31])
    headers = [label for _, label in columns]
    keys = [key for key, _ in columns]
    ws.append(headers)
    for row in rows:
        ws.append([row.get(key, "") for key in keys])
    style_sheet(ws)


def style_sheet(ws) -> None:
    header_fill = PatternFill("solid", fgColor="1F4E78")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    for col_idx in range(1, ws.max_column + 1):
        letter = get_column_letter(col_idx)
        max_len = 8
        for cell in ws[letter][:80]:
            value = str(cell.value or "")
            max_len = max(max_len, min(80, len(value)))
        ws.column_dimensions[letter].width = min(45, max(10, max_len * 1.2))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})


def main() -> int:
    rows_by_sheet = load_xlsx_rows(REFERENCE_FILE)
    company_rows = extract_company_overview(rows_by_sheet)
    reference_modules = extract_reference_modules(rows_by_sheet)
    local_details = read_csv_rows(LOCAL_DEEP_DETAIL)
    local_items = read_csv_rows(LOCAL_DEEP_ITEMS)
    market_rows = read_csv_rows(MARKET_DASHBOARD)
    competitor_rows = read_csv_rows(COMPETITOR_SIGNAL)
    product_rows = read_csv_rows(PRODUCT_SIGNAL)
    market_summary = summarize_market_dashboard(market_rows)
    item_matrix = aggregate_item_matrix(local_items)
    strategy_rows = build_strategy_rows(company_rows, market_summary, item_matrix)
    index_rows = sheet_index(rows_by_sheet)

    run_id = now_shanghai().strftime("%Y%m%d-%H%M%S")
    out_root = OUTPUT_RUN_ROOT / run_id
    out_root.mkdir(parents=True, exist_ok=True)

    write_csv(out_root / "reference_sheet_index.csv", index_rows, ["sheet_name", "row_count", "max_col_count", "topic_inferred"])
    write_csv(out_root / "reference_company_overview.csv", company_rows, list(company_rows[0].keys()) if company_rows else ["competitor"])
    write_csv(out_root / "reference_modules_long.csv", reference_modules, ["source_sheet", "row_no", "domain", "evidence_text"])
    write_csv(out_root / "tender_item_matrix.csv", item_matrix, ["category", "item_name", "mention_count", "project_examples"])
    write_csv(out_root / "strategy_synthesis.csv", strategy_rows, ["theme", "finding", "evidence", "recommended_action"])

    wb = Workbook()
    wb.remove(wb.active)
    append_sheet(
        wb,
        "结论与打法",
        strategy_rows,
        [("theme", "主题"), ("finding", "结论"), ("evidence", "证据"), ("recommended_action", "建议动作")],
    )
    append_sheet(
        wb,
        "竞品公司增强总览",
        company_rows,
        [
            ("competitor_short", "竞品简称"),
            ("competitor", "公司名称/链接"),
            ("h1_amount", "上半年业绩"),
            ("prior_h1_amount", "去年同期"),
            ("yoy", "同比"),
            ("channel_trend", "渠道变化趋势"),
            ("main_channels", "主要销售渠道"),
            ("channel_segments", "渠道细分"),
            ("regions", "项目覆盖区域"),
            ("positioning", "定位卖点"),
            ("product_lines", "品线"),
            ("main_revenue_products", "业绩贡献主要产品"),
            ("product_trend", "产品线变化趋势"),
            ("extension_lines", "补充品线"),
            ("pricing", "价格策略"),
            ("strengths", "优势/差异点"),
            ("weaknesses", "劣势"),
            ("cpt_entry", "CPT切入点"),
            ("source", "数据来源"),
        ],
    )
    append_sheet(
        wb,
        "功能模块证据池",
        reference_modules,
        [("domain", "领域"), ("source_sheet", "参考sheet"), ("row_no", "行号"), ("evidence_text", "证据文本")],
    )
    append_sheet(
        wb,
        "招标产品设备矩阵",
        item_matrix,
        [("category", "前厅/后厨/平台分类"), ("item_name", "产品/设备/软件项"), ("mention_count", "出现次数"), ("project_examples", "项目样例")],
    )
    append_sheet(
        wb,
        "逐标详情证据",
        local_details,
        [
            ("project_name", "项目名称"),
            ("publish_date", "发布日期"),
            ("province_city", "地区"),
            ("procurement_items", "采购产品项"),
            ("front_hall_software", "前厅软件"),
            ("front_hall_hardware", "前厅硬件"),
            ("back_kitchen_software", "后厨软件"),
            ("back_kitchen_hardware", "后厨硬件"),
            ("platform_integration", "平台集成"),
            ("ai_data_capability", "AI/数据能力"),
            ("parameter_terms", "参数触发词"),
            ("source_file", "本地原文"),
        ],
    )
    append_sheet(
        wb,
        "原表结构索引",
        index_rows,
        [("sheet_name", "参考表sheet"), ("row_count", "行数"), ("max_col_count", "最大列数"), ("topic_inferred", "主题归类")],
    )
    trace_rows = [
        {
            "source": "用户参考Excel",
            "path": str(REFERENCE_FILE),
            "count": f"{len(index_rows)} sheets",
            "sha256": sha256(REFERENCE_FILE),
            "note": "已复制到项目 trace/user_reference_files。",
        },
        {
            "source": "现有市场看板",
            "path": str(MARKET_DASHBOARD),
            "count": f"{len(market_rows)} rows",
            "sha256": sha256(MARKET_DASHBOARD) if MARKET_DASHBOARD.exists() else "",
            "note": "用于行业需求、需求方和产品标签汇总。",
        },
        {
            "source": "本地公开逐标深挖",
            "path": str(LOCAL_DEEP_DETAIL),
            "count": f"{len(local_details)} detail rows; {len(local_items)} item rows",
            "sha256": sha256(LOCAL_DEEP_DETAIL) if LOCAL_DEEP_DETAIL.exists() else "",
            "note": "用于公告正文中的产品设备和参数触发词。",
        },
        {
            "source": "竞品信号/产品信号原始过程表",
            "path": str(COMPETITOR_SIGNAL) + " ; " + str(PRODUCT_SIGNAL),
            "count": f"{len(competitor_rows)} competitor rows; {len(product_rows)} product rows",
            "sha256": "",
            "note": "保留为旧口径对照，不作为完整竞品框架。",
        },
    ]
    append_sheet(
        wb,
        "数据追溯",
        trace_rows,
        [("source", "来源"), ("path", "路径"), ("count", "数量"), ("sha256", "SHA256"), ("note", "说明")],
    )

    workbook_path = out_root / "智慧营养健康餐厅竞品行业调研_增强版.xlsx"
    wb.save(workbook_path)

    manifest = {
        "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
        "reference_file": str(REFERENCE_FILE),
        "reference_sha256": sha256(REFERENCE_FILE),
        "reference_sheet_count": len(index_rows),
        "company_count": len(company_rows),
        "reference_module_rows": len(reference_modules),
        "market_rows": len(market_rows),
        "local_detail_rows": len(local_details),
        "local_item_rows": len(local_items),
        "outputs": {
            "workbook": str(workbook_path),
            "reference_sheet_index_csv": str(out_root / "reference_sheet_index.csv"),
            "reference_company_overview_csv": str(out_root / "reference_company_overview.csv"),
            "reference_modules_long_csv": str(out_root / "reference_modules_long.csv"),
            "tender_item_matrix_csv": str(out_root / "tender_item_matrix.csv"),
            "strategy_synthesis_csv": str(out_root / "strategy_synthesis.csv"),
        },
        "caveat": "增强版以用户参考表、本项目授权/归档数据和本地公开详情为依据；未把被 WAF 拦截的聚合详情页当作已下载证据。",
    }
    (out_root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
