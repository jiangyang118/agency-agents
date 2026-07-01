#!/usr/bin/env python3
"""Mine detailed smart-canteen signals from locally archived public HTML pages."""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup
from openpyxl import Workbook

from collect_daily_tenders import clean_cell, now_shanghai, write_csv
from deep_mine_tender_details import (
    DEFAULT_TAXONOMY,
    WORKSPACE_ROOT,
    extract_category_hits,
    lines_with_terms,
    module_device_mentions,
    smart_relevance,
    summarize_hits,
)


DEFAULT_RAW_ROOT = WORKSPACE_ROOT / "raw" / "daily"
DEFAULT_OUTPUT_ROOT = WORKSPACE_ROOT / "runs" / "local_public_detail_mining"

DETAIL_COLUMNS = [
    "local_detail_id",
    "project_name",
    "publish_date",
    "province_city",
    "source_name",
    "source_file",
    "source_url_hint",
    "smart_relevance_level",
    "smart_relevance_reason",
    "procurement_items",
    "requirements_summary",
    "parameter_summary",
    "front_hall_software",
    "front_hall_hardware",
    "back_kitchen_software",
    "back_kitchen_hardware",
    "platform_integration",
    "ai_data_capability",
    "parameter_terms",
    "hardware_device_mentions",
    "software_module_mentions",
    "evidence_snippets",
    "trace_note",
]

ITEM_COLUMNS = [
    "local_detail_id",
    "project_name",
    "item_name",
    "category_guess",
    "source_file",
]


