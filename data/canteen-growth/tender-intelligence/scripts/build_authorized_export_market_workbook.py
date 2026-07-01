#!/usr/bin/env python3
"""Build a market-intelligence workbook from authorized tender exports.

The script reads user-authorized Excel exports placed under
imports/authorized_exports/, combines them with the current master table, and
outputs a deduped workbook for market analysis. It does not log in to any site
or bypass platform export limits.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from collect_daily_tenders import (
    MASTER_COLUMNS,
    YIFANGBAO_EXPORT_COLUMNS,
    clean_cell,
    competitor_rows,
    money_cell,
    normalize_historical_tender_row,
    now_shanghai,
    read_csv_rows,
    record_dedupe_key,
    strip_tags,
    write_csv,
    write_xlsx,
    yifangbao_export_rows,
)


WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IMPORT_ROOT = WORKSPACE_ROOT / "imports" / "authorized_exports"
DEFAULT_MASTER_CSV = WORKSPACE_ROOT / "runs" / "master" / "smart_canteen_tender_master.csv"
DEFAULT_COMPETITORS = WORKSPACE_ROOT / "config" / "competitor-companies.json"
DEFAULT_KEYWORDS = WORKSPACE_ROOT / "config" / "keywords.json"
DEFAULT_OUTPUT_DIR = WORKSPACE_ROOT / "runs" / "market_intelligence"

AUTHORIZED_SOURCE_ID = "authorized_yifangbao_qianlima_export"
AUTHORIZED_SOURCE_NAME = "乙方宝/千里马授权导出"


EXPORT_23_HEADER_MAP = {
    "采购关键词": "关键词",
    "预采金额（元）": "中标金额（元）",
    "信息详情链接": "官网查看地址",
    "招标单位_单位名称": "招标单位名称",
    "中标单位_单位名称": "中标单位名称",
    "招标阶段": "中标阶段",
    "招标金额（元）": "中标金额（元）",
}


ANALYSIS_COLUMNS = [
    "market_record_id",
    "current_stage",
    "all_stages",
    "project_name",
    "project_no",
    "publish_date_first",
    "publish_date_latest",
    "province",
    "city",
    "district",
    "buyer_name",
    "buyer_contact",
    "buyer_phone",
    "winner_name",
    "winner_contact",
    "winner_phone",
    "amount_yuan",
    "keyword_tags",
    "demand_tags",
    "product_tags",
    "competitor_match",
    "source_ids",
    "source_urls",
    "record_count",
    "review_status",
    "next_action",
]


BUYER_COLUMNS = [
    "buyer_name",
    "province",
    "city",
    "district",
    "project_count",
    "latest_publish_date",
    "stage_mix",
    "keyword_tags",
    "product_tags",
    "contact",
    "phone",
    "sample_project",
    "review_status",
]


COMPETITOR_SIGNAL_COLUMNS = [
    "company_name",
    "matched_alias",
    "competitor_class",
    "segment",
    "priority",
    "project_count",
    "latest_publish_date",
    "stage_mix",
    "amount_total_yuan",
    "sample_project",
    "source_role",
    "review_status",
]


PRODUCT_SIGNAL_COLUMNS = [
    "product_tag",
    "project_count",
    "latest_publish_date",
    "stage_mix",
    "amount_total_yuan",
    "sample_project",
]


MERGE_COLUMNS = [
    "merge_key",
    "record_count",
    "project_name",
    "buyer_name",
    "all_stages",
    "source_ids",
    "source_urls",
    "review_status",
]


QUALITY_COLUMNS = [
    "metric",
    "value",
    "note",
]


SOURCE_MANIFEST_COLUMNS = [
    "source_file",
    "raw_archive_file",
    "sha256",
    "file_size_bytes",
    "raw_rows",
    "normalized_rows",
    "stage_top",
    "keyword_top",
    "publish_date_min",
    "publish_date_max",
    "source_url_rows",
    "trace_status",
    "scope_note",
]


PRODUCT_PATTERNS = [
    ("智慧食堂", ["智慧食堂", "智慧餐厅", "数字食堂", "食堂智慧化"]),
    ("一卡通/校园卡", ["一卡通", "校园一卡通", "校园卡"]),
    ("消费/结算系统", ["消费系统", "消费机", "结算", "刷脸消费", "支付"]),
    ("食安监管/明厨亮灶", ["食安监管", "明厨亮灶", "阳光厨房", "智慧后厨", "留样"]),
    ("供应链/进销存/溯源", ["食材验收", "食材溯源", "进销存", "供应商管理"]),
    ("营养/团餐管理", ["营养餐", "智慧营养", "团餐", "团餐管理"]),
    ("运维/维保", ["维保", "运维", "维护"]),
    ("硬件设备", ["设备", "终端", "显示器", "摄像", "读卡", "闸机"]),
    ("软件/平台/系统", ["软件", "平台", "系统", "集成", "接口"]),
]


DEMAND_PATTERNS = [
    ("采购招标", ["招标", "采购", "磋商", "谈判", "询价"]),
    ("中标成交", ["中标", "成交", "候选", "合同"]),
    ("食堂经营管理", ["食堂", "餐厅", "餐饮", "团餐"]),
    ("校园后勤", ["学校", "学院", "大学", "中学", "小学", "幼儿园", "校园"]),
    ("医院/机关/企事业", ["医院", "机关", "公司", "集团", "事业"]),
    ("信息化升级", ["信息化", "数字", "智慧", "平台", "系统", "软件"]),
    ("安全监管", ["食品安全", "食安", "监管", "明厨亮灶"]),
]


STAGE_PRIORITY = [
    "招标",
    "采购意向",
    "前期商机",
    "候选人公示",
    "中标通知",
    "成交",
    "合同公告",
    "验收合同",
    "拟在建",
    "其他",
]


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_export_date(value: Any) -> str:
    text = clean_cell(value)
    if not text:
        return ""
    for fmt in ("%Y/%m/%d", "%Y-%m-%d", "%Y.%m.%d"):
        try:
            return dt.datetime.strptime(text[:10], fmt).date().isoformat()
        except ValueError:
            pass
    match = re.search(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})", text)
    if match:
        try:
            return dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3))).isoformat()
        except ValueError:
            return text
    return text


def read_xls_rows(path: Path) -> list[dict[str, Any]]:
    try:
        import xlrd  # type: ignore
    except ImportError as exc:
        raise RuntimeError("xlrd is required to read legacy .xls authorized exports") from exc
    book = xlrd.open_workbook(str(path))
    sheet = book.sheet_by_index(0)
    if sheet.nrows < 2:
        return []
    row0 = [clean_cell(sheet.cell_value(0, col)) for col in range(sheet.ncols)]
    row1 = [clean_cell(sheet.cell_value(1, col)) for col in range(sheet.ncols)]
    headers: list[str] = []
    for top, sub in zip(row0, row1):
        if top and sub and top != sub:
            header = f"{top}_{sub}"
        else:
            header = top or sub
        headers.append(EXPORT_23_HEADER_MAP.get(header, header))
    rows: list[dict[str, Any]] = []
    for row_idx in range(2, sheet.nrows):
        row = {headers[col] or f"col{col + 1}": clean_cell(sheet.cell_value(row_idx, col)) for col in range(sheet.ncols)}
        if any(row.values()):
            row["_source_file"] = str(path)
            row["_source_row"] = str(row_idx + 1)
            rows.append(row)
    return rows


def read_authorized_export(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        rows = read_csv_rows(path)
        for idx, row in enumerate(rows, start=2):
            row["_source_file"] = str(path)
            row["_source_row"] = str(idx)
        return rows
    return read_xls_rows(path)


def normalized_authorized_row(row: dict[str, Any], source_file: Path, row_number: int) -> dict[str, Any]:
    mapped = dict(row)
    for column in YIFANGBAO_EXPORT_COLUMNS:
        mapped.setdefault(column, "")
    if not clean_cell(mapped.get("关键词")):
        mapped["关键词"] = clean_cell(mapped.get("采购关键词", ""))
    if not clean_cell(mapped.get("中标金额（元）")):
        mapped["中标金额（元）"] = clean_cell(mapped.get("预采金额（元）", ""))
    if not clean_cell(mapped.get("官网查看地址")):
        mapped["官网查看地址"] = clean_cell(mapped.get("信息详情链接", ""))
    if not clean_cell(mapped.get("中标阶段")) and (
        clean_cell(mapped.get("预采时间", "")) or "采购意向" in source_file.name
    ):
        mapped["中标阶段"] = "采购意向"
    if not clean_cell(mapped.get("招标单位名称")):
        mapped["招标单位名称"] = clean_cell(mapped.get("招标单位_单位名称", ""))
    if not clean_cell(mapped.get("中标单位名称")):
        mapped["中标单位名称"] = clean_cell(mapped.get("中标单位_单位名称", ""))
    mapped["信息发布时间"] = parse_export_date(mapped.get("信息发布时间"))
    normalized = normalize_historical_tender_row(mapped, source_file, row_number)
    normalized.update(
        {
            "project_id": "auth-" + hashlib.sha1(
                "|".join(
                    [
                        normalized.get("source_url", ""),
                        normalized.get("project_no", ""),
                        normalized.get("project_name", ""),
                        normalized.get("buyer_name", ""),
                        normalized.get("winner_name", ""),
                        normalized.get("publish_date", ""),
                    ]
                ).encode("utf-8")
            ).hexdigest()[:12],
            "source_platform": AUTHORIZED_SOURCE_NAME,
            "source_id": AUTHORIZED_SOURCE_ID,
            "source_category": "authorized_or_user_provided_export",
            "opportunity_type": "authorized_export",
            "detail_fetch_status": "authorized_export",
            "next_sales_action": "授权导出线索：先按去重看板确认项目阶段、需求方和竞品，再决定销售跟进或源头核验。",
        }
    )
    return normalized


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", "", clean_cell(value)).lower()


def normalized_project_name(name: str) -> str:
    text = normalize_text(name)
    text = re.sub(r"(结果公告|成交结果公告|中标公告|中标通知|候选人公示|招标公告|采购公告|合同公告|公示)$", "", text)
    return text


def market_merge_key(row: dict[str, Any]) -> str:
    project_no = clean_cell(row.get("project_no", ""))
    if project_no and project_no not in {"--", "-", "无", "暂无"}:
        return "project_no:" + project_no
    url = clean_cell(row.get("source_url", ""))
    if url:
        match = re.search(r"/(\d{6,})/", url)
        if match:
            return "source_no:" + match.group(1)
    parts = [
        normalized_project_name(row.get("project_name", "")),
        normalize_text(row.get("buyer_name", "")),
        clean_cell(row.get("publish_date", ""))[:7],
        normalize_text(row.get("buyer_region", "")),
    ]
    return "fuzzy:" + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()


def split_region(row: dict[str, Any]) -> tuple[str, str, str]:
    region = clean_cell(row.get("buyer_region", ""))
    parts = [part.strip() for part in region.split("/") if part.strip()]
    return (
        parts[0] if len(parts) > 0 else "",
        parts[1] if len(parts) > 1 else "",
        parts[2] if len(parts) > 2 else "",
    )


def tags_from_patterns(text: str, patterns: list[tuple[str, list[str]]]) -> list[str]:
    tags = []
    for tag, needles in patterns:
        if any(needle.lower() in text.lower() for needle in needles):
            tags.append(tag)
    return tags


def amount_number(value: Any) -> float:
    text = clean_cell(value)
    if not text:
        return 0.0
    text = text.replace(",", "")
    match = re.search(r"\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else 0.0


def stage_rank(stage: str) -> int:
    for idx, item in enumerate(STAGE_PRIORITY):
        if item and item in stage:
            return idx
    return len(STAGE_PRIORITY)


def competitor_aliases(competitor_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for company in competitor_cfg.get("companies", []):
        aliases = [company.get("company_name", "")] + company.get("aliases", [])
        for alias in aliases:
            alias = clean_cell(alias)
            if not alias:
                continue
            rows.append(
                {
                    "company_name": company.get("company_name", ""),
                    "matched_alias": alias,
                    "competitor_class": company.get("competitor_class", ""),
                    "segment": company.get("segment", ""),
                    "priority": company.get("priority", ""),
                    "review_status": company.get("review_status", ""),
                }
            )
    rows.sort(key=lambda row: len(row["matched_alias"]), reverse=True)
    return rows


def matched_competitors(row: dict[str, Any], aliases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    text = " ".join(
        clean_cell(row.get(col, ""))
        for col in ["project_name", "buyer_name", "winner_name", "candidate_names", "procurement_object_summary", "notes"]
    )
    matches = []
    for alias_row in aliases:
        if alias_row["matched_alias"] and alias_row["matched_alias"] in text:
            matches.append(alias_row)
    return matches


def combine_unique(values: list[str]) -> str:
    seen = []
    for value in values:
        value = clean_cell(value)
        if value and value not in seen:
            seen.append(value)
    return "；".join(seen)


def counter_summary(values: list[str], limit: int = 8) -> str:
    counter = Counter(clean_cell(value) for value in values if clean_cell(value))
    return "；".join(f"{value}:{count}" for value, count in counter.most_common(limit))


def infer_scope_note(path: Path) -> str:
    name = path.name
    notes = []
    if "智慧食堂" in name:
        notes.append("订阅/关键词含智慧食堂")
    if "餐厅订阅" in name:
        notes.append("当前账号订阅范围为餐厅")
    for stage in ["招标", "采购意向", "中标", "拟在建", "前期商机"]:
        if stage in name:
            notes.append(f"阶段={stage}")
    if not notes:
        notes.append("授权导出文件，范围以平台原始导出为准")
    return "；".join(notes)


def source_manifest_row(source_file: Path, archived_file: Path, raw_rows: list[dict[str, Any]], norm_rows: list[dict[str, Any]]) -> dict[str, Any]:
    dates = [clean_cell(row.get("publish_date", "")) for row in norm_rows if clean_cell(row.get("publish_date", ""))]
    return {
        "source_file": str(source_file),
        "raw_archive_file": str(archived_file),
        "sha256": sha256_file(source_file),
        "file_size_bytes": source_file.stat().st_size,
        "raw_rows": len(raw_rows),
        "normalized_rows": len(norm_rows),
        "stage_top": counter_summary([row.get("stage", "") for row in norm_rows]),
        "keyword_top": counter_summary([row.get("matched_keywords", "") for row in norm_rows]),
        "publish_date_min": min(dates) if dates else "",
        "publish_date_max": max(dates) if dates else "",
        "source_url_rows": sum(1 for row in norm_rows if clean_cell(row.get("source_url", ""))),
        "trace_status": "project_local_authorized_export_copy",
        "scope_note": infer_scope_note(source_file),
    }


def current_stage(rows: list[dict[str, Any]]) -> str:
    stages = [clean_cell(row.get("stage", "")) for row in rows if clean_cell(row.get("stage", ""))]
    if not stages:
        return ""
    return sorted(stages, key=stage_rank)[0]


def build_analysis_rows(master_rows: list[dict[str, Any]], competitor_cfg: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    aliases = competitor_aliases(competitor_cfg)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in master_rows:
        if clean_cell(row.get("project_name", "")):
            grouped[market_merge_key(row)].append(row)

    analysis_rows: list[dict[str, Any]] = []
    merge_rows: list[dict[str, Any]] = []
    buyer_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    competitor_group: dict[str, dict[str, Any]] = {}
    product_group: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for key, rows in grouped.items():
        rows.sort(key=lambda row: clean_cell(row.get("publish_date", "")))
        first = rows[0]
        latest = rows[-1]
        province, city, district = split_region(latest)
        searchable_text = " ".join(
            clean_cell(row.get(col, ""))
            for row in rows
            for col in ["project_name", "customer_need_domains", "matched_keywords", "procurement_object_summary", "stage"]
        )
        product_tags = tags_from_patterns(searchable_text, PRODUCT_PATTERNS)
        demand_tags = tags_from_patterns(searchable_text, DEMAND_PATTERNS)
        comp_matches = []
        for row in rows:
            comp_matches.extend(matched_competitors(row, aliases))
        competitor_names = combine_unique([match["company_name"] for match in comp_matches])
        dates = [clean_cell(row.get("publish_date", "")) or clean_cell(row.get("target_date", "")) for row in rows]
        dates = [date for date in dates if date]
        amount = max(amount_number(row.get("award_amount", "")) or amount_number(row.get("budget_amount", "")) for row in rows)
        row_out = {
            "market_record_id": "mkt-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12],
            "current_stage": current_stage(rows),
            "all_stages": combine_unique([row.get("stage", "") for row in rows]),
            "project_name": clean_cell(latest.get("project_name", "")),
            "project_no": clean_cell(latest.get("project_no", "")),
            "publish_date_first": min(dates) if dates else "",
            "publish_date_latest": max(dates) if dates else "",
            "province": province,
            "city": city,
            "district": district,
            "buyer_name": clean_cell(latest.get("buyer_name", "")),
            "buyer_contact": "",
            "buyer_phone": "",
            "winner_name": clean_cell(latest.get("winner_name", "")),
            "winner_contact": "",
            "winner_phone": "",
            "amount_yuan": money_cell(amount),
            "keyword_tags": combine_unique([row.get("matched_keywords", "") or row.get("customer_need_domains", "") for row in rows]),
            "demand_tags": "；".join(product for product in demand_tags),
            "product_tags": "；".join(product for product in product_tags),
            "competitor_match": competitor_names,
            "source_ids": combine_unique([row.get("source_id", "") for row in rows]),
            "source_urls": combine_unique([row.get("source_url", "") for row in rows]),
            "record_count": len(rows),
            "review_status": "needs_manual_check" if len(rows) > 1 or not clean_cell(latest.get("source_url", "")) else "ready_for_analysis",
            "next_action": "优先核验源头公告和联系人；若为中标/候选，补竞品产品与报价；若为采购意向/招标，进入销售跟进。",
        }
        analysis_rows.append(row_out)
        merge_rows.append(
            {
                "merge_key": key,
                "record_count": len(rows),
                "project_name": row_out["project_name"],
                "buyer_name": row_out["buyer_name"],
                "all_stages": row_out["all_stages"],
                "source_ids": row_out["source_ids"],
                "source_urls": row_out["source_urls"],
                "review_status": row_out["review_status"],
            }
        )
        if row_out["buyer_name"]:
            buyer_group[row_out["buyer_name"]].append(row_out)
        for tag in product_tags:
            product_group[tag].append(row_out)
        for match in comp_matches:
            key_comp = match["company_name"]
            bucket = competitor_group.setdefault(
                key_comp,
                {
                    **match,
                    "projects": [],
                    "amount_total_yuan": 0.0,
                    "source_roles": [],
                },
            )
            bucket["projects"].append(row_out)
            bucket["amount_total_yuan"] += amount
            if row_out["winner_name"] and match["matched_alias"] in row_out["winner_name"]:
                bucket["source_roles"].append("winner")
            else:
                bucket["source_roles"].append("text_match")

    buyer_rows = []
    for buyer, rows in buyer_group.items():
        rows.sort(key=lambda row: row.get("publish_date_latest", ""), reverse=True)
        latest = rows[0]
        buyer_rows.append(
            {
                "buyer_name": buyer,
                "province": latest["province"],
                "city": latest["city"],
                "district": latest["district"],
                "project_count": len(rows),
                "latest_publish_date": latest["publish_date_latest"],
                "stage_mix": combine_unique([row["current_stage"] for row in rows]),
                "keyword_tags": combine_unique([row["keyword_tags"] for row in rows]),
                "product_tags": combine_unique([row["product_tags"] for row in rows]),
                "contact": latest["buyer_contact"],
                "phone": latest["buyer_phone"],
                "sample_project": latest["project_name"],
                "review_status": "needs_contact_enrichment",
            }
        )

    competitor_rows_out = []
    for company, data in competitor_group.items():
        rows = data["projects"]
        rows.sort(key=lambda row: row.get("publish_date_latest", ""), reverse=True)
        competitor_rows_out.append(
            {
                "company_name": company,
                "matched_alias": data["matched_alias"],
                "competitor_class": data["competitor_class"],
                "segment": data["segment"],
                "priority": data["priority"],
                "project_count": len(rows),
                "latest_publish_date": rows[0]["publish_date_latest"] if rows else "",
                "stage_mix": combine_unique([row["current_stage"] for row in rows]),
                "amount_total_yuan": money_cell(data["amount_total_yuan"]),
                "sample_project": rows[0]["project_name"] if rows else "",
                "source_role": combine_unique(data["source_roles"]),
                "review_status": data["review_status"],
            }
        )

    product_rows = []
    for tag, rows in product_group.items():
        rows.sort(key=lambda row: row.get("publish_date_latest", ""), reverse=True)
        product_rows.append(
            {
                "product_tag": tag,
                "project_count": len(rows),
                "latest_publish_date": rows[0]["publish_date_latest"] if rows else "",
                "stage_mix": combine_unique([row["current_stage"] for row in rows]),
                "amount_total_yuan": money_cell(sum(amount_number(row["amount_yuan"]) for row in rows)),
                "sample_project": rows[0]["project_name"] if rows else "",
            }
        )

    analysis_rows.sort(key=lambda row: (row["publish_date_latest"], amount_number(row["amount_yuan"])), reverse=True)
    merge_rows.sort(key=lambda row: int(row["record_count"]), reverse=True)
    buyer_rows.sort(key=lambda row: (int(row["project_count"]), row["latest_publish_date"]), reverse=True)
    competitor_rows_out.sort(key=lambda row: (int(row["project_count"]), amount_number(row["amount_total_yuan"])), reverse=True)
    product_rows.sort(key=lambda row: int(row["project_count"]), reverse=True)
    return analysis_rows, buyer_rows, competitor_rows_out, product_rows, merge_rows


def quality_rows(
    authorized_files: list[Path],
    source_manifest_rows: list[dict[str, Any]],
    authorized_raw_rows: list[dict[str, Any]],
    authorized_norm_rows: list[dict[str, Any]],
    master_rows: list[dict[str, Any]],
    analysis_rows: list[dict[str, Any]],
    buyer_rows: list[dict[str, Any]],
    competitor_rows_out: list[dict[str, Any]],
    product_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    dates = [row.get("publish_date_latest", "") for row in analysis_rows if row.get("publish_date_latest")]
    auth_dates = [parse_export_date(row.get("信息发布时间")) for row in authorized_raw_rows if row.get("信息发布时间")]
    return [
        {"metric": "authorized_export_file_count", "value": len(authorized_files), "note": "放入 imports/authorized_exports 的授权导出文件数"},
        {"metric": "authorized_export_manifest_rows", "value": len(source_manifest_rows), "note": "逐文件溯源清单行数；应等于授权导出文件数"},
        {"metric": "authorized_export_raw_rows", "value": len(authorized_raw_rows), "note": "授权导出原始数据行，不含表头"},
        {"metric": "authorized_export_normalized_rows", "value": len(authorized_norm_rows), "note": "转换成项目规范字段后的授权导出行"},
        {"metric": "combined_input_rows", "value": len(master_rows), "note": "现有 master + 授权导出规范行，去重前"},
        {"metric": "deduped_market_records", "value": len(analysis_rows), "note": "按项目编号/源 URL/名称需求方时间窗口去重后的分析行"},
        {"metric": "buyer_count", "value": len(buyer_rows), "note": "去重后的需求方数量"},
        {"metric": "competitor_signal_count", "value": len(competitor_rows_out), "note": "命中竞品配置别名的公司数量；未命中不代表不是竞品"},
        {"metric": "product_signal_count", "value": len(product_rows), "note": "按标题/关键词归类出的产品方向数量"},
        {"metric": "authorized_export_date_min", "value": min(auth_dates) if auth_dates else "", "note": "授权导出发布日期最早值"},
        {"metric": "authorized_export_date_max", "value": max(auth_dates) if auth_dates else "", "note": "授权导出发布日期最晚值"},
        {"metric": "market_date_min", "value": min(dates) if dates else "", "note": "合并市场表发布日期最早值"},
        {"metric": "market_date_max", "value": max(dates) if dates else "", "note": "合并市场表发布日期最晚值"},
        {"metric": "fullness_caveat", "value": "not_platform_full_dump", "note": "当前仅代表授权导出、历史导入、公开采集的合并结果；是否等于平台全量取决于站内阶段/账号额度是否全部导出。"},
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Build smart-canteen market workbook from authorized exports and master data.")
    parser.add_argument("--import-root", default=str(DEFAULT_IMPORT_ROOT))
    parser.add_argument("--master-csv", default=str(DEFAULT_MASTER_CSV))
    parser.add_argument("--competitors", default=str(DEFAULT_COMPETITORS))
    parser.add_argument("--keywords", default=str(DEFAULT_KEYWORDS))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    import_root = Path(args.import_root)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    run_id = now_shanghai().strftime("%Y%m%d-%H%M%S")
    raw_archive = output_dir / run_id / "raw_authorized_exports"
    raw_archive.mkdir(parents=True, exist_ok=True)

    authorized_files = sorted(
        path
        for path in import_root.rglob("*")
        if path.is_file() and path.suffix.lower() in {".xls", ".xlsx", ".csv"}
    )
    authorized_raw_rows: list[dict[str, Any]] = []
    authorized_norm_rows: list[dict[str, Any]] = []
    authorized_yfb_rows: list[dict[str, Any]] = []
    source_manifest_rows: list[dict[str, Any]] = []
    for source_file in authorized_files:
        archived = raw_archive / source_file.name
        if archived.resolve() != source_file.resolve():
            shutil.copy2(source_file, archived)
        rows = read_authorized_export(source_file)
        file_norm_rows: list[dict[str, Any]] = []
        for row in rows:
            row["_source_file"] = str(source_file)
            authorized_raw_rows.append(row)
            source_row_number = int(row.get("_source_row") or len(authorized_norm_rows) + 2)
            norm = normalized_authorized_row(row, source_file, source_row_number)
            authorized_norm_rows.append(norm)
            file_norm_rows.append(norm)
            yfb = {column: clean_cell(row.get(column, "")) for column in YIFANGBAO_EXPORT_COLUMNS}
            if not yfb["关键词"]:
                yfb["关键词"] = clean_cell(row.get("采购关键词", ""))
            if not yfb["中标金额（元）"]:
                yfb["中标金额（元）"] = clean_cell(row.get("预采金额（元）", ""))
            if not yfb["官网查看地址"]:
                yfb["官网查看地址"] = clean_cell(row.get("信息详情链接", ""))
            if not yfb["中标阶段"] and (clean_cell(row.get("预采时间", "")) or "采购意向" in source_file.name):
                yfb["中标阶段"] = "采购意向"
            if not yfb["招标单位名称"]:
                yfb["招标单位名称"] = clean_cell(row.get("招标单位_单位名称", ""))
            if not yfb["中标单位名称"]:
                yfb["中标单位名称"] = clean_cell(row.get("中标单位_单位名称", ""))
            yfb["信息发布时间"] = parse_export_date(yfb.get("信息发布时间"))
            authorized_yfb_rows.append(yfb)
        source_manifest_rows.append(source_manifest_row(source_file, archived, rows, file_norm_rows))

    current_master_rows = read_csv_rows(Path(args.master_csv))
    combined_rows = current_master_rows + authorized_norm_rows
    competitor_cfg = load_json(Path(args.competitors))
    keyword_cfg = load_json(Path(args.keywords))
    analysis_rows, buyer_rows, competitor_signal_rows, product_rows, merge_rows = build_analysis_rows(combined_rows, competitor_cfg)
    quality = quality_rows(
        authorized_files,
        source_manifest_rows,
        authorized_raw_rows,
        authorized_norm_rows,
        combined_rows,
        analysis_rows,
        buyer_rows,
        competitor_signal_rows,
        product_rows,
    )

    out_root = output_dir / run_id
    normalized_csv = out_root / "authorized_export_normalized.csv"
    source_manifest_csv = out_root / "authorized_export_file_manifest.csv"
    yfb_csv = out_root / "authorized_export_yifangbao_fields.csv"
    dashboard_csv = out_root / "market_project_dashboard.csv"
    buyer_csv = out_root / "buyer_demand_summary.csv"
    competitor_csv = out_root / "competitor_signal_summary.csv"
    product_csv = out_root / "product_signal_summary.csv"
    quality_csv = out_root / "quality_and_coverage.csv"
    workbook_path = out_root / "smart_canteen_market_intelligence.xlsx"

    write_csv(normalized_csv, authorized_norm_rows, MASTER_COLUMNS)
    write_csv(source_manifest_csv, source_manifest_rows, SOURCE_MANIFEST_COLUMNS)
    write_csv(yfb_csv, authorized_yfb_rows, YIFANGBAO_EXPORT_COLUMNS)
    write_csv(dashboard_csv, analysis_rows, ANALYSIS_COLUMNS)
    write_csv(buyer_csv, buyer_rows, BUYER_COLUMNS)
    write_csv(competitor_csv, competitor_signal_rows, COMPETITOR_SIGNAL_COLUMNS)
    write_csv(product_csv, product_rows, PRODUCT_SIGNAL_COLUMNS)
    write_csv(quality_csv, quality, QUALITY_COLUMNS)

    sheets = {
        "质量覆盖说明": [QUALITY_COLUMNS] + [[row.get(col, "") for col in QUALITY_COLUMNS] for row in quality],
        "授权导出文件清单": [SOURCE_MANIFEST_COLUMNS] + [[row.get(col, "") for col in SOURCE_MANIFEST_COLUMNS] for row in source_manifest_rows],
        "商机看板_去重后": [ANALYSIS_COLUMNS] + [[row.get(col, "") for col in ANALYSIS_COLUMNS] for row in analysis_rows],
        "需求方汇总": [BUYER_COLUMNS] + [[row.get(col, "") for col in BUYER_COLUMNS] for row in buyer_rows],
        "竞品公司信号": [COMPETITOR_SIGNAL_COLUMNS] + [[row.get(col, "") for col in COMPETITOR_SIGNAL_COLUMNS] for row in competitor_signal_rows],
        "竞品产品需求信号": [PRODUCT_SIGNAL_COLUMNS] + [[row.get(col, "") for col in PRODUCT_SIGNAL_COLUMNS] for row in product_rows],
        "重复合并记录": [MERGE_COLUMNS] + [[row.get(col, "") for col in MERGE_COLUMNS] for row in merge_rows],
        "原始导出_乙方宝字段": [YIFANGBAO_EXPORT_COLUMNS] + [[row.get(col, "") for col in YIFANGBAO_EXPORT_COLUMNS] for row in authorized_yfb_rows],
        "授权导出_规范化": [MASTER_COLUMNS] + [[row.get(col, "") for col in MASTER_COLUMNS] for row in authorized_norm_rows],
        "关键词配置": [["query_group", "keywords"]]
        + [[group.get("id", ""), "；".join(group.get("keywords", []))] for group in keyword_cfg.get("query_groups", [])],
        "竞品配置": [list(competitor_rows(competitor_cfg)[0].keys())] + [list(row.values()) for row in competitor_rows(competitor_cfg)] if competitor_rows(competitor_cfg) else [["empty"]],
    }
    write_xlsx(workbook_path, sheets)

    manifest = {
        "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
        "authorized_files": [str(path) for path in authorized_files],
        "authorized_raw_rows": len(authorized_raw_rows),
        "authorized_file_manifest_path": str(source_manifest_csv),
        "authorized_normalized_rows": len(authorized_norm_rows),
        "combined_input_rows": len(combined_rows),
        "deduped_market_records": len(analysis_rows),
        "buyer_count": len(buyer_rows),
        "competitor_signal_count": len(competitor_signal_rows),
        "product_signal_count": len(product_rows),
        "workbook_path": str(workbook_path),
        "csv_outputs": {
            "authorized_normalized": str(normalized_csv),
            "authorized_file_manifest": str(source_manifest_csv),
            "authorized_yifangbao_fields": str(yfb_csv),
            "market_project_dashboard": str(dashboard_csv),
            "buyer_demand_summary": str(buyer_csv),
            "competitor_signal_summary": str(competitor_csv),
            "product_signal_summary": str(product_csv),
            "quality_and_coverage": str(quality_csv),
        },
        "caveat": "This workbook is an authorized-export and public-source market dataset, not proof of a complete platform database dump unless every platform stage and quota segment has been exported.",
    }
    manifest_path = out_root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
