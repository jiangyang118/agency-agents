#!/usr/bin/env python3
"""Collect daily smart-canteen tender signals and export an Excel workbook.

This script intentionally uses only the Python standard library so the daily
automation can run in a clean Codex workspace without preinstalled packages.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

try:
    from zoneinfo import ZoneInfo
except Exception:  # pragma: no cover - Python < 3.9 fallback
    ZoneInfo = None


REPO_ROOT = Path(__file__).resolve().parents[4]
WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE_CONFIG = WORKSPACE_ROOT / "config" / "sources.json"
DEFAULT_KEYWORD_CONFIG = WORKSPACE_ROOT / "config" / "keywords.json"
DEFAULT_COMPETITOR_CONFIG = WORKSPACE_ROOT / "config" / "competitor-companies.json"
DEFAULT_SEED_URLS = WORKSPACE_ROOT / "config" / "seed-urls.json"
DEFAULT_OUTPUT_ROOT = WORKSPACE_ROOT / "runs" / "smart" / "tender_daily"
DEFAULT_RANGE_OUTPUT_ROOT = WORKSPACE_ROOT / "runs" / "smart" / "cutting_daily" / "range"
DEFAULT_RAW_ROOT = WORKSPACE_ROOT / "raw" / "daily"
LEGACY_DAILY_OUTPUT_ROOT = WORKSPACE_ROOT / "runs" / "daily"
LEGACY_MASTER_OUTPUT_ROOT = WORKSPACE_ROOT / "runs" / "master"
CUTTING_DAILY_DIRNAME = "cutting_daily"
DAILY_RECORDS_FILENAME = "smart_canteen_tender_daily_records.csv"
DAILY_YIFANGBAO_FILENAME = "smart_canteen_tender_daily_yifangbao_fields.csv"
DAILY_WORKBOOK_FILENAME = "smart_canteen_tender_daily.xlsx"
DAILY_RUN_LOG_FILENAME = "smart_canteen_tender_daily_run_log.json"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
)

MASTER_COLUMNS = [
    "project_id",
    "week",
    "target_date",
    "stage",
    "project_name",
    "project_no",
    "buyer_name",
    "buyer_type",
    "buyer_region",
    "agency_name",
    "winner_name",
    "candidate_names",
    "publish_date",
    "bid_deadline",
    "open_date",
    "award_date",
    "budget_amount",
    "award_amount",
    "funding_source",
    "customer_need_domains",
    "procurement_object_summary",
    "software_requirement_summary",
    "scoring_summary",
    "key_parameters",
    "compliance_risk_summary",
    "our_gap_summary",
    "competitor_flags",
    "company_enrichment_status",
    "relevance_score",
    "opportunity_type",
    "deep_dive_status",
    "next_sales_action",
    "source_platform",
    "source_id",
    "source_category",
    "source_url",
    "evidence_path",
    "query_group",
    "matched_keywords",
    "source_count",
    "collected_at",
    "review_status",
    "detail_fetch_status",
    "notes",
]

YIFANGBAO_EXPORT_COLUMNS = [
    "关键词",
    "项目名称",
    "信息发布时间",
    "项目编号",
    "发布省份",
    "发布市级",
    "发布区级",
    "中标阶段",
    "中标金额（元）",
    "招标单位名称",
    "招标单位联系人",
    "招标单位联系人电话",
    "中标单位名称",
    "中标单位联系人",
    "中标单位联系人电话",
    "合同开始时间",
    "合同结束时间",
    "合同工期",
    "官网查看地址",
    "正文摘要",
    "公告内容",
    "包含附件",
    "html内容",
]


@dataclass
class SearchHit:
    title: str
    url: str
    snippet: str


class AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: list[dict[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            attrs_dict = {k.lower(): v or "" for k, v in attrs}
            self._href = attrs_dict.get("href", "")
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            text = normalize_space(" ".join(self._text))
            if self._href and text:
                self.anchors.append({"href": self._href, "text": text})
            self._href = None
            self._text = []


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self.skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self.skip = False
        elif tag.lower() in {"p", "div", "li", "tr", "br", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def strip_tags(value: str) -> str:
    value = re.sub(r"<script\b.*?</script>", " ", value, flags=re.I | re.S)
    value = re.sub(r"<style\b.*?</style>", " ", value, flags=re.I | re.S)
    value = re.sub(r"<[^>]+>", " ", value)
    return normalize_space(html.unescape(value))


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_json_if_exists(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return load_json(path)


def now_shanghai() -> dt.datetime:
    if ZoneInfo:
        return dt.datetime.now(ZoneInfo("Asia/Shanghai"))
    return dt.datetime.now()


def parse_date(value: str | None) -> dt.date:
    if value:
        return dt.date.fromisoformat(value)
    return (now_shanghai() - dt.timedelta(days=1)).date()


def date_query_variants(target_date: dt.date) -> list[str]:
    return [
        target_date.isoformat(),
        target_date.strftime("%Y/%m/%d"),
        target_date.strftime("%Y.%m.%d"),
        f"{target_date.year}年{target_date.month}月{target_date.day}日",
        f"{target_date.year}年{target_date.month:02d}月{target_date.day:02d}日",
    ]


def date_match_variants(target_date: dt.date) -> list[str]:
    values = date_query_variants(target_date)
    values.extend(
        [
            target_date.strftime("%m-%d"),
            f"{target_date.month}-{target_date.day}",
            target_date.strftime("%m/%d"),
            f"{target_date.month}/{target_date.day}",
            target_date.strftime("%m.%d"),
            f"{target_date.month}.{target_date.day}",
        ]
    )
    return values


def date_span(start_date: dt.date, end_date: dt.date) -> list[dt.date]:
    if start_date > end_date:
        raise ValueError(f"start_date must be <= end_date: {start_date} > {end_date}")
    days = (end_date - start_date).days
    return [start_date + dt.timedelta(days=offset) for offset in range(days + 1)]


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def normalize_url(url: str, base: str = "") -> str:
    url = html.unescape(url or "").strip()
    if not url:
        return ""
    if url.startswith("/"):
        url = urllib.parse.urljoin(base, url)
    parsed = urllib.parse.urlparse(url)
    if parsed.netloc.endswith("bing.com") and parsed.path.startswith("/ck/"):
        qs = urllib.parse.parse_qs(parsed.query)
        raw = qs.get("u", [""])[0]
        if raw.startswith("a1"):
            payload = raw[2:]
            payload += "=" * (-len(payload) % 4)
            try:
                decoded = urllib.parse.unquote(
                    __import__("base64").urlsafe_b64decode(payload.encode()).decode("utf-8", "ignore")
                )
                if decoded.startswith("http"):
                    return decoded
            except Exception:
                pass
    return url


def same_domain_or_subdomain(url: str, domain: str) -> bool:
    if not url or not domain:
        return False
    host = urllib.parse.urlparse(url).netloc.lower().split(":")[0]
    domain = domain.lower()
    return host == domain or host.endswith("." + domain) or domain in host


def source_allows_url(url: str, source: dict[str, Any]) -> bool:
    if not same_domain_or_subdomain(url, source.get("domain", "")):
        return False
    home_path = urllib.parse.urlparse(source.get("home_url", "")).path
    if not home_path or home_path == "/":
        return True
    path = urllib.parse.urlparse(url).path
    return path == home_path.rstrip("/") or path.startswith(home_path)


def find_source_for_url(url: str, sources: list[dict[str, Any]]) -> dict[str, Any]:
    for source in sources:
        if same_domain_or_subdomain(url, source.get("domain", "")):
            return source
    host = urllib.parse.urlparse(url).netloc.lower().split(":")[0]
    return {
        "id": f"discovered_{safe_filename(host)}",
        "name": host,
        "category": "discovered_web_search",
        "province": "待判定",
        "domain": host,
        "home_url": f"https://{host}/",
        "access_level": "public_web",
        "notes": "Discovered by broad web search; add to config/sources.json after manual verification if useful.",
    }


def is_noise_hit(hit: SearchHit) -> bool:
    parsed = urllib.parse.urlparse(hit.url)
    host = parsed.netloc.lower()
    path = parsed.path.strip("/").lower()
    title = normalize_space(hit.title)
    tender_terms = ["招标", "采购", "中标", "成交", "磋商", "谈判", "询价", "采购意向", "公告", "公示"]
    if any(noise in host for noise in ["baike.baidu.com", "zhihuishu.com", "smartedu.cn", "icve.com.cn"]):
        return True
    if path in {"", "index.php", "index.html", "index.htm"} and not any(term in title for term in tender_terms):
        return True
    listing_patterns = ["/gjxx/", "/zbzt/", "shebeizb-shitang", "hangyezb-shitang", "index_0_0.html"]
    if any(pattern in "/" + path for pattern in listing_patterns):
        return True
    return False


def http_get(url: str, timeout: int = 12) -> tuple[str, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        content_type = resp.headers.get("Content-Type", "")
        raw = resp.read()
    charset = "utf-8"
    m = re.search(r"charset=([\w-]+)", content_type, re.I)
    if m:
        charset = m.group(1)
    for candidate in [charset, "utf-8", "gb18030"]:
        try:
            return raw.decode(candidate, "replace"), content_type
        except Exception:
            continue
    return raw.decode("utf-8", "replace"), content_type


def build_search_query(source: dict[str, Any], group: dict[str, Any], target_date: dt.date, stage_terms: list[str]) -> str:
    domain = source["domain"]
    keyword_clause = " OR ".join(f'"{kw}"' for kw in group.get("keywords", []))
    stage_keep = ["招标", "采购", "中标", "成交", "合同公告", "更正"]
    stage_clause = " OR ".join(f'"{term}"' for term in stage_terms if term in stage_keep)
    date_clause = " OR ".join(f'"{value}"' for value in date_query_variants(target_date))
    return f"site:{domain} ({keyword_clause}) ({stage_clause}) ({date_clause})"


def month_windows(start_date: dt.date, end_date: dt.date) -> list[tuple[dt.date, dt.date]]:
    windows: list[tuple[dt.date, dt.date]] = []
    cursor = start_date.replace(day=1)
    while cursor <= end_date:
        if cursor.month == 12:
            next_month = dt.date(cursor.year + 1, 1, 1)
        else:
            next_month = dt.date(cursor.year, cursor.month + 1, 1)
        window_start = max(start_date, cursor)
        window_end = min(end_date, next_month - dt.timedelta(days=1))
        windows.append((window_start, window_end))
        cursor = next_month
    return windows


def build_range_search_query(
    source: dict[str, Any],
    group: dict[str, Any],
    window_start: dt.date,
    stage_terms: list[str],
) -> str:
    domain = source["domain"]
    keyword_clause = " OR ".join(f'"{kw}"' for kw in group.get("keywords", []))
    stage_keep = ["招标", "采购", "中标", "成交", "合同公告", "更正"]
    stage_clause = " OR ".join(f'"{term}"' for term in stage_terms if term in stage_keep)
    zh_month = f"{window_start.year}年{window_start.month}月"
    zh_month_padded = f"{window_start.year}年{window_start.month:02d}月"
    iso_month = f"{window_start.year}-{window_start.month:02d}"
    return f"site:{domain} ({keyword_clause}) ({stage_clause}) ({iso_month} OR {zh_month} OR {zh_month_padded})"


def build_broad_range_search_query(group: dict[str, Any], window_start: dt.date, stage_term: str) -> str:
    keywords = group.get("keywords", [])
    keyword = keywords[0] if keywords else "智慧食堂"
    zh_month = f"{window_start.year}年{window_start.month}月"
    return f"{keyword} {stage_term} {zh_month}"


def build_broad_daily_search_query(group: dict[str, Any], target_date: dt.date, stage_term: str) -> str:
    keywords = group.get("keywords", [])
    keyword = keywords[0] if keywords else "智慧食堂"
    zh_date = f"{target_date.year}年{target_date.month}月{target_date.day}日"
    return f"{keyword} {stage_term} ({target_date.isoformat()} OR {zh_date})"


def group_terms(group: dict[str, Any], keywords: dict[str, Any]) -> list[str]:
    terms: list[str] = []
    terms.extend(group.get("keywords", []))
    terms.extend(keywords.get("positive_terms", []))
    return [normalize_space(term) for term in dict.fromkeys(terms) if normalize_space(term)]


def has_any_term(text: str, terms: list[str]) -> bool:
    return any(term and term in text for term in terms)


def discover_home_hits(
    source: dict[str, Any],
    group: dict[str, Any],
    html_text: str,
    target_date: dt.date,
    keywords: dict[str, Any],
    max_hits: int,
    base_url: str | None = None,
) -> list[SearchHit]:
    terms = group_terms(group, keywords)
    date_terms = date_match_variants(target_date)
    hits: list[SearchHit] = []
    seen: set[str] = set()
    base_url = base_url or source.get("home_url", "")
    for match in re.finditer(r"<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", html_text, re.I | re.S):
        href = html.unescape(match.group(1))
        url = normalize_url(urllib.parse.urljoin(base_url, href), base_url)
        if not source_allows_url(url, source) or is_noise_hit(SearchHit("", url, "")):
            continue
        start = max(0, match.start() - 600)
        end = min(len(html_text), match.end() + 600)
        snippet = strip_tags(html_text[start:end])
        title = strip_tags(match.group(2)) or snippet[:120] or url
        combined = f"{title} {snippet} {url}"
        if not has_any_term(combined, terms):
            continue
        if not has_any_term(combined, date_terms):
            continue
        key = canonical_url(url)
        if key in seen:
            continue
        seen.add(key)
        hits.append(SearchHit(title=title, url=url, snippet=snippet[:500]))
        if len(hits) >= max_hits:
            break
    return hits


def search_bing(query: str, timeout: int) -> tuple[list[SearchHit], str]:
    url = "https://www.bing.com/search?" + urllib.parse.urlencode({"q": query, "count": "10", "setlang": "zh-CN"})
    html_text, _ = http_get(url, timeout=timeout)
    parser = AnchorParser()
    parser.feed(html_text)
    hits: list[SearchHit] = []
    seen: set[str] = set()
    for anchor in parser.anchors:
        hit_url = normalize_url(anchor["href"], "https://www.bing.com")
        if not hit_url.startswith("http"):
            continue
        host = urllib.parse.urlparse(hit_url).netloc.lower()
        if "bing.com" in host or "microsoft.com" in host:
            continue
        key = canonical_url(hit_url)
        if key in seen:
            continue
        seen.add(key)
        hits.append(SearchHit(title=anchor["text"], url=hit_url, snippet=""))
    return hits, url


def search_360(query: str, timeout: int) -> tuple[list[SearchHit], str]:
    url = "https://www.so.com/s?" + urllib.parse.urlencode({"q": query})
    html_text, _ = http_get(url, timeout=timeout)
    hits: list[SearchHit] = []
    seen: set[str] = set()
    blocks = re.split(r'<li[^>]+class="[^"]*\bres-list\b[^"]*"[^>]*>', html_text)
    for block in blocks[1:]:
        block = block.split("</li>", 1)[0]
        url_match = re.search(r'data-mdurl="([^"]+)"', block)
        raw_url = html.unescape(url_match.group(1)) if url_match else ""
        if not raw_url:
            href_match = re.search(r'<a[^>]+href="([^"]+)"', block)
            raw_url = html.unescape(href_match.group(1)) if href_match else ""
        hit_url = normalize_url(raw_url, "https://www.so.com")
        host = urllib.parse.urlparse(hit_url).netloc.lower()
        if not hit_url.startswith("http") or any(noise in host for noise in ["so.com", "360kan.com", "bing.com"]):
            continue
        title_match = re.search(r'<h3[^>]*class="[^"]*\bres-title\b[^"]*"[^>]*>.*?<a[^>]*>(.*?)</a>', block, re.S)
        title = strip_tags(title_match.group(1)) if title_match else hit_url
        snippet_match = re.search(r'<p[^>]*class="[^"]*\bres-desc\b[^"]*"[^>]*>(.*?)</p>', block, re.S)
        snippet = strip_tags(snippet_match.group(1)) if snippet_match else ""
        key = canonical_url(hit_url)
        if key in seen:
            continue
        seen.add(key)
        hits.append(SearchHit(title=title, url=hit_url, snippet=snippet))
    return hits, url


def search_web(query: str, timeout: int) -> tuple[list[SearchHit], str]:
    errors: list[str] = []
    combined: list[SearchHit] = []
    seen: set[str] = set()
    search_urls: list[str] = []
    for engine in (search_360, search_bing):
        try:
            hits, search_url = engine(query, timeout)
            search_urls.append(search_url)
        except Exception as exc:
            errors.append(f"{engine.__name__}:{type(exc).__name__}:{exc}")
            continue
        for hit in hits:
            key = canonical_url(hit.url)
            if key in seen:
                continue
            seen.add(key)
            combined.append(hit)
    if not combined and errors:
        raise RuntimeError("; ".join(errors))
    return combined, " | ".join(search_urls)


def canonical_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    query = urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
    query = [(k, v) for k, v in query if not k.lower().startswith(("utm_", "spm", "from"))]
    return urllib.parse.urlunparse(
        (parsed.scheme, parsed.netloc.lower(), parsed.path.rstrip("/"), "", urllib.parse.urlencode(query), "")
    )


def html_to_text(html_text: str) -> str:
    parser = TextExtractor()
    parser.feed(html_text)
    text = "\n".join(parser.parts)
    text = html.unescape(text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def find_first(patterns: list[str], text: str) -> str:
    for pattern in patterns:
        m = re.search(pattern, text, re.S)
        if m:
            return normalize_space(m.group(1))
    return ""


def guess_stage(text: str) -> str:
    stages = [
        ("合同公告", "合同公告"),
        ("采购意向", "采购意向"),
        ("成交", "成交"),
        ("中标", "中标"),
        ("候选", "候选"),
        ("废标", "废标"),
        ("更正", "更正"),
        ("竞争性磋商", "招标"),
        ("竞争性谈判", "招标"),
        ("询价", "招标"),
        ("招标", "招标"),
        ("采购", "招标"),
    ]
    for term, stage in stages:
        if term in text:
            return stage
    return "待判定"


def guess_date(text: str, target_date: dt.date | None) -> tuple[str, str]:
    if target_date:
        target_patterns = [
            *date_match_variants(target_date),
        ]
        for pattern in target_patterns:
            if pattern in text:
                return target_date.isoformat(), "target_date_found"
    m = re.search(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})日?", text)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat(), "other_date_found"
        except ValueError:
            return "", "invalid_date"
    return "", "date_not_found"


def extract_amount(text: str, labels: list[str]) -> str:
    label_pattern = "|".join(re.escape(label) for label in labels)
    patterns = [
        rf"(?:{label_pattern})[：:\s]*([0-9,.]+)\s*(万元|元)",
        rf"([0-9,.]+)\s*(万元|元)[^\n。；;]{{0,20}}(?:{label_pattern})",
    ]
    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            return normalize_space("".join(m.groups()))
    return ""


def compute_relevance(text: str, keywords: dict[str, Any]) -> tuple[int, list[str]]:
    matched: list[str] = []
    score = 0
    for term in keywords.get("positive_terms", []):
        if term and term in text:
            matched.append(term)
            score += 12
    for term in keywords.get("weak_positive_terms", []):
        if term and term in text:
            matched.append(term)
            score += 4
    for term in keywords.get("high_value_terms", []):
        if term and term in text:
            score += 3
    for term in keywords.get("negative_terms", []):
        if term and term in text:
            score -= 10
    return max(0, min(score, 100)), sorted(set(matched))


def competitor_terms(company: dict[str, Any]) -> list[str]:
    terms = [company.get("company_name", "")]
    terms.extend(company.get("aliases", []))
    return [normalize_space(str(term)) for term in terms if len(normalize_space(str(term))) >= 2]


def match_competitors(text: str, competitor_cfg: dict[str, Any]) -> list[str]:
    matches: list[str] = []
    for company in competitor_cfg.get("companies", []):
        if not company.get("enabled", True):
            continue
        if any(term and term in text for term in competitor_terms(company)):
            label = company.get("company_name") or company.get("company_id") or ""
            if label:
                matches.append(label)
    for category in competitor_cfg.get("watch_categories", []):
        if any(term and term in text for term in category.get("aliases", [])):
            label = category.get("name") or category.get("category_id") or ""
            if label:
                matches.append(label)
    return sorted(set(matches))


def opportunity_type(score: int, budget: str, award: str) -> str:
    amount_text = budget or award
    amount = 0.0
    m = re.search(r"([0-9,.]+)", amount_text.replace(",", ""))
    if m:
        try:
            amount = float(m.group(1))
            if "元" in amount_text and "万元" not in amount_text:
                amount = amount / 10000
        except ValueError:
            amount = 0.0
    if score < 40:
        return "noise"
    if amount >= 1000:
        return "large_project"
    if amount >= 100:
        return "medium_project"
    if amount > 0 and amount < 1:
        return "light_service_or_accessory"
    return "standard_project"


def next_action(stage: str, score: int) -> str:
    if score < 40:
        return "暂不跟进，仅保留为噪声样本"
    if stage in {"采购意向", "招标"}:
        return "销售/方案经理核验客户背景，判断是否进入投标准备"
    if stage in {"中标", "成交", "合同公告"}:
        return "竞品/伙伴池更新，补中标公司联系人和项目复盘"
    if stage == "候选":
        return "跟踪候选公示和报价，补价格-to-win 标杆"
    return "人工复核阶段和相关性"


def safe_filename(value: str) -> str:
    value = re.sub(r"[^0-9A-Za-z_.-]+", "_", value)
    return value.strip("_")[:80] or "item"


def save_raw_html(raw_root: Path, target_date: dt.date, source_id: str, url: str, html_text: str) -> Path:
    digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
    folder = raw_root / target_date.isoformat() / safe_filename(source_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{digest}.html"
    path.write_text(html_text, encoding="utf-8")
    return path


def build_record(
    source: dict[str, Any],
    group: dict[str, Any],
    hit: SearchHit,
    detail_text: str,
    evidence_path: Path | None,
    detail_status: str,
    keywords: dict[str, Any],
    competitors: dict[str, Any],
    target_date: dt.date | None,
    range_start: dt.date | None = None,
    range_end: dt.date | None = None,
) -> dict[str, Any] | None:
    title = normalize_space(hit.title)
    combined = "\n".join([title, hit.snippet, detail_text[:12000]])
    publish_date, date_status = guess_date(combined, target_date)
    record_date = target_date
    if publish_date:
        try:
            parsed_publish_date = dt.date.fromisoformat(publish_date)
        except ValueError:
            parsed_publish_date = None
        if range_start and range_end and parsed_publish_date:
            if not (range_start <= parsed_publish_date <= range_end):
                return None
            record_date = parsed_publish_date
        elif target_date and publish_date != target_date.isoformat():
            return None
    elif range_start and range_end:
        return None
    elif target_date and not publish_date:
        return None
    if record_date is None:
        return None
    stage = guess_stage(combined)
    relevance, matched = compute_relevance(combined, keywords)
    competitor_flags = match_competitors(combined, competitors)
    if relevance < 20 and not matched:
        return None
    budget = extract_amount(combined, ["预算金额", "采购预算", "最高限价", "预算"])
    award = extract_amount(combined, ["中标金额", "成交金额", "中标价", "成交价"])
    project_name = find_first(
        [
            r"项目名称[：:\s]*([^\n。；;]{3,120})",
            r"采购项目名称[：:\s]*([^\n。；;]{3,120})",
        ],
        combined,
    )
    if not project_name:
        project_name = title[:120]
    project_no = find_first([r"项目编号[：:\s]*([A-Za-z0-9_\-./（）()]+)"], combined)
    buyer = find_first(
        [
            r"采购人(?:名称)?[：:\s]*([^\n。；;]{2,80})",
            r"招标人(?:名称)?[：:\s]*([^\n。；;]{2,80})",
            r"采购单位[：:\s]*([^\n。；;]{2,80})",
        ],
        combined,
    )
    winner = find_first(
        [
            r"中标(?:成交)?供应商(?:名称)?[：:\s]*([^\n。；;]{2,100})",
            r"成交供应商(?:名称)?[：:\s]*([^\n。；;]{2,100})",
            r"中标人[：:\s]*([^\n。；;]{2,100})",
        ],
        combined,
    )
    agency = find_first([r"代理机构(?:名称)?[：:\s]*([^\n。；;]{2,80})"], combined)
    digest = hashlib.sha1(canonical_url(hit.url).encode("utf-8")).hexdigest()[:10]
    iso_week = record_date.isocalendar()
    review_status = "unreviewed"
    notes = date_status
    access_level = source.get("access_level", "public_web")
    if date_status != "target_date_found" or relevance < 70 or access_level != "public_web":
        review_status = "needs_manual_check"
    return {
        "project_id": f"tender-{record_date.strftime('%Y%m%d')}-{digest}",
        "week": f"{iso_week.year}-W{iso_week.week:02d}",
        "target_date": record_date.isoformat(),
        "stage": stage,
        "project_name": project_name,
        "project_no": project_no,
        "buyer_name": buyer,
        "buyer_type": "",
        "buyer_region": source.get("province", ""),
        "agency_name": agency,
        "winner_name": winner,
        "candidate_names": "",
        "publish_date": publish_date,
        "bid_deadline": "",
        "open_date": "",
        "award_date": publish_date if stage in {"中标", "成交", "合同公告"} else "",
        "budget_amount": budget,
        "award_amount": award,
        "funding_source": "",
        "customer_need_domains": "；".join(matched[:5]),
        "procurement_object_summary": extract_summary(combined, ["采购内容", "采购需求", "项目概况", "建设内容"]),
        "software_requirement_summary": extract_summary(combined, ["系统", "平台", "软件", "接口", "数据"]),
        "scoring_summary": extract_summary(combined, ["评分", "评审", "分值", "资格"]),
        "key_parameters": "；".join(matched),
        "compliance_risk_summary": "",
        "our_gap_summary": "",
        "competitor_flags": "；".join(competitor_flags),
        "company_enrichment_status": "not_started" if winner else "",
        "relevance_score": relevance,
        "opportunity_type": opportunity_type(relevance, budget, award),
        "deep_dive_status": "needs_manual_check" if review_status == "needs_manual_check" else "not_started",
        "next_sales_action": next_action(stage, relevance),
        "source_platform": source.get("name", ""),
        "source_id": source.get("id", ""),
        "source_category": source.get("category", ""),
        "source_url": canonical_url(hit.url),
        "evidence_path": str(evidence_path.relative_to(REPO_ROOT)) if evidence_path else "",
        "query_group": group.get("id", ""),
        "matched_keywords": "；".join(matched),
        "source_count": 1,
        "collected_at": now_shanghai().replace(microsecond=0).isoformat(),
        "review_status": review_status,
        "detail_fetch_status": detail_status,
        "notes": notes if access_level == "public_web" else f"{notes}; access_level={access_level}",
    }


DISCARDED_HIT_COLUMNS = [
    "source_id",
    "source_name",
    "query_group",
    "title",
    "url",
    "reject_reason",
    "publish_date",
    "date_status",
    "relevance_score",
    "matched_keywords",
    "stage",
    "detail_fetch_status",
    "snippet",
]

CUMULATIVE_EXTRA_COLUMNS = [
    "first_seen_date",
    "latest_seen_date",
    "seen_count",
    "seen_dates",
    "record_key",
]

DAILY_OBSERVATION_COLUMNS = ["run_date", "record_key"] + MASTER_COLUMNS

HISTORICAL_IMPORT_DIRNAME = "history"
HISTORICAL_RECORDS_FILENAME = "historical_tender_records.csv"
HISTORICAL_ORIGINAL_FILENAME = "historical_tender_original.csv"
ENRICHMENT_IMPORT_DIRNAME = "enrichment"


def cumulative_output_dir(output_root: Path) -> Path:
    """Stable cumulative output root beside the flat tender-daily ledger."""
    return output_root.parent / CUTTING_DAILY_DIRNAME


def historical_records_path(cumulative_dir: Path) -> Path:
    return cumulative_dir / "smart_canteen_tender_historical_records.csv"


def historical_original_path(cumulative_dir: Path) -> Path:
    return cumulative_dir / "smart_canteen_tender_historical_original.csv"


def legacy_historical_records_path() -> Path:
    return LEGACY_MASTER_OUTPUT_ROOT / HISTORICAL_IMPORT_DIRNAME / HISTORICAL_RECORDS_FILENAME


def legacy_historical_original_path() -> Path:
    return LEGACY_MASTER_OUTPUT_ROOT / HISTORICAL_IMPORT_DIRNAME / HISTORICAL_ORIGINAL_FILENAME


def daily_records_path(output_root: Path) -> Path:
    return output_root / DAILY_RECORDS_FILENAME


def daily_yifangbao_path(output_root: Path) -> Path:
    return output_root / DAILY_YIFANGBAO_FILENAME


def daily_workbook_path(output_root: Path) -> Path:
    return output_root / DAILY_WORKBOOK_FILENAME


def daily_run_log_path(output_root: Path) -> Path:
    return output_root / DAILY_RUN_LOG_FILENAME


def diagnose_discarded_hit(
    source: dict[str, Any],
    group: dict[str, Any],
    hit: SearchHit,
    detail_text: str,
    detail_status: str,
    keywords: dict[str, Any],
    target_date: dt.date | None,
    range_start: dt.date | None = None,
    range_end: dt.date | None = None,
) -> dict[str, Any]:
    title = normalize_space(hit.title)
    combined = "\n".join([title, hit.snippet, detail_text[:12000]])
    publish_date, date_status = guess_date(combined, target_date)
    relevance, matched = compute_relevance(combined, keywords)
    stage = guess_stage(combined)
    reject_reason = "record_builder_rejected_unknown"
    parsed_publish_date = None
    if publish_date:
        try:
            parsed_publish_date = dt.date.fromisoformat(publish_date)
        except ValueError:
            reject_reason = "invalid_date"
    if reject_reason == "record_builder_rejected_unknown":
        if not publish_date and range_start and range_end:
            reject_reason = "date_not_found_for_range"
        elif target_date and publish_date and publish_date != target_date.isoformat():
            reject_reason = "publish_date_not_target_date"
        elif range_start and range_end and parsed_publish_date and not (range_start <= parsed_publish_date <= range_end):
            reject_reason = "publish_date_outside_range"
        elif target_date is None and not (range_start and range_end):
            reject_reason = "record_date_not_available"
        elif relevance < 20 and not matched:
            reject_reason = "low_relevance"
    return {
        "source_id": source.get("id", ""),
        "source_name": source.get("name", ""),
        "query_group": group.get("id", ""),
        "title": title[:240],
        "url": canonical_url(hit.url),
        "reject_reason": reject_reason,
        "publish_date": publish_date,
        "date_status": date_status,
        "relevance_score": relevance,
        "matched_keywords": "；".join(matched),
        "stage": stage,
        "detail_fetch_status": detail_status,
        "snippet": normalize_space(hit.snippet)[:500],
    }


def extract_summary(text: str, markers: list[str], limit: int = 160) -> str:
    for marker in markers:
        idx = text.find(marker)
        if idx >= 0:
            summary = normalize_space(text[idx : idx + limit])
            return summary[:limit]
    return ""


def sheet_xml(rows: list[list[Any]]) -> str:
    body: list[str] = []
    for r_idx, row in enumerate(rows, start=1):
        cells: list[str] = []
        for c_idx, value in enumerate(row, start=1):
            ref = f"{column_name(c_idx)}{r_idx}"
            text = "" if value is None else str(value)
            text = xml_escape(text)
            cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{text}</t></is></c>')
        body.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(body)}</sheetData>"
        "</worksheet>"
    )


def column_name(index: int) -> str:
    result = ""
    while index:
        index, rem = divmod(index - 1, 26)
        result = chr(65 + rem) + result
    return result


def write_xlsx(path: Path, sheets: dict[str, list[list[Any]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sheet_names = list(sheets.keys())
    workbook_sheets = []
    rels = []
    content_overrides = []
    for idx, name in enumerate(sheet_names, start=1):
        safe_name = name[:31]
        workbook_sheets.append(f'<sheet name="{xml_escape(safe_name)}" sheetId="{idx}" r:id="rId{idx}"/>')
        rels.append(
            f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx}.xml"/>'
        )
        content_overrides.append(
            f'<Override PartName="/xl/worksheets/sheet{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{''.join(workbook_sheets)}</sheets></workbook>"
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{''.join(rels)}</Relationships>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        f"{''.join(content_overrides)}</Types>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        for idx, name in enumerate(sheet_names, start=1):
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", sheet_xml(sheets[name]))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})


def note_value(notes: str, key: str) -> str:
    pattern = rf"(?:^|;\s*){re.escape(key)}=([^;]*)"
    match = re.search(pattern, notes or "")
    return clean_cell(match.group(1)) if match else ""


def split_region(region: str) -> tuple[str, str, str]:
    parts = [part.strip() for part in re.split(r"\s*/\s*", clean_cell(region)) if part.strip()]
    province = parts[0] if len(parts) >= 1 else ""
    city = parts[1] if len(parts) >= 2 else ""
    district = parts[2] if len(parts) >= 3 else ""
    return province, city, district


def yifangbao_export_row(row: dict[str, Any]) -> dict[str, Any]:
    notes = clean_cell(row.get("notes", ""))
    province, city, district = split_region(row.get("buyer_region", ""))
    summary = clean_cell(row.get("procurement_object_summary", ""))
    content_parts = [
        clean_cell(row.get("software_requirement_summary", "")),
        clean_cell(row.get("key_parameters", "")),
        clean_cell(row.get("scoring_summary", "")),
        clean_cell(row.get("compliance_risk_summary", "")),
        clean_cell(row.get("our_gap_summary", "")),
        notes,
    ]
    content = "\n".join(part for part in content_parts if part)
    return {
        "关键词": clean_cell(row.get("matched_keywords", "")) or clean_cell(row.get("customer_need_domains", "")),
        "项目名称": clean_cell(row.get("project_name", "")),
        "信息发布时间": clean_cell(row.get("publish_date", "")) or clean_cell(row.get("target_date", "")),
        "项目编号": clean_cell(row.get("project_no", "")),
        "发布省份": province,
        "发布市级": city,
        "发布区级": district,
        "中标阶段": clean_cell(row.get("stage", "")),
        "中标金额（元）": clean_cell(row.get("award_amount", "")) or clean_cell(row.get("budget_amount", "")),
        "招标单位名称": clean_cell(row.get("buyer_name", "")),
        "招标单位联系人": note_value(notes, "buyer_contact"),
        "招标单位联系人电话": note_value(notes, "buyer_phone"),
        "中标单位名称": clean_cell(row.get("winner_name", "")),
        "中标单位联系人": note_value(notes, "winner_contact"),
        "中标单位联系人电话": note_value(notes, "winner_phone"),
        "合同开始时间": note_value(notes, "contract_start"),
        "合同结束时间": note_value(notes, "contract_end"),
        "合同工期": note_value(notes, "contract_duration"),
        "官网查看地址": clean_cell(row.get("source_url", "")),
        "正文摘要": summary,
        "公告内容": content or summary,
        "包含附件": note_value(notes, "has_attachment"),
        "html内容": "",
    }


def yifangbao_export_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [yifangbao_export_row(row) for row in rows]


COMPETITOR_COLUMNS = [
    "company_id",
    "company_name",
    "aliases",
    "competitor_class",
    "segment",
    "priority",
    "province",
    "city",
    "official_url",
    "tianyancha_url",
    "source_ids",
    "review_status",
    "notes",
]


def competitor_rows(competitor_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for company in competitor_cfg.get("companies", []):
        rows.append(
            {
                "company_id": company.get("company_id", ""),
                "company_name": company.get("company_name", ""),
                "aliases": "；".join(company.get("aliases", [])),
                "competitor_class": company.get("competitor_class", ""),
                "segment": company.get("segment", ""),
                "priority": company.get("priority", ""),
                "province": company.get("province", ""),
                "city": company.get("city", ""),
                "official_url": company.get("official_url", ""),
                "tianyancha_url": company.get("tianyancha_url", ""),
                "source_ids": "；".join(company.get("source_ids", [])),
                "review_status": company.get("review_status", ""),
                "notes": company.get("notes", ""),
            }
        )
    return rows


def record_dedupe_key(row: dict[str, Any]) -> str:
    if row.get("source_category") == "authorized_or_user_provided_enrichment":
        market_record_id = note_value(row.get("notes", ""), "market_record_id")
        if market_record_id:
            return f"enrichment:{row.get('source_id', '')}:{market_record_id}"
    if row.get("source_id") == "historical_2023_2025_export":
        parts = [
            row.get("target_date", ""),
            normalize_space(row.get("project_no", "")),
            normalize_space(row.get("project_name", "")),
            normalize_space(row.get("buyer_name", "")),
            normalize_space(row.get("winner_name", "")),
            normalize_space(str(row.get("award_amount", ""))),
        ]
        return "historical:" + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()
    source_url = canonical_url(row.get("source_url", ""))
    if source_url:
        return "url:" + source_url
    parts = [
        row.get("target_date", ""),
        normalize_space(row.get("project_name", "")),
        normalize_space(row.get("buyer_name", "")),
        normalize_space(row.get("stage", "")),
        normalize_space(row.get("source_id", "")),
    ]
    return "fallback:" + hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()


def score_int(value: Any) -> int:
    try:
        return int(float(value or 0))
    except (TypeError, ValueError):
        return 0


def merge_master_record(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = dict(existing)
    if score_int(incoming.get("relevance_score")) > score_int(existing.get("relevance_score")):
        for col in MASTER_COLUMNS:
            merged[col] = incoming.get(col, "")
    else:
        for col in MASTER_COLUMNS:
            if not merged.get(col) and incoming.get(col):
                merged[col] = incoming.get(col, "")
    return merged


def rebuild_master_outputs(output_root: Path, competitor_cfg: dict[str, Any]) -> dict[str, Any]:
    """Rebuild cumulative accepted-record outputs from the flat daily ledger."""
    observations: list[dict[str, Any]] = []
    by_key: dict[str, dict[str, Any]] = {}
    seen_dates: dict[str, set[str]] = {}
    daily_summary: list[dict[str, Any]] = []
    source_rollup: dict[str, dict[str, Any]] = {}
    keyword_rollup: dict[str, dict[str, Any]] = {}
    discarded_history: list[dict[str, Any]] = []
    master_dir = cumulative_output_dir(output_root)

    historical_rows = read_first_csv_rows([historical_records_path(master_dir), legacy_historical_records_path()])
    for row in historical_rows:
        key = record_dedupe_key(row)
        run_date = row.get("target_date", "") or row.get("publish_date", "") or "historical"
        observation = {"run_date": run_date, "record_key": key}
        observation.update({col: row.get(col, "") for col in MASTER_COLUMNS})
        observations.append(observation)
        if key in by_key:
            by_key[key] = merge_master_record(by_key[key], row)
        else:
            by_key[key] = {col: row.get(col, "") for col in MASTER_COLUMNS}
        if run_date != "historical":
            seen_dates.setdefault(key, set()).add(run_date)
        source_id = row.get("source_id", "historical_2023_2025_export")
        source_row = source_rollup.setdefault(
            source_id,
            {
                "source_id": source_id,
                "source_name": row.get("source_platform", "历史招投标导出"),
                "category": row.get("source_category", "authorized_or_user_provided_export"),
                "province": "",
                "domain": "",
                "run_days": 0,
                "queries": 0,
                "search_hits": 0,
                "records": 0,
                "failed_days": 0,
                "latest_status": "historical_import",
                "notes": "Historical 2023-2025 tender export imported from local file.",
            },
        )
        source_row["records"] += 1
        source_row["search_hits"] += 1
        group_id = row.get("query_group", "historical_import")
        keyword_row = keyword_rollup.setdefault(
            group_id,
            {"query_group": group_id, "keywords": row.get("matched_keywords", ""), "queries": 0, "hits": 0},
        )
        keyword_row["hits"] += 1

    enrichment_rows = read_enrichment_rows(master_dir)
    for row in enrichment_rows:
        key = record_dedupe_key(row)
        run_date = row.get("target_date", "") or row.get("publish_date", "") or "enrichment"
        observation = {"run_date": run_date, "record_key": key}
        observation.update({col: row.get(col, "") for col in MASTER_COLUMNS})
        observations.append(observation)
        if key in by_key:
            by_key[key] = merge_master_record(by_key[key], row)
        else:
            by_key[key] = {col: row.get(col, "") for col in MASTER_COLUMNS}
        if run_date != "enrichment":
            seen_dates.setdefault(key, set()).add(run_date)
        source_id = row.get("source_id", "master_enrichment")
        source_row = source_rollup.setdefault(
            source_id,
            {
                "source_id": source_id,
                "source_name": row.get("source_platform", "结构化补充导入"),
                "category": row.get("source_category", "enrichment_import"),
                "province": "",
                "domain": "",
                "run_days": 0,
                "queries": 0,
                "search_hits": 0,
                "records": 0,
                "failed_days": 0,
                "latest_status": "enrichment_import",
                "notes": "Structured enrichment records imported from vetted local runs.",
            },
        )
        source_row["records"] += 1
        source_row["search_hits"] += 1
        group_id = row.get("query_group", "master_enrichment")
        keyword_row = keyword_rollup.setdefault(
            group_id,
            {"query_group": group_id, "keywords": row.get("matched_keywords", ""), "queries": 0, "hits": 0},
        )
        keyword_row["hits"] += 1

    for daily_input in daily_run_inputs(output_root):
        run_date = daily_input["run_date"]
        csv_path = daily_input["csv_path"]
        log_path = daily_input["log_path"]
        rows = daily_input["rows"]
        manual_count = 0
        for row in rows:
            key = record_dedupe_key(row)
            observation = {"run_date": run_date, "record_key": key}
            observation.update({col: row.get(col, "") for col in MASTER_COLUMNS})
            observations.append(observation)
            if row.get("review_status") == "needs_manual_check" or row.get("deep_dive_status") == "needs_manual_check":
                manual_count += 1
            if key in by_key:
                by_key[key] = merge_master_record(by_key[key], row)
            else:
                by_key[key] = {col: row.get(col, "") for col in MASTER_COLUMNS}
            seen_dates.setdefault(key, set()).add(run_date)

        log_data: dict[str, Any] = daily_input.get("log_data", {})
        warnings = [entry for entry in log_data.get("run_log", []) if entry.get("level") == "warning"]
        discarded = log_data.get("discarded_hits", [])
        daily_summary.append(
            {
                "run_date": run_date,
                "record_count": len(rows),
                "manual_review_count": manual_count,
                "discarded_hit_count": len(discarded),
                "source_count": log_data.get("source_count", ""),
                "query_group_count": log_data.get("query_group_count", ""),
                "warning_count": len(warnings),
                "csv_path": str(csv_path),
                "run_log_path": str(log_path) if log_path is not None else "",
            }
        )
        for item in discarded:
            discarded_row = {"run_date": run_date}
            discarded_row.update({col: item.get(col, "") for col in DISCARDED_HIT_COLUMNS})
            discarded_history.append(discarded_row)
        for item in log_data.get("source_coverage", []):
            source_id = item.get("source_id", "")
            if not source_id:
                continue
            row = source_rollup.setdefault(
                source_id,
                {
                    "source_id": source_id,
                    "source_name": item.get("source_name", ""),
                    "category": item.get("category", ""),
                    "province": item.get("province", ""),
                    "domain": item.get("domain", ""),
                    "run_days": 0,
                    "queries": 0,
                    "search_hits": 0,
                    "records": 0,
                    "failed_days": 0,
                    "latest_status": "",
                    "notes": item.get("notes", ""),
                },
            )
            row["run_days"] += 1
            row["queries"] += int(item.get("queries") or 0)
            row["search_hits"] += int(item.get("search_hits") or 0)
            row["records"] += int(item.get("records") or 0)
            row["latest_status"] = item.get("last_status", "")
            if "failed" in str(item.get("last_status", "")):
                row["failed_days"] += 1
        for item in log_data.get("keyword_coverage", []):
            group_id = item.get("query_group", "")
            if not group_id:
                continue
            row = keyword_rollup.setdefault(
                group_id,
                {"query_group": group_id, "keywords": item.get("keywords", ""), "queries": 0, "hits": 0},
            )
            row["queries"] += int(item.get("queries") or 0)
            row["hits"] += int(item.get("hits") or 0)

    master_rows: list[dict[str, Any]] = []
    for key, row in by_key.items():
        dates = sorted(seen_dates.get(key, set()))
        enriched = {col: row.get(col, "") for col in MASTER_COLUMNS}
        enriched.update(
            {
                "first_seen_date": dates[0] if dates else "",
                "latest_seen_date": dates[-1] if dates else "",
                "seen_count": len(dates),
                "seen_dates": "；".join(dates),
                "record_key": key,
            }
        )
        master_rows.append(enriched)
    master_rows.sort(key=lambda r: (r.get("latest_seen_date", ""), score_int(r.get("relevance_score"))), reverse=True)
    observations.sort(key=lambda r: (r.get("run_date", ""), score_int(r.get("relevance_score"))), reverse=True)
    daily_summary.sort(key=lambda r: r.get("run_date", ""), reverse=True)

    master_csv_path = master_dir / "smart_canteen_tender_master.csv"
    observations_csv_path = master_dir / "smart_canteen_tender_daily_observations.csv"
    yifangbao_csv_path = master_dir / "smart_canteen_tender_master_yifangbao_fields.csv"
    master_xlsx_path = master_dir / "smart_canteen_tender_master.xlsx"
    master_log_path = master_dir / "smart_canteen_tender_master_run_log.json"
    master_columns = CUMULATIVE_EXTRA_COLUMNS + MASTER_COLUMNS
    yifangbao_rows = yifangbao_export_rows(master_rows)
    write_csv(master_csv_path, master_rows, master_columns)
    write_csv(observations_csv_path, observations, DAILY_OBSERVATION_COLUMNS)
    write_csv(yifangbao_csv_path, yifangbao_rows, YIFANGBAO_EXPORT_COLUMNS)

    manual_review_rows = [
        row
        for row in master_rows
        if row.get("review_status") == "needs_manual_check" or row.get("deep_dive_status") == "needs_manual_check"
    ]
    duplicate_rows = [
        row
        for row in master_rows
        if int(row.get("seen_count") or 0) > 1
    ]
    sheets = {
        "乙方宝字段": [YIFANGBAO_EXPORT_COLUMNS]
        + [[row.get(col, "") for col in YIFANGBAO_EXPORT_COLUMNS] for row in yifangbao_rows],
        "master_records": [master_columns] + [[row.get(col, "") for col in master_columns] for row in master_rows],
        "daily_observations": [DAILY_OBSERVATION_COLUMNS]
        + [[row.get(col, "") for col in DAILY_OBSERVATION_COLUMNS] for row in observations],
        "manual_review": [master_columns] + [[row.get(col, "") for col in master_columns] for row in manual_review_rows],
        "duplicate_or_repeat": [master_columns] + [[row.get(col, "") for col in master_columns] for row in duplicate_rows],
        "daily_summary": [
            ["run_date", "record_count", "manual_review_count", "discarded_hit_count", "source_count", "query_group_count", "warning_count", "csv_path", "run_log_path"]
        ]
        + [
            [
                row.get("run_date", ""),
                row.get("record_count", ""),
                row.get("manual_review_count", ""),
                row.get("discarded_hit_count", ""),
                row.get("source_count", ""),
                row.get("query_group_count", ""),
                row.get("warning_count", ""),
                row.get("csv_path", ""),
                row.get("run_log_path", ""),
            ]
            for row in daily_summary
        ],
        "source_coverage_history": [
            ["source_id", "source_name", "category", "province", "domain", "run_days", "queries", "search_hits", "records", "failed_days", "latest_status", "notes"]
        ]
        + [
            [
                row.get("source_id", ""),
                row.get("source_name", ""),
                row.get("category", ""),
                row.get("province", ""),
                row.get("domain", ""),
                row.get("run_days", ""),
                row.get("queries", ""),
                row.get("search_hits", ""),
                row.get("records", ""),
                row.get("failed_days", ""),
                row.get("latest_status", ""),
                row.get("notes", ""),
            ]
            for row in sorted(source_rollup.values(), key=lambda r: r.get("source_id", ""))
        ],
        "keyword_coverage_history": [["query_group", "keywords", "queries", "hits"]]
        + [[row.get("query_group", ""), row.get("keywords", ""), row.get("queries", ""), row.get("hits", "")] for row in sorted(keyword_rollup.values(), key=lambda r: r.get("query_group", ""))],
        "discarded_history": [["run_date"] + DISCARDED_HIT_COLUMNS]
        + [[row.get(col, "") for col in ["run_date"] + DISCARDED_HIT_COLUMNS] for row in discarded_history],
        "competitor_watchlist": [COMPETITOR_COLUMNS]
        + [[row.get(col, "") for col in COMPETITOR_COLUMNS] for row in competitor_rows(competitor_cfg)],
    }
    write_xlsx(master_xlsx_path, sheets)
    yearly_outputs = write_yearly_master_outputs(master_dir, master_rows, observations, competitor_cfg)
    log_payload = {
        "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
        "historical_import_count": len(historical_rows),
        "enrichment_import_count": len(enrichment_rows),
        "daily_run_count": len(daily_summary),
        "observation_count": len(observations),
        "unique_record_count": len(master_rows),
        "manual_review_count": len(manual_review_rows),
        "duplicate_or_repeat_count": len(duplicate_rows),
        "discarded_history_count": len(discarded_history),
        "xlsx_path": str(master_xlsx_path),
        "csv_path": str(master_csv_path),
        "observations_csv_path": str(observations_csv_path),
        "yifangbao_fields_csv_path": str(yifangbao_csv_path),
        "yearly_outputs": yearly_outputs,
    }
    master_log_path.write_text(json.dumps(log_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {**log_payload, "log_path": str(master_log_path)}


def record_year(row: dict[str, Any]) -> str:
    for field in ("target_date", "publish_date", "latest_seen_date", "first_seen_date"):
        value = clean_cell(row.get(field, ""))
        match = re.match(r"^(20\d{2})", value)
        if match:
            return match.group(1)
    return "unknown"


def write_yearly_master_outputs(
    master_dir: Path,
    master_rows: list[dict[str, Any]],
    observations: list[dict[str, Any]],
    competitor_cfg: dict[str, Any],
) -> dict[str, str]:
    master_dir.mkdir(parents=True, exist_ok=True)
    master_columns = CUMULATIVE_EXTRA_COLUMNS + MASTER_COLUMNS
    outputs: dict[str, str] = {}
    years = sorted({record_year(row) for row in master_rows if record_year(row) != "unknown"})
    for year in years:
        year_rows = [row for row in master_rows if record_year(row) == year]
        year_observations = [row for row in observations if record_year(row) == year or str(row.get("run_date", "")).startswith(year)]
        manual_rows = [
            row
            for row in year_rows
            if row.get("review_status") == "needs_manual_check" or row.get("deep_dive_status") == "needs_manual_check"
        ]
        repeat_rows = [row for row in year_rows if int(row.get("seen_count") or 0) > 1]
        xlsx_path = master_dir / f"smart_canteen_tender_{year}.xlsx"
        csv_path = master_dir / f"smart_canteen_tender_{year}.csv"
        yifangbao_csv_path = master_dir / f"smart_canteen_tender_{year}_yifangbao_fields.csv"
        yifangbao_rows = yifangbao_export_rows(year_rows)
        write_csv(csv_path, year_rows, master_columns)
        write_csv(yifangbao_csv_path, yifangbao_rows, YIFANGBAO_EXPORT_COLUMNS)
        sheets = {
            "乙方宝字段": [YIFANGBAO_EXPORT_COLUMNS]
            + [[row.get(col, "") for col in YIFANGBAO_EXPORT_COLUMNS] for row in yifangbao_rows],
            f"{year}_records": [master_columns] + [[row.get(col, "") for col in master_columns] for row in year_rows],
            "daily_observations": [DAILY_OBSERVATION_COLUMNS]
            + [[row.get(col, "") for col in DAILY_OBSERVATION_COLUMNS] for row in year_observations],
            "manual_review": [master_columns] + [[row.get(col, "") for col in master_columns] for row in manual_rows],
            "duplicate_or_repeat": [master_columns] + [[row.get(col, "") for col in master_columns] for row in repeat_rows],
            "year_summary": [
                ["field", "value"],
                ["year", year],
                ["record_count", len(year_rows)],
                ["observation_count", len(year_observations)],
                ["manual_review_count", len(manual_rows)],
                ["duplicate_or_repeat_count", len(repeat_rows)],
                ["generated_at", now_shanghai().replace(microsecond=0).isoformat()],
            ],
            "competitor_watchlist": [COMPETITOR_COLUMNS]
            + [[row.get(col, "") for col in COMPETITOR_COLUMNS] for row in competitor_rows(competitor_cfg)],
        }
        write_xlsx(xlsx_path, sheets)
        outputs[year] = str(xlsx_path)
    return outputs


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_first_csv_rows(paths: list[Path]) -> list[dict[str, str]]:
    for path in paths:
        rows = read_csv_rows(path)
        if rows:
            return rows
    return []


def read_legacy_daily_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    if not LEGACY_DAILY_OUTPUT_ROOT.exists():
        return rows
    for run_dir in sorted(p for p in LEGACY_DAILY_OUTPUT_ROOT.iterdir() if p.is_dir()):
        run_date = run_dir.name
        csv_path = run_dir / f"smart_canteen_tender_daily_{run_date}.csv"
        for row in read_csv_rows(csv_path):
            normalized = {col: row.get(col, "") for col in MASTER_COLUMNS}
            if normalized.get("project_name") or normalized.get("source_url"):
                rows.append(normalized)
    return rows


def read_legacy_daily_log(run_date: str) -> dict[str, Any]:
    log_path = LEGACY_DAILY_OUTPUT_ROOT / run_date / f"smart_canteen_tender_daily_{run_date}_run_log.json"
    if not log_path.exists():
        return {}
    try:
        return json.loads(log_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def append_daily_records(output_root: Path, new_records: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Maintain one flat daily ledger instead of one folder per date."""
    output_root.mkdir(parents=True, exist_ok=True)
    existing = read_csv_rows(daily_records_path(output_root))
    if not existing:
        existing = read_legacy_daily_rows()
    by_key: dict[str, dict[str, Any]] = {}
    for row in existing:
        key = f"{row.get('target_date', '')}|{record_dedupe_key(row)}"
        by_key[key] = dict(row)
    for row in new_records:
        key = f"{row.get('target_date', '')}|{record_dedupe_key(row)}"
        by_key[key] = {col: row.get(col, "") for col in MASTER_COLUMNS}
    rows = list(by_key.values())
    rows.sort(key=lambda r: (r.get("target_date", ""), score_int(r.get("relevance_score"))), reverse=True)
    write_csv(daily_records_path(output_root), rows, MASTER_COLUMNS)
    write_csv(daily_yifangbao_path(output_root), yifangbao_export_rows(rows), YIFANGBAO_EXPORT_COLUMNS)
    return [{col: str(row.get(col, "")) for col in MASTER_COLUMNS} for row in rows]