def load_taxonomy(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_html(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def page_text(source: str) -> tuple[BeautifulSoup, str]:
    soup = BeautifulSoup(source, "html.parser")
    for tag in soup(["style", "noscript", "svg"]):
        tag.extract()
    text = html.unescape(soup.get_text("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return soup, text


def title_from_page(soup: BeautifulSoup, text: str) -> str:
    for selector in ["h1.name", "h1", ".title", "title"]:
        node = soup.select_one(selector)
        if node:
            title = clean_cell(node.get_text(" "))
            if title and len(title) > 4:
                return title
    for line in text.splitlines():
        line = clean_cell(line)
        if "智慧食堂" in line or "智慧餐厅" in line or "明厨亮灶" in line:
            return line[:120]
    return ""


def meta_value(source: str, key: str) -> str:
    match = re.search(rf'{re.escape(key)}:"([^"]*)"', source)
    return html.unescape(match.group(1)) if match else ""


def source_url_hint(soup: BeautifulSoup, source: str) -> str:
    links: list[str] = []
    for a in soup.select("a[href]"):
        label = clean_cell(a.get_text(" "))
        href = a.get("href", "")
        if "查看原文" in label or "/content/" in href or href.startswith("http"):
            links.append(href)
    for match in re.findall(r'https?://[^"\\\s<>]+', source):
        links.append(match)
    cleaned = []
    for link in links:
        link = html.unescape(link).replace("\\u002F", "/")
        if link not in cleaned:
            cleaned.append(link)
    return "；".join(cleaned[:5])


def product_names(source: str, text: str) -> list[str]:
    names: list[str] = []
    patterns = [
        r'name:"([^"]{2,80})"',
        r'"name":"([^"]{2,80})"',
    ]
    for pattern in patterns:
        for match in re.findall(pattern, source + "\n" + text):
            for part in re.split(r"[、,，;；|/]", html.unescape(match)):
                value = clean_cell(re.sub(r"<[^>]+>", "", part))
                if is_product_like(value) and value not in names:
                    names.append(value)
    return names[:80]


def is_product_like(value: str) -> bool:
    if not 2 <= len(value) <= 80:
        return False
    dirty_bits = [
        "<",
        ">",
        "href",
        "http",
        "www.",
        "qlm_",
        "function",
        "target=",
        "项目地区",
        "免费查看",
        "欢迎符合条件",
        "采购资金",
    ]
    if any(bit in value for bit in dirty_bits):
        return False
    stopwords = {
        "劳务外包",
        "医疗耗材",
        "其他类",
        "医疗器械",
        "农林牧渔",
        "课程培训",
        "冶炼化工",
        "机械零部件",
        "展会演出",
        "办公文教",
        "五金工具",
        "机械设备",
        "遮天:帝路争锋",
        "新斗罗大陆",
        "龙迹之城",
        "君临传奇",
        "王者荣耀·世界",
        "传奇盛世",
        "QQ游戏大厅",
        "欢乐斗地主",
        "百战沙城",
        "原始传奇",
        "仙逆H5",
        "传奇至尊",
        "万王之神",
    }
    if value in stopwords:
        return False
    product_triggers = [
        "智慧",
        "智能",
        "系统",
        "平台",
        "软件",
        "硬件",
        "终端",
        "设备",
        "电源",
        "UPS",
        "屏",
        "看板",
        "大屏",
        "柜",
        "货架",
        "秤",
        "消毒",
        "留样",
        "快检",
        "体测",
        "出库",
        "验货",
        "控制器",
        "中台",
        "服务器",
        "机柜",
        "交换机",
        "摄像",
        "冷藏",
        "冷冻",
        "厨房",
        "炒菜机",
        "蒸烤箱",
        "豆浆机",
        "熬汤炉",
        "风机",
        "除湿机",
        "电脑",
        "施工",
        "安装",
    ]
    return any(trigger in value for trigger in product_triggers)


def table_evidence(soup: BeautifulSoup, taxonomy: dict[str, Any], limit: int = 20) -> list[str]:
    terms = []
    for category in taxonomy["categories"]:
        terms.extend(category["terms"])
    terms.extend(taxonomy.get("section_headings", []))
    rows: list[str] = []
    for tr in soup.select("tr"):
        cells = [clean_cell(cell.get_text(" ")) for cell in tr.select("th,td")]
        cells = [cell for cell in cells if cell]
        if not cells:
            continue
        row = " | ".join(cells)
        if any(term in row for term in terms) and row not in rows:
            rows.append(row)
        if len(rows) >= limit:
            break
    return rows


def guess_item_category(name: str, taxonomy: dict[str, Any]) -> str:
    text = name
    hits = extract_category_hits(text, taxonomy)
    labels = []
    label_by_id = {category["id"]: category["label"] for category in taxonomy["categories"]}
    for key, value in hits.items():
        if value and key != "parameter_terms":
            labels.append(label_by_id.get(key, key))
    custom_rules = [
        ("前厅-软件系统", ["智慧餐厅服务系统", "订餐", "点餐", "消费", "结算", "互动", "交互终端"]),
        ("前厅-硬件设备", ["智能称重机", "称重", "体测仪", "LED", "显示屏", "小间距屏", "饮食互动机"]),
        ("后厨-软件系统", ["智厨伙食业务系统", "环境监管", "货架控制系统", "出库", "验货", "运行监管", "智能控制系统"]),
        ("后厨-硬件设备", ["消毒", "留样", "货架", "验货秤", "出库机", "冷藏", "冷冻", "豆浆机", "熬汤炉", "炒菜机", "蒸烤箱", "风机", "除湿", "厨房设备"]),
        ("平台与集成", ["数据中台", "综合管理平台", "管理系统", "管理终端", "大屏", "看板", "服务器", "交换机", "UPS", "机柜", "控制器", "边缘计算", "安装调试", "施工"]),
        ("AI与数据能力", ["智能分析", "分析中台"]),
    ]
    for label, terms in custom_rules:
        if any(term in text for term in terms):
            labels.append(label)
    return "；".join(labels) or "未分类"


def dedupe_outputs(detail_rows: list[dict[str, Any]], item_rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    items_by_detail: dict[str, list[dict[str, Any]]] = {}
    for item in item_rows:
        items_by_detail.setdefault(item["local_detail_id"], []).append(item)
    best_by_project: dict[str, dict[str, Any]] = {}
    for detail in detail_rows:
        key = detail["project_name"]
        score = len(items_by_detail.get(detail["local_detail_id"], [])) * 100 + len(detail.get("evidence_snippets", ""))
        current = best_by_project.get(key)
        if not current or score > current["_score"]:
            best_by_project[key] = {**detail, "_score": score}
    kept_ids = {detail["local_detail_id"] for detail in best_by_project.values()}
    deduped_details = []
    for detail in best_by_project.values():
        detail.pop("_score", None)
        deduped_details.append(detail)
    seen_items = set()
    deduped_items = []
    for item in item_rows:
        if item["local_detail_id"] not in kept_ids:
            continue
        key = (item["project_name"], item["item_name"])
        if key in seen_items:
            continue
        seen_items.add(key)
        deduped_items.append(item)
    return deduped_details, deduped_items


def mine_file(path: Path, taxonomy: dict[str, Any], include_medium: bool = False) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    source = read_html(path)
    soup, text = page_text(source)
    project_name = title_from_page(soup, text)
    row_for_relevance = {"project_name": project_name, "buyer_name": "", "keyword_tags": "", "demand_tags": "", "product_tags": ""}
    level, reason = smart_relevance(row_for_relevance, text[:20000])
    allowed_levels = {"strong", "medium"} if include_medium else {"strong"}
    if level not in allowed_levels:
        return None, []
    taxonomy_terms = taxonomy.get("section_headings", [])
    parameter_terms = next((c["terms"] for c in taxonomy["categories"] if c["id"] == "parameter_terms"), [])
    products = product_names(source, text)
    table_rows = table_evidence(soup, taxonomy)
    req_snips = lines_with_terms(text, taxonomy_terms + ["项目概况", "采购内容", "品名"], limit=12)
    param_snips = lines_with_terms(text, parameter_terms, limit=12)
    evidence_text = "\n".join(products + table_rows + req_snips + param_snips)
    category_hits = extract_category_hits(evidence_text, taxonomy)
    software_mentions, hardware_mentions = module_device_mentions(evidence_text, taxonomy)
    detail_id = hashlib.sha1(str(path).encode("utf-8")).hexdigest()[:12]
    detail = {
        "local_detail_id": detail_id,
        "project_name": project_name,
        "publish_date": meta_value(source, "pubTime"),
        "province_city": " ".join(v for v in [meta_value(source, "province"), meta_value(source, "city")] if v),
        "source_name": "local_raw_html",
        "source_file": str(path),
        "source_url_hint": source_url_hint(soup, source),
        "smart_relevance_level": level,
        "smart_relevance_reason": reason,
        "procurement_items": "；".join(products),
        "requirements_summary": summarize_hits(req_snips + table_rows, max_chars=1200),
        "parameter_summary": summarize_hits(param_snips + table_rows, max_chars=1200),
        "front_hall_software": category_hits.get("front_hall_software", ""),
        "front_hall_hardware": category_hits.get("front_hall_hardware", ""),
        "back_kitchen_software": category_hits.get("back_kitchen_software", ""),
        "back_kitchen_hardware": category_hits.get("back_kitchen_hardware", ""),
        "platform_integration": category_hits.get("platform_integration", ""),
        "ai_data_capability": category_hits.get("ai_data_capability", ""),
        "parameter_terms": category_hits.get("parameter_terms", ""),
        "hardware_device_mentions": hardware_mentions,
        "software_module_mentions": software_mentions,
        "evidence_snippets": summarize_hits(products + table_rows + req_snips + param_snips, max_chars=1600),
        "trace_note": "来自本项目 raw/daily 已归档公开 HTML；source_file 为可追溯原文文件。",
    }
    item_rows = [
        {
            "local_detail_id": detail_id,
            "project_name": project_name,
            "item_name": item,
            "category_guess": guess_item_category(item, taxonomy),
            "source_file": str(path),
        }
        for item in products
    ]
    return detail, item_rows


def write_xlsx(path: Path, sheets: dict[str, tuple[list[str], list[dict[str, Any]]]]) -> None:
    wb = Workbook()
    default = wb.active
    wb.remove(default)
    for title, (columns, rows) in sheets.items():
        ws = wb.create_sheet(title[:31])
        ws.append(columns)
        for row in rows:
            ws.append([row.get(col, "") for col in columns])
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Mine smart-canteen details from local public raw HTML.")
    parser.add_argument("--raw-root", default=str(DEFAULT_RAW_ROOT))
    parser.add_argument("--taxonomy", default=str(DEFAULT_TAXONOMY))
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT))
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--include-medium", action="store_true", help="Also include medium relevance pages in the process output.")
    args = parser.parse_args()

    taxonomy = load_taxonomy(Path(args.taxonomy))
    files = sorted(Path(args.raw_root).glob("**/*.html"))
    if args.limit:
        files = files[: args.limit]
    run_id = now_shanghai().strftime("%Y%m%d-%H%M%S")
    out_root = Path(args.output_root) / run_id
    out_root.mkdir(parents=True, exist_ok=True)

    detail_rows: list[dict[str, Any]] = []
    item_rows: list[dict[str, Any]] = []
    for idx, path in enumerate(files, start=1):
        detail, items = mine_file(path, taxonomy, include_medium=args.include_medium)
        if detail:
            detail_rows.append(detail)
            item_rows.extend(items)
            print(json.dumps({"idx": idx, "project": detail["project_name"], "items": len(items)}, ensure_ascii=False))
    detail_rows, item_rows = dedupe_outputs(detail_rows, item_rows)

    detail_csv = out_root / "local_public_smart_canteen_details.csv"
    item_csv = out_root / "local_public_smart_canteen_items.csv"
    workbook = out_root / "local_public_smart_canteen_detail_mining.xlsx"
    manifest_path = out_root / "manifest.json"
    write_csv(detail_csv, detail_rows, DETAIL_COLUMNS)
    write_csv(item_csv, item_rows, ITEM_COLUMNS)
    write_xlsx(
        workbook,
        {
            "本地公开详情": (DETAIL_COLUMNS, detail_rows),
            "产品设备清单": (ITEM_COLUMNS, item_rows),
        },
    )
    manifest = {
        "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
        "raw_root": str(Path(args.raw_root)),
        "raw_html_file_count": len(files),
        "detail_row_count": len(detail_rows),
        "item_row_count": len(item_rows),
        "outputs": {
            "detail_csv": str(detail_csv),
            "item_csv": str(item_csv),
            "workbook": str(workbook),
        },
        "caveat": "Mines only locally archived public HTML. It complements authorized exports and does not bypass login, CAPTCHA, or paywalls.",
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
