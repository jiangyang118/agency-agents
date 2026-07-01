#!/usr/bin/env python3
"""Run bottom-up tender deep dive from source pages, attachments, and exports.

Order of evidence:
1. Public source/origin pages and attachments that can be fetched without bypass.
2. Authorized export body text already supplied by the user.
3. Aggregator URLs as trace-only clues, not as downloaded detail evidence.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import html
import json
import mimetypes
import os
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup
from openpyxl import Workbook

from collect_daily_tenders import clean_cell, write_csv
from deep_mine_tender_details import extract_category_hits, load_taxonomy, module_device_mentions, smart_relevance


WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
DELIVERABLE_ROOT = WORKSPACE_ROOT / "deliverables" / "latest"
DEFAULT_DASHBOARD = DELIVERABLE_ROOT / "process" / "market_project_dashboard.csv"
DEFAULT_YFB_FIELDS = DELIVERABLE_ROOT / "process" / "authorized_export_yifangbao_fields.csv"
DEFAULT_ORIGINS = WORKSPACE_ROOT / "runs" / "master" / "source_origins" / "tender_origin_candidates.csv"
DEFAULT_RAW_ROOT = WORKSPACE_ROOT / "raw" / "daily"
DEFAULT_TAXONOMY = WORKSPACE_ROOT / "config" / "deep_dive" / "smart_canteen_product_taxonomy.json"
DEFAULT_OUTPUT_ROOT = WORKSPACE_ROOT / "runs" / "bottom_up_deep_dive"

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125 Safari/537.36"

DETAIL_COLUMNS = [
    "market_record_id",
    "project_name",
    "buyer_name",
    "current_stage",
    "publish_date_latest",
    "amount_yuan",
    "smart_relevance_level",
    "smart_relevance_reason",
    "deep_dive_status",
    "best_evidence_tier",
    "evidence_source_count",
    "fetched_source_count",
    "attachment_count",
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
    "competitor_or_winner",
    "evidence_snippets",
    "source_urls",
    "origin_urls",
    "attachment_paths",
    "trace_note",
]

SOURCE_COLUMNS = [
    "source_id",
    "source_tier",
    "project_name",
    "origin_url",
    "domain",
    "fetch_status",
    "http_status",
    "content_type",
    "text_length",
    "local_path",
    "sha256",
    "evidence_reason",
    "source_record",
]

ATTACHMENT_COLUMNS = [
    "attachment_id",
    "project_name",
    "parent_url",
    "attachment_url",
    "fetch_status",
    "http_status",
    "content_type",
    "bytes",
    "local_path",
    "sha256",
]

PRODUCT_COLUMNS = [
    "market_record_id",
    "project_name",
    "item_name",
    "category_guess",
    "evidence_tier",
    "evidence_source",
]


def now_shanghai() -> dt.datetime:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha1_text(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8", errors="ignore")).hexdigest()[:16]


def normalize_key(value: str) -> str:
    return re.sub(r"\s+", "", clean_cell(value)).lower()


def domain(url: str) -> str:
    return urllib.parse.urlparse(url).netloc.lower()


def safe_name(value: str, max_len: int = 90) -> str:
    value = re.sub(r"[^\w\u4e00-\u9fff.-]+", "_", value).strip("_")
    return value[:max_len] or "source"


def text_from_html(source: str) -> tuple[str, str, list[str]]:
    soup = BeautifulSoup(source, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.extract()
    title = clean_cell(soup.title.get_text(" ")) if soup.title else ""
    text = html.unescape(soup.get_text("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    links = []
    for a in soup.select("a[href]"):
        href = a.get("href", "")
        if href:
            links.append(href)
    return title, text, links


def fetch_url(url: str, timeout: float, max_bytes: int) -> dict[str, Any]:
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
    try:
        response = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True, stream=True)
        status = response.status_code
        content_type = response.headers.get("content-type", "")
        chunks = []
        total = 0
        for chunk in response.iter_content(chunk_size=65536):
            if not chunk:
                continue
            chunks.append(chunk)
            total += len(chunk)
            if total > max_bytes:
                return {
                    "status": "too_large",
                    "http_status": status,
                    "url": response.url,
                    "content_type": content_type,
                    "content": b"".join(chunks),
                }
        content = b"".join(chunks)
        if status >= 400:
            return {"status": f"http_{status}", "http_status": status, "url": response.url, "content_type": content_type, "content": content}
        return {"status": "ok", "http_status": status, "url": response.url, "content_type": content_type, "content": content}
    except Exception as exc:
        return {"status": f"error:{type(exc).__name__}", "http_status": "", "url": url, "content_type": "", "content": b""}


def is_public_fetchable_origin(row: dict[str, str]) -> bool:
    access = row.get("origin_access_level", "")
    if "require_account" in access or "authorized" in access:
        return False
    url = row.get("origin_url", "")
    if not url.startswith("http"):
        return False
    d = domain(url)
    if any(block in d for block in ["qianlima.com", "yfbzb.com"]):
        return False
    path = urllib.parse.urlparse(url).path.lower()
    if path in {"", "/"} and row.get("origin_confidence") != "high":
        return False
    return True


def is_attachment_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    path = parsed.path.lower()
    query = parsed.query.lower()
    if any(path.endswith(ext) for ext in [".pdf", ".doc", ".docx", ".xls", ".xlsx", ".zip", ".rar"]):
        return True
    return any(term in path + "?" + query for term in ["download", "file", "attach", "accesscode", "guid="])


def absolutize_links(base_url: str, links: list[str]) -> list[str]:
    out = []
    for link in links:
        link = html.unescape(link).strip()
        if not link or link.startswith("javascript:") or link.startswith("#"):
            continue
        abs_url = urllib.parse.urljoin(base_url, link)
        if abs_url.startswith("http") and is_attachment_url(abs_url) and abs_url not in out:
            out.append(abs_url)
    return out[:20]


def write_blob(path: Path, data: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return sha256_bytes(data)


def decode_content_text(content: bytes, content_type: str) -> str:
    if not content:
        return ""
    if "pdf" in content_type.lower():
        return ""
    for enc in ["utf-8", "gb18030", "gbk"]:
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="ignore")


def fetch_origin_worker(row: dict[str, str], out_dir: str, timeout: float, max_bytes: int) -> tuple[dict[str, Any], list[str]]:
    url = row.get("origin_url", "")
    result = fetch_url(url, timeout, max_bytes)
    content = result.get("content", b"")
    final_url = result.get("url", url)
    d = domain(final_url)
    ext = mimetypes.guess_extension((result.get("content_type", "").split(";")[0] or "").strip()) or Path(urllib.parse.urlparse(final_url).path).suffix or ".bin"
    local_path = ""
    text = ""
    links: list[str] = []
    digest = ""
    if content and result["status"] in {"ok", "too_large"}:
        digest = sha256_bytes(content)
        local = Path(out_dir) / "source_pages" / d / f"{safe_name(row.get('project_name') or row.get('record_index') or sha1_text(final_url))}_{sha1_text(final_url)}{ext}"
        write_blob(local, content)
        local_path = str(local)
        if "html" in result.get("content_type", "").lower() or ext in {".html", ".htm", ".bin", ".txt"}:
            raw_text = decode_content_text(content, result.get("content_type", ""))
            _, text, links = text_from_html(raw_text)
        else:
            text = ""
    source_id = sha1_text(row.get("record_source", "") + row.get("record_index", "") + final_url)
    source_row = {
        "source_id": source_id,
        "source_tier": "source_origin_public_fetch",
        "project_name": row.get("project_name", ""),
        "origin_url": final_url,
        "domain": d,
        "fetch_status": result["status"],
        "http_status": result.get("http_status", ""),
        "content_type": result.get("content_type", ""),
        "text_length": len(text),
        "local_path": local_path,
        "sha256": digest,
        "evidence_reason": row.get("origin_reason", ""),
        "source_record": json.dumps(row, ensure_ascii=False)[:1500],
        "_text": text[:250000],
        "_links": absolutize_links(final_url, links),
    }
    return source_row, source_row["_links"]


def fetch_attachment_worker(project_name: str, parent_url: str, url: str, out_dir: str, timeout: float, max_bytes: int) -> dict[str, Any]:
    result = fetch_url(url, timeout, max_bytes)
    content = result.get("content", b"")
    final_url = result.get("url", url)
    d = domain(final_url)
    ext = mimetypes.guess_extension((result.get("content_type", "").split(";")[0] or "").strip()) or Path(urllib.parse.urlparse(final_url).path).suffix or ".bin"
    digest = sha256_bytes(content) if content else ""
    local_path = ""
    if content and result["status"] in {"ok", "too_large"}:
        local = Path(out_dir) / "attachments" / d / f"{safe_name(project_name)}_{sha1_text(final_url)}{ext}"
        write_blob(local, content)
        local_path = str(local)
    return {
        "attachment_id": sha1_text(project_name + parent_url + final_url),
        "project_name": project_name,
        "parent_url": parent_url,
        "attachment_url": final_url,
        "fetch_status": result["status"],
        "http_status": result.get("http_status", ""),
        "content_type": result.get("content_type", ""),
        "bytes": len(content),
        "local_path": local_path,
        "sha256": digest,
    }


def load_yfb_evidence(rows: list[dict[str, str]]) -> dict[str, list[dict[str, Any]]]:
    mapping: dict[str, list[dict[str, Any]]] = {}
    for idx, row in enumerate(rows, start=1):
        text = "\n".join([row.get("项目名称", ""), row.get("正文摘要", ""), row.get("公告内容", ""), row.get("html内容", "")])
        key = normalize_key(row.get("项目名称", ""))
        if not key:
            continue
        mapping.setdefault(key, []).append(
            {
                "source_tier": "authorized_export_body",
                "source_id": f"yfb-{idx}",
                "project_name": row.get("项目名称", ""),
                "text": text[:250000],
                "origin_url": row.get("官网查看地址", ""),
                "attachment_hint": row.get("包含附件", ""),
            }
        )
    return mapping


def load_raw_evidence(raw_root: Path) -> list[dict[str, Any]]:
    out = []
    for path in sorted(raw_root.glob("**/*.html")):
        raw = path.read_text(encoding="utf-8", errors="ignore")
        title, text, links = text_from_html(raw)
        out.append(
            {
                "source_tier": "local_public_raw_html",
                "source_id": f"raw-{sha1_text(str(path))}",
                "project_name": title,
                "text": text[:250000],
                "origin_url": str(path),
                "links": links,
            }
        )
    return out


def evidence_lines(text: str, terms: list[str], limit: int = 18) -> list[str]:
    lines = [clean_cell(line) for line in text.splitlines()]
    lines = [line for line in lines if line]
    hits = []
    for idx, line in enumerate(lines):
        if any(term in line for term in terms):
            start = max(0, idx - 1)
            end = min(len(lines), idx + 3)
            snippet = " / ".join(lines[start:end])
            if snippet not in hits:
                hits.append(snippet)
        if len(hits) >= limit:
            break
    return hits


def product_names_from_text(text: str) -> list[str]:
    names = []
    patterns = [
        r"name[:：]?[\"']?([\u4e00-\u9fffA-Za-z0-9（）()/-]{2,40}(?:系统|平台|终端|设备|软件|硬件|柜|秤|机|屏|网关|传感器|摄像机|交换机|服务器|中台|餐台|餐柜))",
        r"(智慧[\u4e00-\u9fffA-Za-z0-9（）()/-]{2,30}(?:系统|平台|终端|设备|中台|餐厅|食堂))",
        r"([\u4e00-\u9fffA-Za-z0-9（）()/-]{2,30}(?:留样柜|消毒柜|验货秤|出库机|摄像机|交换机|硬盘录像机|温湿度传感器|管理系统|监管平台|营养平台|采购平台))",
    ]
    for pattern in patterns:
        for match in re.findall(pattern, text):
            value = clean_cell(match)
            if 2 <= len(value) <= 60 and value not in names and not any(bad in value for bad in ["function", "href", "http"]):
                names.append(value)
    return names[:100]


def guess_item_category(name: str, taxonomy: dict[str, Any]) -> str:
    hits = extract_category_hits(name, taxonomy)
    label_by_id = {category["id"]: category["label"] for category in taxonomy["categories"]}
    labels = [label_by_id.get(key, key) for key, value in hits.items() if value and key != "parameter_terms"]
    rules = [
        ("前厅-软件系统", ["订餐", "点餐", "消费", "结算", "叫号", "餐厅服务"]),
        ("前厅-硬件设备", ["消费机", "结算台", "餐台", "餐柜", "显示屏", "叫号屏"]),
        ("后厨-软件系统", ["食安", "后厨", "采购", "进销存", "库存", "验收", "监管", "溯源", "菜谱", "带量"]),
        ("后厨-硬件设备", ["留样", "消毒", "验货秤", "出库机", "温湿度", "农残", "摄像机", "网关"]),
        ("平台与集成", ["平台", "系统", "中台", "接口", "网关", "服务器"]),
        ("AI与数据能力", ["AI", "算法", "行为分析", "识别", "预警"]),
    ]
    for label, terms in rules:
        if any(term in name for term in terms):
            labels.append(label)
    return "；".join(dict.fromkeys(labels)) or "未分类"


def summarize_row(row: dict[str, str], evidences: list[dict[str, Any]], taxonomy: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    combined_text = "\n".join(ev.get("text", "") for ev in evidences)
    initial_level, initial_reason = smart_relevance(row)
    evidence_level, evidence_reason = smart_relevance(row, combined_text[:20000])
    if {"excluded": 0, "weak": 1, "medium": 2, "strong": 3}.get(evidence_level, 0) >= {"excluded": 0, "weak": 1, "medium": 2, "strong": 3}.get(initial_level, 0):
        level, reason = evidence_level, evidence_reason
    else:
        level, reason = initial_level, initial_reason
    req_terms = ["采购需求", "技术参数", "功能要求", "项目概况", "建设内容", "设备清单", "货物需求", "服务要求", "评分标准", "参数要求"] + taxonomy.get("section_headings", [])
    param_terms = next((c["terms"] for c in taxonomy["categories"] if c["id"] == "parameter_terms"), [])
    req_snips = evidence_lines(combined_text, req_terms, limit=18)
    param_snips = evidence_lines(combined_text, param_terms, limit=18)
    evidence_text = "\n".join(req_snips + param_snips + product_names_from_text(combined_text))
    category_hits = extract_category_hits(evidence_text, taxonomy) if evidence_text else {c["id"]: "" for c in taxonomy["categories"]}
    software_mentions, hardware_mentions = module_device_mentions(evidence_text, taxonomy)
    source_tiers = [ev.get("source_tier", "") for ev in evidences]
    tier_rank = {"source_origin_public_fetch": 3, "local_public_raw_html": 3, "authorized_export_body": 2, "origin_candidate_snippet": 1}
    best_tier = max(source_tiers, key=lambda tier: tier_rank.get(tier, 0)) if source_tiers else ""
    fetched_count = sum(1 for ev in evidences if ev.get("source_tier") == "source_origin_public_fetch")
    attachment_paths = []
    for ev in evidences:
        attachment_paths.extend(ev.get("attachment_paths", []))
    if not evidences:
        status = "no_detail_evidence"
    elif req_snips or param_snips or any(category_hits.values()):
        status = "detail_extracted"
    else:
        status = "evidence_found_needs_manual_review"
    product_rows = []
    for item in product_names_from_text(combined_text):
        product_rows.append(
            {
                "market_record_id": row.get("market_record_id", ""),
                "project_name": row.get("project_name", ""),
                "item_name": item,
                "category_guess": guess_item_category(item, taxonomy),
                "evidence_tier": best_tier,
                "evidence_source": "；".join(ev.get("origin_url", "") for ev in evidences[:5]),
            }
        )
    detail = {
        "market_record_id": row.get("market_record_id", ""),
        "project_name": row.get("project_name", ""),
        "buyer_name": row.get("buyer_name", ""),
        "current_stage": row.get("current_stage", ""),
        "publish_date_latest": row.get("publish_date_latest", ""),
        "amount_yuan": row.get("amount_yuan", ""),
        "smart_relevance_level": level,
        "smart_relevance_reason": reason,
        "deep_dive_status": status,
        "best_evidence_tier": best_tier,
        "evidence_source_count": len(evidences),
        "fetched_source_count": fetched_count,
        "attachment_count": len(attachment_paths),
        "requirements_summary": " || ".join(req_snips)[:1800],
        "parameter_summary": " || ".join(param_snips)[:1800],
        "front_hall_software": category_hits.get("front_hall_software", ""),
        "front_hall_hardware": category_hits.get("front_hall_hardware", ""),
        "back_kitchen_software": category_hits.get("back_kitchen_software", ""),
        "back_kitchen_hardware": category_hits.get("back_kitchen_hardware", ""),
        "platform_integration": category_hits.get("platform_integration", ""),
        "ai_data_capability": category_hits.get("ai_data_capability", ""),
        "parameter_terms": category_hits.get("parameter_terms", ""),
        "hardware_device_mentions": hardware_mentions,
        "software_module_mentions": software_mentions,
        "competitor_or_winner": row.get("winner_name", "") or row.get("competitor_match", ""),
        "evidence_snippets": " || ".join(req_snips + param_snips)[:2200],
        "source_urls": row.get("source_urls", ""),
        "origin_urls": "；".join(ev.get("origin_url", "") for ev in evidences if ev.get("origin_url")),
        "attachment_paths": "；".join(attachment_paths),
        "trace_note": "源站/本地公开正文/授权导出正文分层抽取；无证据或被拦截不计为已下载详情。",
    }
    return detail, product_rows


def write_xlsx(path: Path, sheets: dict[str, tuple[list[str], list[dict[str, Any]]]]) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    for title, (columns, rows) in sheets.items():
        ws = wb.create_sheet(title[:31])
        ws.append(columns)
        for row in rows:
            ws.append([row.get(col, "") for col in columns])
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run bottom-up deep dive for all tender records.")
    parser.add_argument("--dashboard", default=str(DEFAULT_DASHBOARD))
    parser.add_argument("--yfb-fields", default=str(DEFAULT_YFB_FIELDS))
    parser.add_argument("--origins", default=str(DEFAULT_ORIGINS))
    parser.add_argument("--raw-root", default=str(DEFAULT_RAW_ROOT))
    parser.add_argument("--taxonomy", default=str(DEFAULT_TAXONOMY))
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT))
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--timeout", type=float, default=8)
    parser.add_argument("--max-bytes", type=int, default=8_000_000)
    parser.add_argument("--attachment-max-bytes", type=int, default=20_000_000)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--fetch-origins", action="store_true")
    parser.add_argument("--fetch-attachments", action="store_true")
    args = parser.parse_args()

    run_id = now_shanghai().strftime("%Y%m%d-%H%M%S")
    out_root = Path(args.output_root) / run_id
    out_root.mkdir(parents=True, exist_ok=True)

    taxonomy = load_taxonomy(Path(args.taxonomy))
    market_rows = read_csv_rows(Path(args.dashboard))
    if args.limit:
        market_rows = market_rows[: args.limit]
    yfb_map = load_yfb_evidence(read_csv_rows(Path(args.yfb_fields)))
    origin_rows = read_csv_rows(Path(args.origins))
    raw_evidences = load_raw_evidence(Path(args.raw_root))

    origin_by_project: dict[str, list[dict[str, str]]] = {}
    for origin in origin_rows:
        key = normalize_key(origin.get("project_name", ""))
        if key:
            origin_by_project.setdefault(key, []).append(origin)

    fetched_sources: list[dict[str, Any]] = []
    attachment_rows: list[dict[str, Any]] = []
    fetched_by_project: dict[str, list[dict[str, Any]]] = {}

    fetchable = [row for row in origin_rows if is_public_fetchable_origin(row)]
    unique_fetchable = []
    seen_urls = set()
    for row in fetchable:
        url = row.get("origin_url", "")
        if url in seen_urls:
            continue
        seen_urls.add(url)
        unique_fetchable.append(row)

    if args.fetch_origins:
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            futures = [executor.submit(fetch_origin_worker, row, str(out_root), args.timeout, args.max_bytes) for row in unique_fetchable]
            for idx, future in enumerate(as_completed(futures), start=1):
                source_row, links = future.result()
                fetched_sources.append(source_row)
                project_key = normalize_key(source_row.get("project_name", ""))
                if project_key:
                    fetched_by_project.setdefault(project_key, []).append(
                        {
                            "source_tier": "source_origin_public_fetch",
                            "source_id": source_row["source_id"],
                            "project_name": source_row.get("project_name", ""),
                            "text": source_row.get("_text", ""),
                            "origin_url": source_row.get("origin_url", ""),
                            "attachment_paths": [],
                        }
                    )
                if idx % 100 == 0:
                    print(json.dumps({"fetched_sources": idx, "total": len(unique_fetchable)}, ensure_ascii=False), flush=True)
    else:
        for row in unique_fetchable:
            fetched_sources.append(
                {
                    "source_id": sha1_text(row.get("origin_url", "")),
                    "source_tier": "source_origin_candidate_not_fetched",
                    "project_name": row.get("project_name", ""),
                    "origin_url": row.get("origin_url", ""),
                    "domain": domain(row.get("origin_url", "")),
                    "fetch_status": "not_fetched",
                    "http_status": "",
                    "content_type": "",
                    "text_length": 0,
                    "local_path": "",
                    "sha256": "",
                    "evidence_reason": row.get("origin_reason", ""),
                    "source_record": json.dumps(row, ensure_ascii=False)[:1500],
                }
            )

    if args.fetch_attachments and fetched_sources:
        attachment_jobs = []
        for source in fetched_sources:
            for link in source.get("_links", [])[:5]:
                attachment_jobs.append((source.get("project_name", ""), source.get("origin_url", ""), link))
        seen_attach = set()
        unique_jobs = []
        for job in attachment_jobs:
            if job[2] in seen_attach:
                continue
            seen_attach.add(job[2])
            unique_jobs.append(job)
        with ThreadPoolExecutor(max_workers=max(4, args.workers // 2)) as executor:
            futures = [
                executor.submit(fetch_attachment_worker, project, parent, url, str(out_root), args.timeout, args.attachment_max_bytes)
                for project, parent, url in unique_jobs
            ]
            for idx, future in enumerate(as_completed(futures), start=1):
                attachment_rows.append(future.result())
                if idx % 50 == 0:
                    print(json.dumps({"fetched_attachments": idx, "total": len(unique_jobs)}, ensure_ascii=False), flush=True)
        attachments_by_parent: dict[str, list[str]] = {}
        for att in attachment_rows:
            if att.get("local_path"):
                attachments_by_parent.setdefault(att.get("parent_url", ""), []).append(att["local_path"])
        for evs in fetched_by_project.values():
            for ev in evs:
                ev["attachment_paths"] = attachments_by_parent.get(ev.get("origin_url", ""), [])

    raw_by_project: dict[str, list[dict[str, Any]]] = {}
    for raw in raw_evidences:
        key = normalize_key(raw.get("project_name", ""))
        if key:
            raw_by_project.setdefault(key, []).append(raw)

    detail_rows = []
    product_rows = []
    for idx, row in enumerate(market_rows, start=1):
        key = normalize_key(row.get("project_name", ""))
        evidences: list[dict[str, Any]] = []
        evidences.extend(fetched_by_project.get(key, []))
        evidences.extend(raw_by_project.get(key, []))
        evidences.extend(yfb_map.get(key, []))
        for origin in origin_by_project.get(key, []):
            if origin.get("evidence_snippet"):
                evidences.append(
                    {
                        "source_tier": "origin_candidate_snippet",
                        "source_id": f"origin-{origin.get('record_index')}",
                        "project_name": origin.get("project_name", ""),
                        "text": origin.get("evidence_snippet", ""),
                        "origin_url": origin.get("origin_url", ""),
                    }
                )
        detail, products = summarize_row(row, evidences, taxonomy)
        detail_rows.append(detail)
        product_rows.extend(products)
        if idx % 500 == 0:
            print(json.dumps({"summarized": idx, "total": len(market_rows)}, ensure_ascii=False), flush=True)

    source_public = [{k: v for k, v in row.items() if not k.startswith("_")} for row in fetched_sources]
    detail_csv = out_root / "bottom_up_tender_detail_full.csv"
    source_csv = out_root / "source_fetch_log.csv"
    attachment_csv = out_root / "attachment_index.csv"
    product_csv = out_root / "product_item_signal_full.csv"
    workbook = out_root / "bottom_up_tender_deep_dive_full.xlsx"
    write_csv(detail_csv, detail_rows, DETAIL_COLUMNS)
    write_csv(source_csv, source_public, SOURCE_COLUMNS)
    write_csv(attachment_csv, attachment_rows, ATTACHMENT_COLUMNS)
    write_csv(product_csv, product_rows, PRODUCT_COLUMNS)
    write_xlsx(
        workbook,
        {
            "逐标深挖全量": (DETAIL_COLUMNS, detail_rows),
            "源站抓取日志": (SOURCE_COLUMNS, source_public),
            "附件索引": (ATTACHMENT_COLUMNS, attachment_rows),
            "产品设备信号": (PRODUCT_COLUMNS, product_rows),
        },
    )
    manifest = {
        "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
        "market_row_count": len(market_rows),
        "authorized_export_rows": sum(len(v) for v in yfb_map.values()),
        "origin_candidate_rows": len(origin_rows),
        "origin_fetchable_unique_urls": len(unique_fetchable),
        "fetched_source_rows": len(source_public),
        "attachment_rows": len(attachment_rows),
        "raw_html_rows": len(raw_evidences),
        "detail_extracted_count": sum(1 for row in detail_rows if row["deep_dive_status"] == "detail_extracted"),
        "no_detail_evidence_count": sum(1 for row in detail_rows if row["deep_dive_status"] == "no_detail_evidence"),
        "product_signal_rows": len(product_rows),
        "outputs": {
            "detail_csv": str(detail_csv),
            "source_fetch_log_csv": str(source_csv),
            "attachment_index_csv": str(attachment_csv),
            "product_signal_csv": str(product_csv),
            "workbook": str(workbook),
        },
        "caveat": "No login/CAPTCHA/paywall/WAF bypass. Blocked or unavailable sources remain explicit gaps.",
    }
    (out_root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
