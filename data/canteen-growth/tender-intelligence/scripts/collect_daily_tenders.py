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
DEFAULT_OUTPUT_ROOT = WORKSPACE_ROOT / "runs" / "daily"
DEFAULT_RANGE_OUTPUT_ROOT = WORKSPACE_ROOT / "runs" / "range"
DEFAULT_RAW_ROOT = WORKSPACE_ROOT / "raw" / "daily"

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
    stage_clause = " OR ".join(f'"{term}"' for term in stage_terms[:8])
    zh_date = f"{target_date.year}年{target_date.month}月{target_date.day}日"
    return f"site:{domain} ({keyword_clause}) ({stage_clause}) ({target_date.isoformat()} OR {zh_date})"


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
    stage_clause = " OR ".join(f'"{term}"' for term in stage_terms[:8])
    zh_month = f"{window_start.year}年{window_start.month}月"
    zh_month_padded = f"{window_start.year}年{window_start.month:02d}月"
    iso_month = f"{window_start.year}-{window_start.month:02d}"
    return f"site:{domain} ({keyword_clause}) ({stage_clause}) ({iso_month} OR {zh_month} OR {zh_month_padded})"


def build_broad_range_search_query(group: dict[str, Any], window_start: dt.date, stage_term: str) -> str:
    keywords = group.get("keywords", [])
    keyword = keywords[0] if keywords else "智慧食堂"
    zh_month = f"{window_start.year}年{window_start.month}月"
    return f"{keyword} {stage_term} {zh_month}"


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
            target_date.isoformat(),
            target_date.strftime("%Y/%m/%d"),
            f"{target_date.year}年{target_date.month}月{target_date.day}日",
            f"{target_date.year}年{target_date.month:02d}月{target_date.day:02d}日",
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


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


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
        for group in groups:
            query = build_search_query(source, group, target_date, keyword_cfg.get("stage_terms", []))
            coverage[source_id]["queries"] += 1
            keyword_coverage[group["id"]]["queries"] += 1
            try:
                if args.dry_run:
                    hits: list[SearchHit] = []
                    search_url = "dry-run"
                else:
                    hits, search_url = search_web(query, args.timeout)
                hits = [h for h in hits if same_domain_or_subdomain(h.url, source.get("domain", ""))]
                hits = hits[: args.max_results_per_query]
                coverage[source_id]["search_hits"] += len(hits)
                keyword_coverage[group["id"]]["hits"] += len(hits)
                coverage[source_id]["last_status"] = "searched"
                run_log.append(
                    {
                        "level": "info",
                        "source_id": source_id,
                        "query_group": group["id"],
                        "message": f"{len(hits)} search hits",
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
                continue
            for hit in hits:
                if is_noise_hit(hit):
                    continue
                canonical = canonical_url(hit.url)
                if canonical in records_by_url:
                    continue
                detail_text = ""
                evidence_path: Path | None = None
                detail_status = "not_fetched"
                try:
                    detail_html, content_type = http_get(hit.url, timeout=args.timeout)
                    evidence_path = save_raw_html(raw_root, target_date, source_id, hit.url, detail_html)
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
                    evidence_path=evidence_path,
                    detail_status=detail_status,
                    keywords=keyword_cfg,
                    competitors=competitor_cfg,
                    target_date=target_date,
                )
                if record:
                    records_by_url[canonical] = record
                    coverage[source_id]["records"] += 1
            if not args.dry_run:
                time.sleep(args.request_delay)

    records = list(records_by_url.values())
    run_dir = output_root / target_date.isoformat()
    run_dir.mkdir(parents=True, exist_ok=True)
    basename = f"smart_canteen_tender_daily_{target_date.isoformat()}"
    csv_path = run_dir / f"{basename}.csv"
    xlsx_path = run_dir / f"{basename}.xlsx"
    log_path = run_dir / f"{basename}_run_log.json"
    write_csv(csv_path, records, MASTER_COLUMNS)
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
        "daily_records": [MASTER_COLUMNS] + [[row.get(col, "") for col in MASTER_COLUMNS] for row in records],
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
    log_path.write_text(
        json.dumps(
            {
                "target_date": target_date.isoformat(),
                "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
                "record_count": len(records),
                "source_count": len(sources),
                "query_group_count": len(groups),
                "competitor_count": len(competitor_cfg.get("companies", [])),
                "xlsx_path": str(xlsx_path),
                "csv_path": str(csv_path),
                "run_log": run_log,
                "source_coverage": list(coverage.values()),
                "keyword_coverage": list(keyword_coverage.values()),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "target_date": target_date.isoformat(),
        "records": len(records),
        "xlsx_path": str(xlsx_path),
        "csv_path": str(csv_path),
        "log_path": str(log_path),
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
                    hits = [h for h in hits if same_domain_or_subdomain(h.url, source.get("domain", ""))]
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
                    if is_noise_hit(hit):
                        continue
                    canonical = canonical_url(hit.url)
                    if canonical in records_by_url:
                        continue
                    detail_text = ""
                    evidence_path: Path | None = None
                    detail_status = "not_fetched"
                    try:
                        detail_html, content_type = http_get(hit.url, timeout=args.timeout)
                        evidence_path = save_raw_html(raw_root, window_start, source_id, hit.url, detail_html)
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
                        evidence_path=evidence_path,
                        detail_status=detail_status,
                        keywords=keyword_cfg,
                        competitors=competitor_cfg,
                        target_date=None,
                        range_start=start_date,
                        range_end=end_date,
                    )
                    if record:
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
                        detail_text = ""
                        evidence_path: Path | None = None
                        detail_status = "not_fetched"
                        try:
                            detail_html, content_type = http_get(hit.url, timeout=args.timeout)
                            evidence_path = save_raw_html(raw_root, window_start, source_id, hit.url, detail_html)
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
                            evidence_path=evidence_path,
                            detail_status=detail_status,
                            keywords=keyword_cfg,
                            competitors=competitor_cfg,
                            target_date=None,
                            range_start=start_date,
                            range_end=end_date,
                        )
                        if record:
                            records_by_url[canonical] = record
                            source_summary[source_id]["records"] += 1
                    if not args.dry_run:
                        time.sleep(args.request_delay)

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
    parser.add_argument("--output-root", default=str(DEFAULT_OUTPUT_ROOT), help="Output root directory.")
    parser.add_argument("--range-output-root", default=str(DEFAULT_RANGE_OUTPUT_ROOT), help="Range output root directory.")
    parser.add_argument("--raw-root", default=str(DEFAULT_RAW_ROOT), help="Raw evidence root directory.")
    parser.add_argument("--source-ids", default="", help="Comma-separated source ids to include; default includes all enabled sources.")
    parser.add_argument("--max-sources", type=int, default=0, help="Limit sources for validation; 0 means all.")
    parser.add_argument("--max-query-groups", type=int, default=0, help="Limit query groups for validation; 0 means all.")
    parser.add_argument("--max-results-per-query", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=12)
    parser.add_argument("--request-delay", type=float, default=0.8)
    parser.add_argument("--include-broad-search", action="store_true", help="Range mode only: add non-site web search and map discovered domains back to sources.")
    parser.add_argument("--dry-run", action="store_true", help="Validate config and write empty workbook without network calls.")
    args = parser.parse_args(argv)
    if args.start_date or args.end_date:
        if not args.start_date or not args.end_date:
            parser.error("--start-date and --end-date must be provided together")
        result = collect_range(args)
    else:
        result = collect(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
