#!/usr/bin/env python3
"""Deep-mine tender details, requirements, and smart-canteen product signals.

The script starts from the deduped market dashboard, then tries to enrich each
project with public detail pages. It does not bypass login, CAPTCHA, paywalls,
or anti-crawler controls. Aggregator URLs are used as clues; public source
pages and search results are preferred for detailed requirements.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import html
import json
import re
import time
import urllib.parse
from collections import Counter
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup
from openpyxl import Workbook

from collect_daily_tenders import clean_cell, now_shanghai, write_csv


WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DELIVERABLE = WORKSPACE_ROOT / "deliverables" / "latest"
DEFAULT_DASHBOARD = DEFAULT_DELIVERABLE / "process" / "market_project_dashboard.csv"
DEFAULT_SOURCE_ORIGINS = WORKSPACE_ROOT / "runs" / "master" / "source_origins" / "tender_origin_candidates.csv"
DEFAULT_TAXONOMY = WORKSPACE_ROOT / "config" / "deep_dive" / "smart_canteen_product_taxonomy.json"
DEFAULT_OUTPUT_ROOT = WORKSPACE_ROOT / "runs" / "deep_detail_mining"

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125 Safari/537.36"
BLOCKED_DOMAINS = {
    "qiye.qianlima.com",
    "www.yfbzb.com",
    "yfbzb.com",
    "m.yfbzb.com",
}

DETAIL_COLUMNS = [
    "market_record_id",
    "project_name",
    "buyer_name",
    "current_stage",
    "publish_date_latest",
    "amount_yuan",
    "matched_keywords",
    "smart_relevance_level",
    "smart_relevance_reason",
    "source_url",
    "best_detail_url",
    "evidence_url_count",
    "fetch_status",
    "detail_confidence",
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
    "all_evidence_urls",
    "trace_note",
]

SOURCE_COLUMNS = [
    "market_record_id",
    "project_name",
    "candidate_url",
    "domain",
    "source_type",
    "fetch_status",
    "relevance_score",
    "title",
    "text_length",
    "snippet",
]


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load_taxonomy(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", "", clean_cell(value)).lower()


def domain(url: str) -> str:
    return urllib.parse.urlparse(url).netloc.lower()


def is_public_candidate(url: str) -> bool:
    d = domain(url)
    if not d or d in BLOCKED_DOMAINS:
        return False
    path = urllib.parse.urlparse(url).path.lower()
    if any(path.endswith(ext) for ext in [".css", ".js", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".woff", ".woff2"]):
        return False
    return True


def decode_bing_url(href: str) -> str:
    if "bing.com/ck/" not in href or "u=" not in href:
        return href
    parsed = urllib.parse.urlparse(href)
    encoded = urllib.parse.parse_qs(parsed.query).get("u", [""])[0]
    if not encoded:
        return href
    if encoded.startswith("a1"):
        encoded = encoded[2:]
    try:
        import base64

        padding = "=" * (-len(encoded) % 4)
        decoded = base64.urlsafe_b64decode((encoded + padding).encode()).decode("utf-8", errors="ignore")
        return decoded if decoded.startswith("http") else href
    except Exception:
        return href


def safe_filename(value: str, max_len: int = 80) -> str:
    value = re.sub(r"[^\w\u4e00-\u9fff.-]+", "_", value).strip("_")
    return value[:max_len] or "detail"


def search_bing(query: str, limit: int, timeout: float) -> list[str]:
    if limit <= 0:
        return []
    url = "https://www.bing.com/search?q=" + urllib.parse.quote(query)
    try:
        response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        response.raise_for_status()
    except Exception:
        return []
    soup = BeautifulSoup(response.text, "html.parser")
    links: list[str] = []
    for a in soup.select("li.b_algo h2 a[href], h2 a[href], a[href]"):
        href = decode_bing_url(a.get("href", ""))
        if href.startswith("http") and is_public_candidate(href) and href not in links:
            links.append(href)
        if len(links) >= limit:
            break
    return links


def search_duckduckgo(query: str, limit: int, timeout: float) -> list[str]:
    if limit <= 0:
        return []
    url = "https://duckduckgo.com/html/?q=" + urllib.parse.quote(query)
    try:
        response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        response.raise_for_status()
    except Exception:
        return []
    soup = BeautifulSoup(response.text, "html.parser")
    links: list[str] = []
    for a in soup.select("a.result__a[href], a[href]"):
        href = a.get("href", "")
        if "uddg=" in href:
            parsed = urllib.parse.urlparse(href)
            qs = urllib.parse.parse_qs(parsed.query)
            href = qs.get("uddg", [href])[0]
        if href.startswith("http") and is_public_candidate(href) and href not in links:
            links.append(href)
        if len(links) >= limit:
            break
    return links


def fetch_page(url: str, timeout: float) -> dict[str, Any]:
    try:
        response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout, allow_redirects=True)
        status = response.status_code
        if status >= 400:
            return {"status": f"http_{status}", "url": url, "title": "", "text": ""}
        content_type = response.headers.get("content-type", "")
        if "pdf" in content_type.lower() or response.url.lower().endswith(".pdf"):
            return {"status": "pdf_not_parsed", "url": response.url, "title": "", "text": ""}
        response.encoding = response.apparent_encoding or response.encoding
        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.extract()
        title = clean_cell(soup.title.get_text(" ")) if soup.title else ""
        text = html.unescape(soup.get_text("\n"))
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        return {"status": "ok", "url": response.url, "title": title, "text": text[:250000]}
    except Exception as exc:
        return {"status": f"error:{type(exc).__name__}", "url": url, "title": "", "text": ""}


def project_tokens(project_name: str) -> list[str]:
    parts = re.split(r"[\s,，、（）()【】\\[\\]《》:：；;_-]+", project_name)
    return [part for part in parts if len(part) >= 4][:10]


def qianlima_public_urls(source_urls: str) -> list[str]:
    urls: list[str] = []
    for source_url in (source_urls or "").split("；"):
        match = re.search(r"infoDetail/(\d{6,})/", source_url)
        if not match:
            continue
        project_id = match.group(1)
        for url in [
            f"https://www.qianlima.com/bid-{project_id}.html",
            f"https://www.qianlima.com/zbcontent-{project_id}.html",
        ]:
            if url not in urls:
                urls.append(url)
    return urls


def relevance_score(row: dict[str, str], page: dict[str, Any]) -> int:
    text = normalize_text(page.get("title", "") + "\n" + page.get("text", "")[:20000])
    score = 0
    name = row.get("project_name", "")
    buyer = row.get("buyer_name", "")
    if normalize_text(name) and normalize_text(name) in text:
        score += 60
    for token in project_tokens(name):
        if normalize_text(token) in text:
            score += 8
    if buyer and normalize_text(buyer) in text:
        score += 20
    for word in ["招标", "采购", "中标", "成交", "合同", "采购需求", "技术参数", "智慧食堂", "食堂"]:
        if normalize_text(word) in text:
            score += 3
    return min(score, 100)


def lines_with_terms(text: str, terms: list[str], radius: int = 2, limit: int = 12) -> list[str]:
    lines = [clean_cell(line) for line in text.splitlines()]
    lines = [line for line in lines if line]
    hits: list[str] = []
    for idx, line in enumerate(lines):
        if any(term in line for term in terms):
            start = max(0, idx - radius)
            end = min(len(lines), idx + radius + 1)
            snippet = " / ".join(lines[start:end])
            if snippet not in hits:
                hits.append(snippet)
        if len(hits) >= limit:
            break
    return hits


def extract_category_hits(text: str, taxonomy: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for category in taxonomy["categories"]:
        terms = category["terms"]
        found = [term for term in terms if term and term in text]
        out[category["id"]] = "；".join(found)
    return out


def summarize_hits(snippets: list[str], max_chars: int = 700) -> str:
    value = " || ".join(snippets)
    return value[:max_chars]


def module_device_mentions(text: str, taxonomy: dict[str, Any]) -> tuple[str, str]:
    hits = extract_category_hits(text, taxonomy)
    software = []
    hardware = []
    for key in ["front_hall_software", "back_kitchen_software", "platform_integration", "ai_data_capability"]:
        software.extend([item for item in hits.get(key, "").split("；") if item])
    for key in ["front_hall_hardware", "back_kitchen_hardware"]:
        hardware.extend([item for item in hits.get(key, "").split("；") if item])
    return "；".join(dict.fromkeys(software)), "；".join(dict.fromkeys(hardware))


def smart_relevance(row: dict[str, str], extra_text: str = "") -> tuple[str, str]:
    """Classify whether a tender is truly smart-canteen related.

    The dashboard has broad keyword matches. This keeps generic "一卡通",
    "营养", and "智慧校园" rows from being promoted into the deep-dive set.
    """
    authoritative_surface = "\n".join(
        [
            row.get("project_name", ""),
            row.get("buyer_name", ""),
            extra_text[:5000],
        ]
    )
    tag_surface = "\n".join([row.get("keyword_tags", ""), row.get("demand_tags", ""), row.get("product_tags", "")])
    surface = authoritative_surface + "\n" + tag_surface
    compact = normalize_text(surface)
    authoritative_compact = normalize_text(authoritative_surface)
    tag_compact = normalize_text(tag_surface)
    false_positive_terms = [
        "智慧档案馆",
        "智慧牧场",
        "交通一卡通",
        "档案信息化",
        "小火车",
        "票务代理",
        "职工体检",
        "学生营养改善计划",
    ]
    food_terms = ["食堂", "餐厅", "餐饮", "配餐", "供餐", "厨房", "后厨", "食安", "明厨亮灶"]
    strong_terms = [
        "智慧食堂",
        "智慧餐厅",
        "智能食堂",
        "数字食堂",
        "食堂信息化",
        "食堂智慧化",
        "智慧后厨",
        "明厨亮灶",
        "食安智慧化",
        "食安监管",
        "食堂监管",
        "人脸消费",
        "刷脸消费",
        "食堂一卡通",
        "食堂管理平台",
        "智慧餐线",
        "智能结算台",
        "称重结算台",
        "视觉结算台",
    ]
    module_terms = [
        "订餐",
        "点餐",
        "消费机",
        "结算",
        "留样",
        "溯源",
        "进销存",
        "后厨",
        "食材验收",
        "监管平台",
        "电子餐牌",
        "菜品",
        "自助点餐",
        "人脸识别",
        "一卡通",
        "厨房显示",
        "温湿度",
        "农残",
        "消毒",
    ]
    false_hits = [term for term in false_positive_terms if normalize_text(term) in compact]
    food_hits = [term for term in food_terms if normalize_text(term) in compact]
    strong_hits = [term for term in strong_terms if normalize_text(term) in authoritative_compact]
    tag_strong_hits = [term for term in strong_terms if normalize_text(term) in tag_compact]
    module_hits = [term for term in module_terms if normalize_text(term) in compact]
    if false_hits and not food_hits:
        return "excluded", "疑似非食堂智慧化场景：" + "；".join(false_hits[:3])
    if strong_hits:
        return "strong", "命中强智慧食堂信号：" + "；".join(strong_hits[:5])
    if tag_strong_hits and food_hits and module_hits:
        return "medium", "采集关键词命中强信号，但标题/详情只证明餐饮场景：" + "；".join((food_hits + module_hits)[:8])
    if food_hits and len(module_hits) >= 2:
        return "medium", "食堂/餐饮场景 + 模块/设备信号：" + "；".join((food_hits + module_hits)[:8])
    if food_hits and module_hits:
        return "medium", "食堂/餐饮场景 + 单项模块/设备信号：" + "；".join((food_hits + module_hits)[:6])
    if food_hits:
        return "weak", "仅命中餐饮/食堂场景，未见明确智慧化模块：" + "；".join(food_hits[:5])
    if module_hits:
        return "weak", "仅命中泛模块/设备词，需人工复核：" + "；".join(module_hits[:5])
    return "excluded", "未命中智慧食堂或餐饮信息化信号"


def relevance_rank(level: str) -> int:
    return {"excluded": 0, "weak": 1, "medium": 2, "strong": 3}.get(level, 0)


def source_origin_map(path: Path) -> dict[str, list[str]]:
    rows = read_csv_rows(path)
    mapping: dict[str, list[str]] = {}
    for row in rows:
        keys = [row.get("aggregator_url", ""), row.get("project_name", "")]
        for key in keys:
            key = clean_cell(key)
            if not key:
                continue
            mapping.setdefault(key, [])
            url = clean_cell(row.get("origin_url", ""))
            if url and is_public_candidate(url) and url not in mapping[key]:
                mapping[key].append(url)
    return mapping


def candidate_urls(row: dict[str, str], origins: dict[str, list[str]], search_results: int, timeout: float) -> list[tuple[str, str]]:
    candidates: list[tuple[str, str]] = []
    for key in [row.get("source_url", ""), row.get("project_name", "")]:
        for url in origins.get(clean_cell(key), []):
            if (url, "origin_trace") not in candidates:
                candidates.append((url, "origin_trace"))
    for url in (row.get("source_urls") or row.get("source_url") or "").split("；"):
        url = clean_cell(url)
        if url and is_public_candidate(url):
            candidates.append((url, "dashboard_source_url"))
    query_bits = [row.get("project_name", ""), row.get("buyer_name", ""), "采购需求 技术参数"]
    query = " ".join(bit for bit in query_bits if bit)
    links: list[str] = []
    if query.strip():
        links.extend(search_bing(query, search_results, timeout))
        if len(links) < search_results:
            links.extend(search_duckduckgo(query, search_results, timeout))
    for link in links:
        pair = (link, "web_search")
        if pair not in candidates:
            candidates.append(pair)
    for url in qianlima_public_urls(row.get("source_urls") or row.get("source_url") or ""):
        pair = (url, "qianlima_public_detail")
        if pair not in candidates:
            candidates.append(pair)
    seen = set()
    uniq = []
    for url, source_type in candidates:
        if url in seen:
            continue
        seen.add(url)
        uniq.append((url, source_type))
    return uniq


def mine_row(row: dict[str, str], origins: dict[str, list[str]], taxonomy: dict[str, Any], args: argparse.Namespace) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    initial_relevance_level, initial_relevance_reason = smart_relevance(row)
    urls = candidate_urls(row, origins, args.search_results, args.timeout)
    source_rows: list[dict[str, Any]] = []
    best_page: dict[str, Any] | None = None
    best_score = -1
    fetched = 0
    for url, source_type in urls[: args.max_fetch_per_project]:
        page = fetch_page(url, args.timeout)
        score = relevance_score(row, page) if page["status"] == "ok" else 0
        fetched += 1
        source_rows.append(
            {
                "market_record_id": row.get("market_record_id", ""),
                "project_name": row.get("project_name", ""),
                "candidate_url": page.get("url", url),
                "domain": domain(page.get("url", url)),
                "source_type": source_type,
                "fetch_status": page["status"],
                "relevance_score": score,
                "title": page.get("title", ""),
                "text_length": len(page.get("text", "")),
                "snippet": clean_cell(page.get("text", "")[:500]),
            }
        )
        if score > best_score and page.get("text"):
            best_page = page
            best_score = score
        if args.sleep:
            time.sleep(args.sleep)
    text = best_page.get("text", "") if best_page and best_score >= args.min_extract_score else ""
    requirement_terms = taxonomy.get("section_headings", []) + ["采购需求", "功能要求", "服务要求", "建设内容", "采购内容"]
    parameter_terms = next((c["terms"] for c in taxonomy["categories"] if c["id"] == "parameter_terms"), [])
    req_snips = lines_with_terms(text, requirement_terms, limit=10) if text else []
    param_snips = lines_with_terms(text, parameter_terms, limit=10) if text else []
    evidence_text = "\n".join(req_snips + param_snips)
    evidence_relevance_level, evidence_relevance_reason = smart_relevance(row, evidence_text)
    smart_relevance_level = evidence_relevance_level if relevance_rank(evidence_relevance_level) >= relevance_rank(initial_relevance_level) else initial_relevance_level
    smart_relevance_reason = evidence_relevance_reason if smart_relevance_level == evidence_relevance_level else initial_relevance_reason
    category_hits = extract_category_hits(evidence_text, taxonomy) if evidence_text else {c["id"]: "" for c in taxonomy["categories"]}
    software_mentions, hardware_mentions = module_device_mentions(evidence_text, taxonomy)
    status = "detail_found" if best_page and best_score >= args.min_extract_score else "weak_or_no_public_detail"
    confidence = "high" if best_score >= 75 else "medium" if best_score >= args.min_extract_score else "low"
    detail = {
        "market_record_id": row.get("market_record_id", ""),
        "project_name": row.get("project_name", ""),
        "buyer_name": row.get("buyer_name", ""),
        "current_stage": row.get("current_stage", ""),
        "publish_date_latest": row.get("publish_date_latest", ""),
        "amount_yuan": row.get("amount_yuan", ""),
        "matched_keywords": row.get("keyword_tags", ""),
        "smart_relevance_level": smart_relevance_level,
        "smart_relevance_reason": smart_relevance_reason,
        "source_url": row.get("source_urls", ""),
        "best_detail_url": best_page.get("url", "") if best_page else "",
        "evidence_url_count": len(urls),
        "fetch_status": status,
        "detail_confidence": confidence,
        "requirements_summary": summarize_hits(req_snips),
        "parameter_summary": summarize_hits(param_snips),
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
        "evidence_snippets": summarize_hits(req_snips + param_snips, max_chars=1200),
        "all_evidence_urls": "；".join(url for url, _ in urls),
        "trace_note": "公开详情页命中后抽取；若为低置信度，需要人工打开源 URL/公告附件复核。",
    }
    return detail, source_rows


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
    parser = argparse.ArgumentParser(description="Deep-mine smart-canteen tender details from public pages.")
    parser.add_argument("--dashboard", default=str(DEFAULT_DASHBOARD))
    parser.add_argument("--source-origins", default=str(DEFAULT_SOURCE_ORIGINS))
    parser.add_argument("--taxonomy", default=str(DEFAULT_TAXONOMY))
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT))
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--only-smart", action="store_true", help="Prioritize rows with explicit smart-canteen/software keywords.")
    parser.add_argument(
        "--min-smart-relevance",
        choices=["all", "weak", "medium", "strong"],
        default="all",
        help="Filter rows by smart-canteen relevance before fetching public detail pages.",
    )
    parser.add_argument("--strong-smart-only", action="store_true", help="Shortcut for --min-smart-relevance strong.")
    parser.add_argument("--search-results", type=int, default=4)
    parser.add_argument("--max-fetch-per-project", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=10)
    parser.add_argument("--sleep", type=float, default=0.2)
    parser.add_argument("--min-extract-score", type=int, default=40)
    args = parser.parse_args()

    rows = read_csv_rows(Path(args.dashboard))
    if args.only_smart:
        needles = ["智慧食堂", "智慧餐厅", "食堂信息化", "数字食堂", "明厨亮灶", "智慧后厨", "刷脸", "消费机", "一卡通", "食安", "留样", "溯源", "进销存", "营养"]
        rows = [row for row in rows if any(needle in (row.get("project_name", "") + row.get("keyword_tags", "") + row.get("product_tags", "")) for needle in needles)]
    min_relevance = "strong" if args.strong_smart_only else args.min_smart_relevance
    if min_relevance != "all":
        min_rank = relevance_rank(min_relevance)
        rows = [row for row in rows if relevance_rank(smart_relevance(row)[0]) >= min_rank]
    if args.limit:
        rows = rows[: args.limit]

    taxonomy = load_taxonomy(Path(args.taxonomy))
    origins = source_origin_map(Path(args.source_origins))
    run_id = now_shanghai().strftime("%Y%m%d-%H%M%S")
    out_root = Path(args.output_root) / run_id
    out_root.mkdir(parents=True, exist_ok=True)

    detail_rows: list[dict[str, Any]] = []
    source_rows: list[dict[str, Any]] = []
    for idx, row in enumerate(rows, start=1):
        detail, sources = mine_row(row, origins, taxonomy, args)
        detail_rows.append(detail)
        source_rows.extend(sources)
        print(json.dumps({"idx": idx, "project": row.get("project_name", ""), "status": detail["fetch_status"], "confidence": detail["detail_confidence"]}, ensure_ascii=False))

    detail_csv = out_root / "tender_detail_deep_mining.csv"
    source_csv = out_root / "tender_detail_source_candidates.csv"
    workbook = out_root / "smart_canteen_tender_detail_deep_mining.xlsx"
    manifest_path = out_root / "manifest.json"
    write_csv(detail_csv, detail_rows, DETAIL_COLUMNS)
    write_csv(source_csv, source_rows, SOURCE_COLUMNS)
    write_xlsx(
        workbook,
        {
            "逐标深挖": (DETAIL_COLUMNS, detail_rows),
            "证据URL候选": (SOURCE_COLUMNS, source_rows),
        },
    )
    manifest = {
        "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
        "dashboard": str(Path(args.dashboard)),
        "taxonomy": str(Path(args.taxonomy)),
        "row_count": len(detail_rows),
        "source_candidate_count": len(source_rows),
        "detail_found_count": sum(1 for row in detail_rows if row["fetch_status"] == "detail_found"),
        "medium_or_high_confidence_count": sum(1 for row in detail_rows if row["detail_confidence"] in {"medium", "high"}),
        "outputs": {
            "detail_csv": str(detail_csv),
            "source_candidates_csv": str(source_csv),
            "workbook": str(workbook),
        },
        "caveat": "Public detail mining only. Low-confidence rows need manual source-page or attachment review; no login/CAPTCHA/paywall bypass is attempted.",
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