def daily_run_inputs(output_root: Path) -> list[dict[str, Any]]:
    """Return daily run inputs from the new flat ledger plus legacy dated folders."""
    inputs: list[dict[str, Any]] = []
    flat_rows = read_csv_rows(daily_records_path(output_root))
    flat_dates: set[str] = set()
    if flat_rows:
        grouped: dict[str, list[dict[str, str]]] = {}
        for row in flat_rows:
            run_date = row.get("target_date", "") or row.get("publish_date", "") or "unknown"
            grouped.setdefault(run_date, []).append(row)
            flat_dates.add(run_date)
        current_log: dict[str, Any] = {}
        log_path = daily_run_log_path(output_root)
        if log_path.exists():
            try:
                current_log = json.loads(log_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                current_log = {}
        for run_date, rows in sorted(grouped.items()):
            if current_log.get("target_date") == run_date:
                log_data = current_log
                input_log_path: Path | None = log_path
            else:
                log_data = read_legacy_daily_log(run_date)
                legacy_log_path = LEGACY_DAILY_OUTPUT_ROOT / run_date / f"smart_canteen_tender_daily_{run_date}_run_log.json"
                input_log_path = legacy_log_path if legacy_log_path.exists() else None
            inputs.append(
                {
                    "run_date": run_date,
                    "rows": rows,
                    "csv_path": daily_records_path(output_root),
                    "log_path": input_log_path,
                    "log_data": log_data,
                }
            )
    legacy_root: Path | None = LEGACY_DAILY_OUTPUT_ROOT
    if output_root.resolve() == legacy_root.resolve():
        legacy_root = None
    if legacy_root is not None and legacy_root.exists():
        for run_dir in sorted(p for p in legacy_root.iterdir() if p.is_dir()):
            run_date = run_dir.name
            if run_date in flat_dates:
                continue
            csv_path = run_dir / f"smart_canteen_tender_daily_{run_date}.csv"
            if not csv_path.exists():
                continue
            log_path = run_dir / f"smart_canteen_tender_daily_{run_date}_run_log.json"
            log_data: dict[str, Any] = {}
            if log_path.exists():
                try:
                    log_data = json.loads(log_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    log_data = {}
            inputs.append(
                {
                    "run_date": run_date,
                    "rows": read_csv_rows(csv_path),
                    "csv_path": csv_path,
                    "log_path": log_path,
                    "log_data": log_data,
                }
            )
    inputs.sort(key=lambda row: row["run_date"])
    return inputs


def read_enrichment_rows(master_dir: Path) -> list[dict[str, str]]:
    """Read durable supplemental records that should be included in master rebuilds."""
    rows: list[dict[str, str]] = []
    for enrichment_dir in [master_dir / ENRICHMENT_IMPORT_DIRNAME, LEGACY_MASTER_OUTPUT_ROOT / ENRICHMENT_IMPORT_DIRNAME]:
        if not enrichment_dir.exists():
            continue
        for path in sorted(enrichment_dir.glob("*.csv")):
            for row in read_csv_rows(path):
                normalized = {col: row.get(col, "") for col in MASTER_COLUMNS}
                if normalized.get("project_name"):
                    rows.append(normalized)
    return rows


def parse_loose_date(value: Any) -> dt.date | None:
    text = normalize_space(str(value or ""))
    if not text or text.lower() in {"nan", "nat", "none"}:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(text[:19], fmt).date()
        except ValueError:
            pass
    match = re.search(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})", text)
    if match:
        try:
            return dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            return None
    return None


def clean_cell(value: Any) -> str:
    if value is None:
        return ""
    text = normalize_space(str(value))
    return "" if text.lower() in {"nan", "nat", "none"} else text


def money_cell(value: Any) -> str:
    text = clean_cell(value)
    if not text:
        return ""
    try:
        return str(round(float(text), 2)).rstrip("0").rstrip(".")
    except ValueError:
        return text


def iso_week(value: dt.date | None) -> str:
    if not value:
        return ""
    year, week, _ = value.isocalendar()
    return f"{year}-W{week:02d}"


def normalize_historical_tender_row(row: dict[str, Any], source_file: Path, row_number: int) -> dict[str, Any]:
    publish_date = parse_loose_date(row.get("信息发布时间"))
    project_name = clean_cell(row.get("项目名称"))
    source_url = clean_cell(row.get("官网查看地址"))
    project_no = clean_cell(row.get("项目编号"))
    buyer_name = clean_cell(row.get("招标单位名称"))
    winner_name = clean_cell(row.get("中标单位名称"))
    stage = clean_cell(row.get("中标阶段")) or "历史导入"
    summary = clean_cell(row.get("正文摘要"))
    content = strip_tags(clean_cell(row.get("公告内容")))[:500]
    keyword = clean_cell(row.get("关键词")) or "智慧食堂"
    key_material = "|".join([source_url, project_no, project_name, buyer_name, publish_date.isoformat() if publish_date else ""])
    project_id = "hist-" + hashlib.sha1(key_material.encode("utf-8")).hexdigest()[:12]
    region = " / ".join(
        part
        for part in [
            clean_cell(row.get("发布省份")),
            clean_cell(row.get("发布市级")),
            clean_cell(row.get("发布区级")),
        ]
        if part
    )
    notes_parts = [
        "Imported from historical authorized/user-provided tender export.",
        f"source_file={source_file}",
        f"source_row={row_number}",
    ]
    for label, column in [
        ("buyer_contact", "招标单位联系人"),
        ("buyer_phone", "招标单位联系人电话"),
        ("winner_contact", "中标单位联系人"),
        ("winner_phone", "中标单位联系人电话"),
        ("contract_start", "合同开始时间"),
        ("contract_end", "合同结束时间"),
        ("contract_duration", "合同工期"),
        ("has_attachment", "包含附件"),
    ]:
        value = clean_cell(row.get(column))
        if value:
            notes_parts.append(f"{label}={value}")
    return {
        "project_id": project_id,
        "week": iso_week(publish_date),
        "target_date": publish_date.isoformat() if publish_date else "",
        "stage": stage,
        "project_name": project_name,
        "project_no": project_no,
        "buyer_name": buyer_name,
        "buyer_type": "",
        "buyer_region": region,
        "agency_name": "",
        "winner_name": winner_name,
        "candidate_names": "",
        "publish_date": publish_date.isoformat() if publish_date else "",
        "bid_deadline": "",
        "open_date": "",
        "award_date": publish_date.isoformat() if publish_date and "中标" in stage else "",
        "budget_amount": "",
        "award_amount": money_cell(row.get("中标金额（元）")),
        "funding_source": "",
        "customer_need_domains": keyword,
        "procurement_object_summary": summary[:500] or content[:500],
        "software_requirement_summary": "",
        "scoring_summary": "",
        "key_parameters": "",
        "compliance_risk_summary": "",
        "our_gap_summary": "",
        "competitor_flags": "",
        "company_enrichment_status": "not_started",
        "relevance_score": 60,
        "opportunity_type": "historical_tender_export",
        "deep_dive_status": "needs_manual_check",
        "next_sales_action": "历史项目池复核：确认项目真实性、客户类型、是否可复购/同类拓展，再进入销售动作。",
        "source_platform": "历史招投标导出",
        "source_id": "historical_2023_2025_export",
        "source_category": "authorized_or_user_provided_export",
        "source_url": source_url,
        "evidence_path": str(source_file),
        "query_group": "historical_import",
        "matched_keywords": keyword,
        "source_count": 1,
        "collected_at": now_shanghai().replace(microsecond=0).isoformat(),
        "review_status": "needs_manual_check",
        "detail_fetch_status": "historical_export",
        "notes": "; ".join(notes_parts),
    }


def import_historical_tender_file(input_path: Path, output_root: Path, competitor_cfg: dict[str, Any]) -> dict[str, Any]:
    try:
        import pandas as pd  # type: ignore
    except ImportError as exc:
        raise RuntimeError("pandas is required only for importing historical Excel exports") from exc
    try:
        df = pd.read_excel(input_path)
    except Exception:
        df = pd.read_excel(input_path, engine="openpyxl")
    history_dir = cumulative_output_dir(output_root)
    history_dir.mkdir(parents=True, exist_ok=True)
    original_csv_path = historical_original_path(history_dir)
    records_csv_path = historical_records_path(history_dir)
    original_rows = []
    normalized_rows = []
    for idx, raw in df.iterrows():
        row = {str(col): raw[col] for col in df.columns}
        original_rows.append({str(col): clean_cell(raw[col]) for col in df.columns})
        normalized_rows.append(normalize_historical_tender_row(row, input_path, int(idx) + 2))
    write_csv(original_csv_path, original_rows, [str(col) for col in df.columns])
    write_csv(records_csv_path, normalized_rows, MASTER_COLUMNS)
    master_outputs = rebuild_master_outputs(output_root, competitor_cfg)
    return {
        "input_path": str(input_path),
        "historical_record_count": len(normalized_rows),
        "historical_records_csv_path": str(records_csv_path),
        "historical_original_csv_path": str(original_csv_path),
        "master_outputs": master_outputs,
    }


def filter_sources(sources: list[dict[str, Any]], source_ids: str, max_sources: int) -> list[dict[str, Any]]:
    selected = [s for s in sources if s.get("enabled", True)]
    ids = [item.strip() for item in (source_ids or "").split(",") if item.strip()]
    if ids:
        allowed = set(ids)
        selected = [s for s in selected if s.get("id") in allowed]
        missing = [source_id for source_id in ids if source_id not in {s.get("id") for s in selected}]
        if missing:
            raise ValueError(f"Unknown source id(s): {', '.join(missing)}")
    if max_sources:
        selected = selected[:max_sources]
    return selected


def collect(args: argparse.Namespace) -> dict[str, Any]:
    source_cfg = load_json(Path(args.sources))
    keyword_cfg = load_json(Path(args.keywords))
    competitor_cfg = load_json_if_exists(Path(args.competitors))
    target_date = parse_date(args.target_date)
    output_root = Path(args.output_root)
    raw_root = Path(args.raw_root)
    sources = filter_sources(source_cfg.get("sources", []), args.source_ids, args.max_sources)
    groups = [g for g in keyword_cfg.get("query_groups", []) if g.get("enabled", True)]
    if args.max_query_groups:
        groups = groups[: args.max_query_groups]

    run_log: list[dict[str, Any]] = []
    coverage: dict[str, dict[str, Any]] = {}
    keyword_coverage: dict[str, dict[str, Any]] = {
        g["id"]: {"query_group": g["id"], "keywords": "；".join(g.get("keywords", [])), "queries": 0, "hits": 0}
        for g in groups
    }
    records_by_url: dict[str, dict[str, Any]] = {}
    discarded_hits: list[dict[str, Any]] = []
    sources_by_id = {source.get("id", ""): source for source in sources}
    sources_for_url = source_cfg.get("sources", []) if not args.source_ids else sources

    def process_candidate_hit(source: dict[str, Any], group: dict[str, Any], hit: SearchHit) -> bool:
        source_id = source["id"]
        canonical = canonical_url(hit.url)
        if canonical in records_by_url:
            return False
        detail_text = ""
        detail_status = "not_fetched"
        detail_html = ""
        try:
            detail_html, content_type = http_get(hit.url, timeout=args.timeout)
            detail_text = html_to_text(detail_html)
            detail_status = f"ok:{content_type[:60]}"
            time.sleep(args.request_delay)
        except Exception as exc:
            detail_status = f"fetch_failed:{type(exc).__name__}"
        if detail_html:
            expanded_hits = discover_home_hits(
                source=source,
                group=group,
                html_text=detail_html,
                target_date=target_date,
                keywords=keyword_cfg,
                max_hits=args.max_results_per_query,
                base_url=hit.url,
            )
            expanded_hits = [expanded for expanded in expanded_hits if canonical_url(expanded.url) != canonical]
            if expanded_hits:
                accepted = False
                for expanded in expanded_hits:
                    if process_candidate_hit(source, group, expanded):
                        accepted = True
                if accepted:
                    return True
        record = build_record(
            source=source,
            group=group,
            hit=hit,
            detail_text=detail_text,
            evidence_path=None,
            detail_status=detail_status,
            keywords=keyword_cfg,
            competitors=competitor_cfg,
            target_date=target_date,
        )
        if record:
            if detail_html:
                evidence_path = save_raw_html(raw_root, target_date, source_id, hit.url, detail_html)
                record["evidence_path"] = str(evidence_path.relative_to(REPO_ROOT))
            records_by_url[canonical] = record
            coverage[source_id]["records"] += 1
            return True
        discarded_hits.append(
            diagnose_discarded_hit(
                source=source,
                group=group,
                hit=hit,
                detail_text=detail_text,
                detail_status=detail_status,
                keywords=keyword_cfg,
                target_date=target_date,
            )
        )
        return False

    for source in sources:
        source_id = source["id"]
        coverage[source_id] = {
            "source_id": source_id,
            "source_name": source.get("name", ""),
            "category": source.get("category", ""),
            "province": source.get("province", ""),
            "domain": source.get("domain", ""),
            "queries": 0,
            "search_hits": 0,
            "records": 0,
            "last_status": "not_started",
            "notes": source.get("notes", ""),
        }
        home_html = ""
        home_status = "not_fetched"
        if not args.dry_run and source.get("home_url"):
            try:
                home_html, home_content_type = http_get(source["home_url"], timeout=args.timeout)
                home_status = f"ok:{home_content_type[:60]}"
            except Exception as exc:
                home_status = f"fetch_failed:{type(exc).__name__}"
        for group in groups:
            query = build_search_query(source, group, target_date, keyword_cfg.get("stage_terms", []))
            coverage[source_id]["queries"] += 1
            keyword_coverage[group["id"]]["queries"] += 1
            home_hits: list[SearchHit] = []
            if home_html:
                home_hits = discover_home_hits(
                    source=source,
                    group=group,
                    html_text=home_html,
                    target_date=target_date,
                    keywords=keyword_cfg,
                    max_hits=args.max_results_per_query,
                )
            try:
                if args.dry_run:
                    hits: list[SearchHit] = []
                    search_url = "dry-run"
                else:
                    hits, search_url = search_web(query, args.timeout)
                hits = [h for h in hits if source_allows_url(h.url, source) and not is_noise_hit(h)]
                combined_hits: list[SearchHit] = []
                seen_hit_urls: set[str] = set()
                for hit in [*home_hits, *hits]:
                    key = canonical_url(hit.url)
                    if key in seen_hit_urls:
                        continue
                    seen_hit_urls.add(key)
                    combined_hits.append(hit)
                hits = combined_hits[: args.max_results_per_query]
                coverage[source_id]["search_hits"] += len(hits)
                keyword_coverage[group["id"]]["hits"] += len(hits)
                coverage[source_id]["last_status"] = "searched"
                run_log.append(
                    {
                        "level": "info",
                        "source_id": source_id,
                        "query_group": group["id"],
                        "message": f"{len(hits)} candidate hits; home={len(home_hits)}; home_status={home_status}",
                        "search_url": search_url,
                    }
                )
            except Exception as exc:
                coverage[source_id]["last_status"] = "search_failed"
                run_log.append(
                    {
                        "level": "warning",
                        "source_id": source_id,
                        "query_group": group["id"],
                        "message": f"search_failed: {type(exc).__name__}: {exc}",
                        "search_url": "",
                    }
                )
                if home_hits:
                    hits = home_hits[: args.max_results_per_query]
                    coverage[source_id]["search_hits"] += len(hits)
                    keyword_coverage[group["id"]]["hits"] += len(hits)
                    coverage[source_id]["last_status"] = "home_scanned_search_failed"
                    run_log.append(
                        {
                            "level": "info",
                            "source_id": source_id,
                            "query_group": group["id"],
                            "message": f"{len(hits)} home candidate hits used after search failure; home_status={home_status}",
                            "search_url": source.get("home_url", ""),
                        }
                    )
                else:
                    continue
            for hit in hits:
                process_candidate_hit(source, group, hit)
            if not args.dry_run:
                time.sleep(args.request_delay)

    if args.include_broad_search and not args.dry_run:
        broad_stage_terms = ["招标", "采购", "中标", "成交", "合同公告", "更正"]
        for group in groups:
            for stage_term in broad_stage_terms:
                query = build_broad_daily_search_query(group, target_date, stage_term)
                try:
                    hits, search_url = search_web(query, args.timeout)
                    run_log.append(
                        {
                            "level": "info",
                            "source_id": "broad_web_search",
                            "query_group": group["id"],
                            "message": f"{len(hits)} broad search hits",
                            "search_url": search_url,
                        }
                    )
                except Exception as exc:
                    run_log.append(
                        {
                            "level": "warning",
                            "source_id": "broad_web_search",
                            "query_group": group["id"],
                            "message": f"broad_search_failed: {type(exc).__name__}: {exc}",
                            "search_url": "",
                        }
                    )
                    continue
                accepted_for_query = 0
                for hit in hits:
                    hit_source = find_source_for_url(hit.url, sources_for_url)
                    source_id = hit_source.get("id", "")
                    if source_id not in sources_by_id:
                        continue
                    source = sources_by_id[source_id]
                    if not source_allows_url(hit.url, source) or is_noise_hit(hit):
                        continue
                    canonical = canonical_url(hit.url)
                    if canonical in records_by_url:
                        continue
                    coverage[source_id]["search_hits"] += 1
                    keyword_coverage[group["id"]]["hits"] += 1
                    if process_candidate_hit(source, group, hit):
                        coverage[source_id]["last_status"] = "broad_search_recorded"
                        accepted_for_query += 1
                if accepted_for_query:
                    run_log.append(
                        {
                            "level": "info",
                            "source_id": "broad_web_search",
                            "query_group": group["id"],
                            "message": f"{accepted_for_query} broad records accepted for stage={stage_term}",
                            "search_url": search_url,
                        }
                    )
                time.sleep(args.request_delay)

    records = list(records_by_url.values())
    output_root.mkdir(parents=True, exist_ok=True)
    csv_path = daily_records_path(output_root)
    yifangbao_csv_path = daily_yifangbao_path(output_root)
    xlsx_path = daily_workbook_path(output_root)
    log_path = daily_run_log_path(output_root)
    ledger_rows = append_daily_records(output_root, records)
    yifangbao_rows = yifangbao_export_rows(ledger_rows)
    winner_contact_columns = [
        "project_id",
        "target_date",
        "project_name",
        "stage",
        "buyer_name",
        "winner_name",
        "winner_contact_original",
        "winner_phone_original",
        "final_contact",
        "final_phone",
        "phone_type",
        "contact_source_type",
        "contact_source_url",
        "contact_evidence_snippet",
        "query_status",
        "auth_required_note",
        "confidence",
        "review_status",
        "next_sales_action",
    ]
    contact_rows = []
    for row in records:
        if row.get("winner_name"):
            contact_rows.append(
                {
                    "project_id": row.get("project_id", ""),
                    "target_date": row.get("target_date", ""),
                    "project_name": row.get("project_name", ""),
                    "stage": row.get("stage", ""),
                    "buyer_name": row.get("buyer_name", ""),
                    "winner_name": row.get("winner_name", ""),
                    "winner_contact_original": "",
                    "winner_phone_original": "",
                    "final_contact": "",
                    "final_phone": "",
                    "phone_type": "",
                    "contact_source_type": "",
                    "contact_source_url": "",
                    "contact_evidence_snippet": "",
                    "query_status": "not_started",
                    "auth_required_note": "Use authorized Tianyancha/Aiqicha/Qichacha/account export or official announcement contact fields only.",
                    "confidence": "",
                    "review_status": "needs_manual_check",
                    "next_sales_action": "32 Tender Company Intelligence Agent 补企业画像和联系人；不得把采购人/代理电话当中标公司电话。",
                }
            )
    source_evidence_columns = [
        "source_id",
        "project_id",
        "source_platform",
        "source_category",
        "source_url",
        "evidence_path",
        "collected_at",
        "matched_keywords",
        "detail_fetch_status",
        "review_status",
    ]
    manual_review_rows = [
        row
        for row in records
        if row.get("review_status") == "needs_manual_check" or row.get("deep_dive_status") == "needs_manual_check"
    ]
    sheets = {
        "乙方宝字段": [YIFANGBAO_EXPORT_COLUMNS]
        + [[row.get(col, "") for col in YIFANGBAO_EXPORT_COLUMNS] for row in yifangbao_rows],
        "daily_records": [MASTER_COLUMNS] + [[row.get(col, "") for col in MASTER_COLUMNS] for row in ledger_rows],
        "current_run_records": [MASTER_COLUMNS] + [[row.get(col, "") for col in MASTER_COLUMNS] for row in records],
        "winner_contacts": [winner_contact_columns]
        + [[row.get(col, "") for col in winner_contact_columns] for row in contact_rows],
        "source_evidence": [source_evidence_columns]
        + [[row.get(col, "") for col in source_evidence_columns] for row in records],
        "company_pool_delta": [
            ["company_id", "company_name", "role", "project_id", "source_url", "enrichment_status", "notes"]
        ]
        + [
            [
                hashlib.sha1(row.get("winner_name", "").encode("utf-8")).hexdigest()[:10],
                row.get("winner_name", ""),
                "winner",
                row.get("project_id", ""),
                row.get("source_url", ""),
                "not_started",
                "Generated from daily award/transaction record; requires 32 Tender Company Intelligence Agent verification.",
            ]
            for row in records
            if row.get("winner_name")
        ],
        "competitor_watchlist": [COMPETITOR_COLUMNS]
        + [[row.get(col, "") for col in COMPETITOR_COLUMNS] for row in competitor_rows(competitor_cfg)],
        "manual_review": [MASTER_COLUMNS] + [[row.get(col, "") for col in MASTER_COLUMNS] for row in manual_review_rows],
        "discarded_hits": [DISCARDED_HIT_COLUMNS]
        + [[row.get(col, "") for col in DISCARDED_HIT_COLUMNS] for row in discarded_hits],
        "source_coverage": [
            ["source_id", "source_name", "category", "province", "domain", "queries", "search_hits", "records", "last_status", "notes"]
        ]
        + [
            [
                row.get("source_id", ""),
                row.get("source_name", ""),
                row.get("category", ""),
                row.get("province", ""),
                row.get("domain", ""),
                row.get("queries", ""),
                row.get("search_hits", ""),
                row.get("records", ""),
                row.get("last_status", ""),
                row.get("notes", ""),
            ]
            for row in coverage.values()
        ],
        "keyword_coverage": [["query_group", "keywords", "queries", "hits"]]
        + [[row["query_group"], row["keywords"], row["queries"], row["hits"]] for row in keyword_coverage.values()],
        "agent_handoff": [
            ["order", "agent", "responsibility", "daily_output"],
            [1, "24 Tender Intelligence Orchestrator", "run gate, date range, acceptance", "run_log, review flags"],
            [2, "25 Tender Source Discovery", "source registry and query coverage", "source_coverage"],
            [3, "26 Tender Document Intelligence", "raw html/pdf evidence capture", "evidence_path"],
            [4, "27 Tender Entity Extraction", "project, buyer, winner, date, amount", "daily_records"],
            [5, "28-35 Downstream Agents", "deep-dive only for high-relevance records", "dimension workbooks / weekly analysis"],
        ],
        "run_log": [["level", "source_id", "query_group", "message", "search_url"]]
        + [[row.get("level", ""), row.get("source_id", ""), row.get("query_group", ""), row.get("message", ""), row.get("search_url", "")] for row in run_log],
    }
    write_xlsx(xlsx_path, sheets)
    log_payload = {
        "target_date": target_date.isoformat(),
        "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
        "record_count": len(records),
        "source_count": len(sources),
        "query_group_count": len(groups),
        "competitor_count": len(competitor_cfg.get("companies", [])),
        "include_broad_search": args.include_broad_search,
        "xlsx_path": str(xlsx_path),
        "csv_path": str(csv_path),
        "yifangbao_fields_csv_path": str(yifangbao_csv_path),
        "run_log": run_log,
        "discarded_hits": discarded_hits,
        "source_coverage": list(coverage.values()),
        "keyword_coverage": list(keyword_coverage.values()),
    }
    log_path.write_text(json.dumps(log_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    master_outputs = rebuild_master_outputs(output_root, competitor_cfg)
    log_payload["master_outputs"] = master_outputs
    log_path.write_text(json.dumps(log_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "target_date": target_date.isoformat(),
        "records": len(records),
        "xlsx_path": str(xlsx_path),
        "csv_path": str(csv_path),
        "yifangbao_fields_csv_path": str(yifangbao_csv_path),
        "log_path": str(log_path),
        "master_xlsx_path": master_outputs["xlsx_path"],
        "master_csv_path": master_outputs["csv_path"],
        "master_log_path": master_outputs["log_path"],
        "master_unique_records": master_outputs["unique_record_count"],
        "master_observations": master_outputs["observation_count"],
    }


def collect_range(args: argparse.Namespace) -> dict[str, Any]:
    start_date = dt.date.fromisoformat(args.start_date)
    end_date = dt.date.fromisoformat(args.end_date)
    days = date_span(start_date, end_date)
    windows = month_windows(start_date, end_date)
    range_dir = Path(args.range_output_root) / f"{start_date.isoformat()}_to_{end_date.isoformat()}"
    range_dir.mkdir(parents=True, exist_ok=True)
    basename = f"smart_canteen_tender_range_{start_date.isoformat()}_to_{end_date.isoformat()}"
    range_csv_path = range_dir / f"{basename}.csv"
    range_xlsx_path = range_dir / f"{basename}.xlsx"
    range_log_path = range_dir / f"{basename}_run_log.json"

    source_cfg = load_json(Path(args.sources))
    keyword_cfg = load_json(Path(args.keywords))
    competitor_cfg = load_json_if_exists(Path(args.competitors))
    raw_root = Path(args.raw_root)
    sources = filter_sources(source_cfg.get("sources", []), args.source_ids, args.max_sources)
    groups = [g for g in keyword_cfg.get("query_groups", []) if g.get("enabled", True)]
    if args.max_query_groups:
        groups = groups[: args.max_query_groups]

    run_log: list[dict[str, Any]] = []
    records_by_url: dict[str, dict[str, Any]] = {}
    source_summary: dict[str, dict[str, Any]] = {
        source["id"]: {
            "source_id": source["id"],
            "source_name": source.get("name", ""),
            "category": source.get("category", ""),
            "province": source.get("province", ""),
            "domain": source.get("domain", ""),
            "queries": 0,
            "search_hits": 0,
            "records": 0,
            "failed_queries": 0,
            "latest_status": "not_started",
            "notes": source.get("notes", ""),
        }
        for source in sources
    }
    keyword_summary: dict[str, dict[str, Any]] = {
        group["id"]: {"query_group": group["id"], "keywords": "；".join(group.get("keywords", [])), "queries": 0, "hits": 0}
        for group in groups
    }
    warnings: list[dict[str, Any]] = []

    for source in sources:
        source_id = source["id"]
        for group in groups:
            for window_start, window_end in windows:
                query = build_range_search_query(source, group, window_start, keyword_cfg.get("stage_terms", []))
                source_summary[source_id]["queries"] += 1
                keyword_summary[group["id"]]["queries"] += 1
                try:
                    if args.dry_run:
                        hits: list[SearchHit] = []
                        search_url = "dry-run"
                    else:
                        hits, search_url = search_web(query, args.timeout)
                    hits = [h for h in hits if source_allows_url(h.url, source) and not is_noise_hit(h)]
                    hits = hits[: args.max_results_per_query]
                    source_summary[source_id]["search_hits"] += len(hits)
                    keyword_summary[group["id"]]["hits"] += len(hits)
                    source_summary[source_id]["latest_status"] = "searched"
                    run_log.append(
                        {
                            "level": "info",
                            "source_id": source_id,
                            "query_group": group["id"],
                            "window_start": window_start.isoformat(),
                            "window_end": window_end.isoformat(),
                            "message": f"{len(hits)} search hits",
                            "search_url": search_url,
                        }
                    )
                except Exception as exc:
                    source_summary[source_id]["failed_queries"] += 1
                    source_summary[source_id]["latest_status"] = "search_failed"
                    warning = {
                        "level": "warning",
                        "source_id": source_id,
                        "query_group": group["id"],
                        "window_start": window_start.isoformat(),
                        "window_end": window_end.isoformat(),
                        "message": f"search_failed: {type(exc).__name__}: {exc}",
                        "search_url": "",
                    }
                    run_log.append(warning)
                    warnings.append(warning)
                    continue
                for hit in hits:
                    canonical = canonical_url(hit.url)
                    if canonical in records_by_url:
                        continue
                    detail_text = ""
                    detail_status = "not_fetched"
                    detail_html = ""
                    try:
                        detail_html, content_type = http_get(hit.url, timeout=args.timeout)
                        detail_text = html_to_text(detail_html)
                        detail_status = f"ok:{content_type[:60]}"
                        time.sleep(args.request_delay)
                    except Exception as exc:
                        detail_status = f"fetch_failed:{type(exc).__name__}"
                    record = build_record(
                        source=source,
                        group=group,
                        hit=hit,
                        detail_text=detail_text,
                        evidence_path=None,
                        detail_status=detail_status,
                        keywords=keyword_cfg,
                        competitors=competitor_cfg,
                        target_date=None,
                        range_start=start_date,
                        range_end=end_date,
                    )
                    if record:
                        if detail_html:
                            evidence_path = save_raw_html(raw_root, window_start, source_id, hit.url, detail_html)
                            record["evidence_path"] = str(evidence_path.relative_to(REPO_ROOT))
                        records_by_url[canonical] = record
                        source_summary[source_id]["records"] += 1
                if not args.dry_run:
                    time.sleep(args.request_delay)

    if args.include_broad_search:
        for group in groups:
            for window_start, window_end in windows:
                for stage_term in ["招标", "中标"]:
                    query = build_broad_range_search_query(group, window_start, stage_term)
                    try:
                        if args.dry_run:
                            hits = []
                            search_url = "dry-run"
                        else:
                            hits, search_url = search_web(query, args.timeout)
                        hits = [h for h in hits if not is_noise_hit(h)]
                        hits = hits[: args.max_results_per_query]
                        run_log.append(
                            {
                                "level": "info",
                                "source_id": "broad_web_search",
                                "query_group": group["id"],
                                "window_start": window_start.isoformat(),
                                "window_end": window_end.isoformat(),
                                "message": f"{len(hits)} broad search hits",
                                "search_url": search_url,
                            }
                        )
                    except Exception as exc:
                        warning = {
                            "level": "warning",
                            "source_id": "broad_web_search",
                            "query_group": group["id"],
                            "window_start": window_start.isoformat(),
                            "window_end": window_end.isoformat(),
                            "message": f"broad_search_failed: {type(exc).__name__}: {exc}",
                            "search_url": "",
                        }
                        run_log.append(warning)
                        warnings.append(warning)
                        continue
                    for hit in hits:
                        canonical = canonical_url(hit.url)
                        if canonical in records_by_url:
                            continue
                        hit_source = find_source_for_url(hit.url, sources)
                        source_id = hit_source["id"]
                        detail_text = ""
                        detail_status = "not_fetched"
                        detail_html = ""
                        try:
                            detail_html, content_type = http_get(hit.url, timeout=args.timeout)
                            detail_text = html_to_text(detail_html)
                            detail_status = f"ok:{content_type[:60]}"
                            time.sleep(args.request_delay)
                        except Exception as exc:
                            detail_status = f"fetch_failed:{type(exc).__name__}"
                        record = build_record(
                            source=hit_source,
                            group=group,
                            hit=hit,
                            detail_text=detail_text,
                            evidence_path=None,
                            detail_status=detail_status,
                            keywords=keyword_cfg,
                            competitors=competitor_cfg,
                            target_date=None,
                            range_start=start_date,
                            range_end=end_date,
                        )
                        if record:
                            if source_id not in source_summary:
                                source_summary[source_id] = {
                                    "source_id": source_id,
                                    "source_name": hit_source.get("name", ""),
                                    "category": hit_source.get("category", ""),
                                    "province": hit_source.get("province", ""),
                                    "domain": hit_source.get("domain", ""),
                                    "queries": 0,
                                    "search_hits": 0,
                                    "records": 0,
                                    "failed_queries": 0,
                                    "latest_status": "searched",
                                    "notes": hit_source.get("notes", ""),
                                }
                            source_summary[source_id]["search_hits"] += 1
                            if detail_html:
                                evidence_path = save_raw_html(raw_root, window_start, source_id, hit.url, detail_html)
                                record["evidence_path"] = str(evidence_path.relative_to(REPO_ROOT))
                            records_by_url[canonical] = record
                            source_summary[source_id]["records"] += 1
                    if not args.dry_run:
                        time.sleep(args.request_delay)

    seed_cfg = load_json_if_exists(Path(args.seed_urls)) if args.seed_urls else {}
    seed_source_by_id = {source.get("id"): source for source in source_cfg.get("sources", [])}
    seed_rows = [row for row in seed_cfg.get("urls", []) if row.get("enabled", True)]
    if seed_rows and groups:
        group_by_id = {group.get("id"): group for group in groups}
        default_group = groups[0]
        for seed in seed_rows:
            seed_url = seed.get("url", "")
            if not seed_url:
                continue
            canonical = canonical_url(seed_url)
            if canonical in records_by_url:
                continue
            group = group_by_id.get(seed.get("query_group", ""), default_group)
            hit = SearchHit(title=seed.get("title", seed_url), url=seed_url, snippet=seed.get("snippet", ""))
            hit_source = seed_source_by_id.get(seed.get("source_id", "")) or find_source_for_url(seed_url, source_cfg.get("sources", []))
            source_id = hit_source["id"]
            detail_text = ""
            detail_status = "not_fetched"
            detail_html = ""
            try:
                detail_html, content_type = http_get(seed_url, timeout=args.timeout)
                detail_text = html_to_text(detail_html)
                detail_status = f"ok:{content_type[:60]}"
                time.sleep(args.request_delay)
            except Exception as exc:
                detail_status = f"fetch_failed:{type(exc).__name__}"
            record = build_record(
                source=hit_source,
                group=group,
                hit=hit,
                detail_text=detail_text,
                evidence_path=None,
                detail_status=detail_status,
                keywords=keyword_cfg,
                competitors=competitor_cfg,
                target_date=None,
                range_start=start_date,
                range_end=end_date,
            )
            if record:
                if source_id not in source_summary:
                    source_summary[source_id] = {
                        "source_id": source_id,
                        "source_name": hit_source.get("name", ""),
                        "category": hit_source.get("category", ""),
                        "province": hit_source.get("province", ""),
                        "domain": hit_source.get("domain", ""),
                        "queries": 0,
                        "search_hits": 0,
                        "records": 0,
                        "failed_queries": 0,
                        "latest_status": "seeded",
                        "notes": hit_source.get("notes", ""),
                    }
                source_summary[source_id]["search_hits"] += 1
                source_summary[source_id]["records"] += 1
                if detail_html:
                    evidence_date = dt.date.fromisoformat(record["target_date"])
                    evidence_path = save_raw_html(raw_root, evidence_date, source_id, seed_url, detail_html)
                    record["evidence_path"] = str(evidence_path.relative_to(REPO_ROOT))
                record["notes"] = f"{record.get('notes', '')}; seeded_url={seed.get('id', '')}".strip("; ")
                records_by_url[canonical] = record
                run_log.append(
                    {
                        "level": "info",
                        "source_id": source_id,
                        "query_group": group.get("id", ""),
                        "window_start": start_date.isoformat(),
                        "window_end": end_date.isoformat(),
                        "message": f"seed accepted: {seed.get('id', seed_url)}",
                        "search_url": seed_url,
                    }
                )

    records = list(records_by_url.values())
    write_csv(range_csv_path, records, MASTER_COLUMNS)
    date_counts = {day.isoformat(): 0 for day in days}
    for row in records:
        if row.get("target_date") in date_counts:
            date_counts[row["target_date"]] += 1
    competitor_hit_rows = [
        [
            row.get("target_date", ""),
            row.get("project_id", ""),
            row.get("project_name", ""),
            row.get("stage", ""),
            row.get("competitor_flags", ""),
            row.get("source_platform", ""),
            row.get("source_url", ""),
            row.get("review_status", ""),
        ]
        for row in records
        if row.get("competitor_flags")
    ]
    sheets = {
        "range_records": [MASTER_COLUMNS] + [[row.get(col, "") for col in MASTER_COLUMNS] for row in records],
        "date_summary": [
            ["target_date", "record_count"]
        ]
        + [[target_date, count] for target_date, count in date_counts.items()],
        "source_summary": [
            ["source_id", "source_name", "category", "province", "domain", "queries", "search_hits", "records", "failed_queries", "latest_status", "notes"]
        ]
        + [
            [
                row.get("source_id", ""),
                row.get("source_name", ""),
                row.get("category", ""),
                row.get("province", ""),
                row.get("domain", ""),
                row.get("queries", ""),
                row.get("search_hits", ""),
                row.get("records", ""),
                row.get("failed_queries", ""),
                row.get("latest_status", ""),
                row.get("notes", ""),
            ]
            for row in source_summary.values()
        ],
        "keyword_summary": [["query_group", "keywords", "queries", "hits"]]
        + [
            [row.get("query_group", ""), row.get("keywords", ""), row.get("queries", ""), row.get("hits", "")]
            for row in keyword_summary.values()
        ],
        "competitor_watchlist": [COMPETITOR_COLUMNS]
        + [[row.get(col, "") for col in COMPETITOR_COLUMNS] for row in competitor_rows(competitor_cfg)],
        "competitor_hits": [
            ["target_date", "project_id", "project_name", "stage", "competitor_flags", "source_platform", "source_url", "review_status"]
        ]
        + competitor_hit_rows,
        "run_log": [["field", "value"]]
        + [
            ["start_date", start_date.isoformat()],
            ["end_date", end_date.isoformat()],
            ["date_count", len(days)],
            ["month_window_count", len(windows)],
            ["record_count", len(records)],
            ["source_limit", args.max_sources],
            ["query_group_limit", args.max_query_groups],
            ["max_results_per_query", args.max_results_per_query],
            ["competitor_count", len(competitor_cfg.get("companies", []))],
            ["include_broad_search", args.include_broad_search],
            ["seed_url_count", len(seed_rows)],
            ["warning_count", len(warnings)],
        ],
    }
    write_xlsx(range_xlsx_path, sheets)
    range_log_path.write_text(
        json.dumps(
            {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
                "date_count": len(days),
                "month_window_count": len(windows),
                "record_count": len(records),
                "source_limit": args.max_sources,
                "query_group_limit": args.max_query_groups,
                "max_results_per_query": args.max_results_per_query,
                "competitor_count": len(competitor_cfg.get("companies", [])),
                "include_broad_search": args.include_broad_search,
                "seed_url_count": len(seed_rows),
                "xlsx_path": str(range_xlsx_path),
                "csv_path": str(range_csv_path),
                "query_count": sum(row.get("queries", 0) for row in source_summary.values()),
                "source_summary": list(source_summary.values()),
                "keyword_summary": list(keyword_summary.values()),
                "run_log": run_log[:1000],
                "warnings": warnings[:500],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "dates": len(days),
        "month_windows": len(windows),
        "records": len(records),
        "xlsx_path": str(range_xlsx_path),
        "csv_path": str(range_csv_path),
        "log_path": str(range_log_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collect smart-canteen tender signals and export xlsx/csv.")
    parser.add_argument("--target-date", help="Target publication date, YYYY-MM-DD. Defaults to yesterday in Asia/Shanghai.")
    parser.add_argument("--start-date", help="Range start publication date, YYYY-MM-DD.")
    parser.add_argument("--end-date", help="Range end publication date, YYYY-MM-DD.")
    parser.add_argument("--sources", default=str(DEFAULT_SOURCE_CONFIG), help="Source registry JSON.")
    parser.add_argument("--keywords", default=str(DEFAULT_KEYWORD_CONFIG), help="Keyword registry JSON.")
    parser.add_argument("--competitors", default=str(DEFAULT_COMPETITOR_CONFIG), help="Competitor watchlist JSON.")
    parser.add_argument("--seed-urls", default="", help="Optional seed URL JSON for range experiments; daily automation leaves this empty.")
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT), help="Output root directory.")
    parser.add_argument("--range-output-root", default=str(DEFAULT_RANGE_OUTPUT_ROOT), help="Range output root directory.")
    parser.add_argument("--raw-root", default=str(DEFAULT_RAW_ROOT), help="Raw evidence root directory.")
    parser.add_argument("--source-ids", default="", help="Comma-separated source ids to include; default includes all enabled sources.")
    parser.add_argument("--max-sources", type=int, default=0, help="Limit sources for validation; 0 means all.")
    parser.add_argument("--max-query-groups", type=int, default=0, help="Limit query groups for validation; 0 means all.")
    parser.add_argument("--max-results-per-query", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=12)
    parser.add_argument("--request-delay", type=float, default=0.8)
    parser.add_argument("--include-broad-search", action="store_true", help="Add non-site web search and map discovered domains back to configured sources.")
    parser.add_argument("--dry-run", action="store_true", help="Validate config and write empty workbook without network calls.")
    parser.add_argument("--rebuild-master-only", action="store_true", help="Rebuild cumulative master workbook/CSV from existing daily run outputs without network collection.")
    parser.add_argument("--import-historical-tender-file", default="", help="Import a local 2023-2025 historical tender Excel export into the cumulative master store.")
    args = parser.parse_args(argv)
    if args.import_historical_tender_file:
        competitor_cfg = load_json_if_exists(Path(args.competitors))
        result = import_historical_tender_file(Path(args.import_historical_tender_file), Path(args.output_root), competitor_cfg)
    elif args.rebuild_master_only:
        competitor_cfg = load_json_if_exists(Path(args.competitors))
        result = rebuild_master_outputs(Path(args.output_root), competitor_cfg)
    elif args.start_date or args.end_date:
        if not args.start_date or not args.end_date:
            parser.error("--start-date and --end-date must be provided together")
        result = collect_range(args)
    else:
        result = collect(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
