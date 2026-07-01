#!/usr/bin/env python3
"""Verify recent trend report rows against public source/search evidence.

This script does not bypass login, CAPTCHA, paywalls, or WAF. It uses public
search-result metadata to discover candidate source URLs, then fetches candidate
pages when they are publicly reachable.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import time
import urllib.parse
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
DELIVERABLE = ROOT / "deliverables" / "latest"
INPUT = DELIVERABLE / "process" / "unified_analysis" / "unified_tender_raw.csv"
OUTPUT_ROOT = ROOT / "runs" / "recent_trend_source_verification"
PROCESS = DELIVERABLE / "process" / "recent_trend_source_verification"
TRACE = DELIVERABLE / "trace" / "recent_trend_source_verification"

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125 Safari/537.36"
SMART_LEVELS = {"strong", "medium"}

AGGREGATOR_DOMAINS = [
    "qianlima.com",
    "yfbzb.com",
    "bidcenter.com.cn",
    "bidizhaobiao.com",
    "chinabidding.cn",
    "chinabidding.com.cn",
    "zhaobiao.cn",
    "zbytb.com",
    "bidchance.com",
    "ctbpsp.com",
    "bibenet.com",
    "zhaobiaoziyuan.com",
    "bidradar.com.cn",
    "baidu.com",
    "baijiahao.baidu.com",
]

TRUSTED_HINTS = [
    ".gov.cn",
    ".edu.cn",
    "ccgp.gov.cn",
    "ggzy.gov.cn",
    "cebpubservice.com",
    "cfcpn.com",
    "jszbtb.com",
    "ibuy.ccb.com",
    "boc.cn",
    "bankofchina.com",
    "abchina.com",
    "psbc.com",
    "cmbchina.com",
    "chinatelecom.com.cn",
    "chinaunicombidding.cn",
    "chinapsp.cn",
    "plap.cn",
    "yuncaitong.cn",
]


def parse_date(value: str) -> date | None:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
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


def clean(text: Any) -> str:
    text = html.unescape(str(text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize(text: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", clean(text)).lower()


def domain(url: str) -> str:
    return urllib.parse.urlparse(url).netloc.lower()


def is_aggregator(url: str) -> bool:
    d = domain(url)
    return any(x in d for x in AGGREGATOR_DOMAINS)


def is_trusted(url: str) -> bool:
    d = domain(url)
    return any(x in d for x in TRUSTED_HINTS)


def extract_urls(text: str) -> list[str]:
    urls: list[str] = []
    for raw in re.findall(r"https?://[^；\s]+", clean(text)):
        url = raw.rstrip("。），),]")
        if url and url not in urls:
            urls.append(url)
    return urls


def direct_candidates(row: dict[str, str]) -> list[dict[str, str]]:
    candidates: list[dict[str, str]] = []
    for field in ["原始候选链接", "源站/聚合链接"]:
        for url in extract_urls(row.get(field, "")):
            candidates.append(
                {
                    "title": f"{field}候选",
                    "url": url,
                    "snippet": "已有原始表候选链接，优先回源验证。",
                    "discovery_method": "existing_candidate_url",
                }
            )
    deduped: list[dict[str, str]] = []
    seen: set[str] = set()
    for cand in candidates:
        url = cand["url"]
        if url in seen:
            continue
        seen.add(url)
        deduped.append(cand)
    return deduped


def row_text(row: dict[str, str]) -> str:
    return " ".join(
        row.get(k, "")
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


EDU_AUTH_RE = re.compile(r"教委|教育局|教育体育局|教体局|教育保障|教育委员会|教育事业|教育服务|教育装备")
COMPANY_PATTERNS = {
    "满客宝/正奇晟业": re.compile(r"满客宝|正奇晟业"),
    "雄伟科技/智盘": re.compile(r"雄伟|智盘|杭州雄伟"),
    "南京小牛": re.compile(r"南京小牛|小牛智能|小牛"),
    "阳光智园": re.compile(r"阳光智园"),
}


def row_scopes(row: dict[str, str]) -> list[str]:
    scopes = []
    if row.get("智慧食堂相关性") in SMART_LEVELS:
        scopes.append("smart_main")
        if row.get("省") == "北京":
            scopes.append("beijing")
        if row.get("省") == "江苏":
            scopes.append("jiangsu")
        if EDU_AUTH_RE.search(row_text(row)):
            scopes.append("edu_authority")
    text = row_text(row)
    for name, pattern in COMPANY_PATTERNS.items():
        if pattern.search(text):
            scopes.append("company:" + name)
    return scopes


def window_for_date(d: date, current_start: date, latest: date) -> str:
    previous_start = add_months(current_start, -6)
    previous_end = current_start - timedelta(days=1)
    yoy_start = add_months(current_start, -12)
    yoy_end = add_months(latest, -12)
    if current_start <= d <= latest:
        return "current"
    if previous_start <= d <= previous_end:
        return "previous"
    if yoy_start <= d <= yoy_end:
        return "yoy"
    return ""


def meaningful_terms(title: str, buyer: str) -> list[str]:
    text = clean(title)
    text = re.sub(r"[（）()【】\\[\\]《》“”\"']", " ", text)
    parts = re.split(r"[\\s,，。；;、:：/\\-—_]+", text)
    stop = {"项目", "招标公告", "中标公告", "成交公告", "结果公告", "采购项目", "公开招标", "竞争性磋商", "关于", "的"}
    terms = []
    for part in parts:
        part = clean(part)
        if len(part) >= 4 and part not in stop:
            terms.append(part)
    buyer = clean(buyer)
    if len(buyer) >= 4:
        terms.append(buyer)
    # Prefer distinctive terms.
    terms = sorted(set(terms), key=len, reverse=True)
    return terms[:10]


def search_baidu(query: str, timeout: float) -> list[dict[str, str]]:
    url = "http://www.baidu.com/s"
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9"}
    r = requests.get(url, params={"wd": query}, headers=headers, timeout=timeout)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    results = []
    for div in soup.select("div.c-container, div.result"):
        title = div.get_text(" ", strip=True)
        h3 = div.select_one("h3")
        if h3:
            title = h3.get_text(" ", strip=True)
        mu = div.get("mu") or ""
        link = ""
        a = div.select_one("h3 a, a")
        if a:
            link = a.get("href", "")
        snippet = div.get_text(" ", strip=True)[:700]
        if mu or link:
            results.append({"title": title[:220], "url": mu or link, "snippet": snippet, "discovery_method": "baidu_search"})
    return results[:8]


def fetch_text(url: str, timeout: float, max_bytes: int) -> tuple[str, str, str, bytes]:
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "zh-CN,zh;q=0.9"}
    try:
        r = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True, stream=True)
        chunks = []
        total = 0
        for chunk in r.iter_content(65536):
            if not chunk:
                continue
            chunks.append(chunk)
            total += len(chunk)
            if total > max_bytes:
                break
        body = b"".join(chunks)
        encoding = r.encoding or "utf-8"
        text = body.decode(encoding, errors="ignore")
        soup = BeautifulSoup(text, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg"]):
            tag.extract()
        plain = clean(soup.get_text(" "))
        title = clean(soup.title.get_text(" ")) if soup.title else ""
        return f"http_{r.status_code}", r.url, title + " " + plain[:5000], body
    except Exception as exc:
        return f"error:{type(exc).__name__}", url, "", b""


def score_candidate(row: dict[str, str], candidate: dict[str, str], page_text: str) -> tuple[str, int, str]:
    title = row.get("项目名称", "")
    buyer = row.get("需求方", "")
    haystack = normalize(" ".join([candidate.get("title", ""), candidate.get("snippet", ""), page_text]))
    title_norm = normalize(title)
    buyer_norm = normalize(buyer)
    terms = meaningful_terms(title, buyer)
    matched = [t for t in terms if normalize(t) and normalize(t) in haystack]
    score = 0
    if title_norm and title_norm in haystack:
        score += 8
    score += min(6, len(matched))
    if buyer_norm and buyer_norm in haystack:
        score += 3
    if row.get("发布日期", "")[:7].replace("-", "") in haystack or row.get("发布日期", "")[:4] in haystack:
        score += 1
    if is_trusted(candidate.get("url", "")):
        score += 3
    if is_aggregator(candidate.get("url", "")):
        score -= 2
    reason = "；".join(matched[:5])
    if score >= 9 and is_trusted(candidate.get("url", "")):
        return "verified_trusted_source", score, reason
    if score >= 8 and not is_aggregator(candidate.get("url", "")):
        return "verified_public_source", score, reason
    if score >= 5:
        return "candidate_needs_manual_review", score, reason
    return "not_matched", score, reason


def load_rows() -> tuple[list[dict[str, str]], dict[str, Any]]:
    all_rows = []
    with INPUT.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            d = parse_date(row.get("发布日期", ""))
            if not d:
                continue
            row["_date"] = str(d)
            all_rows.append(row)
    latest = max(parse_date(r["发布日期"]) for r in all_rows if parse_date(r["发布日期"]))
    assert latest
    current_start = add_months(latest, -6) + timedelta(days=1)
    windows = {
        "current": {"start": str(current_start), "end": str(latest)},
        "previous": {"start": str(add_months(current_start, -6)), "end": str(current_start - timedelta(days=1))},
        "yoy": {"start": str(add_months(current_start, -12)), "end": str(add_months(latest, -12))},
    }
    targets = []
    for row in all_rows:
        d = parse_date(row.get("发布日期", ""))
        if not d:
            continue
        win = window_for_date(d, current_start, latest)
        scopes = row_scopes(row)
        if win and scopes:
            row["_analysis_window"] = win
            row["_analysis_scopes"] = "；".join(scopes)
            targets.append(row)
    return targets, {"latest": str(latest), "windows": windows, "target_count": len(targets)}


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--timeout", type=float, default=8)
    parser.add_argument("--delay", type=float, default=0.2)
    parser.add_argument("--max-results", type=int, default=6)
    parser.add_argument("--max-bytes", type=int, default=800_000)
    args = parser.parse_args()

    run_dir = OUTPUT_ROOT / datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    page_dir = run_dir / "verified_pages"
    page_dir.mkdir(parents=True, exist_ok=True)
    targets, meta = load_rows()
    if args.limit:
        targets = targets[: args.limit]

    rows_out: list[dict[str, Any]] = []
    candidate_out: list[dict[str, Any]] = []
    cache: dict[str, list[dict[str, str]]] = {}
    fetch_cache: dict[str, tuple[str, str, str, str]] = {}
    for idx, row in enumerate(targets, start=1):
        title = row.get("项目名称", "")
        buyer = row.get("需求方", "")
        query = f"{title} {buyer}".strip()
        print(f"[{idx}/{len(targets)}] {title[:60]}", flush=True)
        existing_grade = row.get("证据等级", "")
        best_status = ""
        best_url = ""
        best_title = ""
        best_score = -999
        best_reason = ""
        best_fetch_status = ""
        best_local_path = ""
        result_error = ""
        if existing_grade.startswith("A-"):
            best_status = "already_a_grade_in_local_evidence"
            best_url = row.get("原始候选链接", "") or row.get("源站/聚合链接", "")
            best_score = 99
            best_reason = "existing A-grade source evidence"
        else:
            results = direct_candidates(row)
            try:
                if query in cache:
                    search_results = cache[query]
                else:
                    search_results = search_baidu(query, args.timeout)
                    cache[query] = search_results
                    time.sleep(args.delay)
            except Exception as exc:
                search_results = []
                result_error = f"search_error:{type(exc).__name__}"
            existing_urls = {cand.get("url", "") for cand in results}
            for cand in search_results:
                if cand.get("url", "") not in existing_urls:
                    results.append(cand)
            results = sorted(
                results,
                key=lambda cand: (
                    0 if is_trusted(cand.get("url", "")) else 1,
                    0 if not is_aggregator(cand.get("url", "")) else 1,
                    0 if cand.get("discovery_method") == "existing_candidate_url" else 1,
                ),
            )
            for rank, cand in enumerate(results[: args.max_results], start=1):
                url = cand.get("url", "")
                if not url or url.startswith("http://www.baidu.com/link"):
                    continue
                fetch_status, final_url, page_text, body_sha = "", url, "", ""
                local_path = ""
                if not is_aggregator(url):
                    if url in fetch_cache:
                        fetch_status, final_url, page_text, body_sha = fetch_cache[url]
                    else:
                        fetch_status, final_url, page_text, body = fetch_text(url, args.timeout, args.max_bytes)
                        body_sha = hashlib.sha256(body).hexdigest() if body else ""
                        fetch_cache[url] = (fetch_status, final_url, page_text, body_sha)
                        if body and fetch_status == "http_200":
                            name = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16] + ".html"
                            local_path = str(page_dir / name)
                            (page_dir / name).write_bytes(body)
                    if body_sha and not local_path:
                        name = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16] + ".html"
                        if (page_dir / name).exists():
                            local_path = str(page_dir / name)
                status, score, reason = score_candidate(row, cand, page_text)
                candidate_out.append(
                    {
                        "market_record_id": row.get("market_record_id", ""),
                        "analysis_window": row.get("_analysis_window", ""),
                        "analysis_scopes": row.get("_analysis_scopes", ""),
                        "project_name": title,
                        "buyer_name": buyer,
                        "rank": rank,
                        "discovery_method": cand.get("discovery_method", ""),
                        "candidate_status": status,
                        "score": score,
                        "candidate_title": cand.get("title", ""),
                        "candidate_url": url,
                        "candidate_domain": domain(url),
                        "is_trusted_domain": "yes" if is_trusted(url) else "no",
                        "is_aggregator": "yes" if is_aggregator(url) else "no",
                        "fetch_status": fetch_status,
                        "final_url": final_url,
                        "local_path": local_path,
                        "matched_terms": reason,
                        "snippet": cand.get("snippet", "")[:500],
                    }
                )
                if score > best_score:
                    best_status, best_url, best_title, best_score, best_reason = status, final_url or url, cand.get("title", ""), score, reason
                    best_fetch_status = fetch_status
                    best_local_path = local_path
        if not best_status:
            best_status = result_error or "no_candidate_found"
        rows_out.append(
            {
                "market_record_id": row.get("market_record_id", ""),
                "analysis_window": row.get("_analysis_window", ""),
                "analysis_scopes": row.get("_analysis_scopes", ""),
                "publish_date": row.get("发布日期", ""),
                "province": row.get("省", ""),
                "stage": row.get("阶段", ""),
                "buyer_name": buyer,
                "project_name": title,
                "amount_wan": row.get("金额_万元", ""),
                "smart_relevance": row.get("智慧食堂相关性", ""),
                "old_evidence_grade": existing_grade,
                "old_detail_status": row.get("详情状态", ""),
                "verification_status": best_status,
                "verification_score": best_score,
                "verified_url": best_url,
                "verified_title": best_title,
                "verified_fetch_status": best_fetch_status,
                "verified_local_path": best_local_path,
                "matched_terms": best_reason,
                "source_note": "No login/CAPTCHA/paywall/WAF bypass. Search result is discovery only unless page/source matched.",
            }
        )

    result_fields = [
        "market_record_id",
        "analysis_window",
        "analysis_scopes",
        "publish_date",
        "province",
        "stage",
        "buyer_name",
        "project_name",
        "amount_wan",
        "smart_relevance",
        "old_evidence_grade",
        "old_detail_status",
        "verification_status",
        "verification_score",
        "verified_url",
        "verified_title",
        "verified_fetch_status",
        "verified_local_path",
        "matched_terms",
        "source_note",
    ]
    candidate_fields = [
        "market_record_id",
        "analysis_window",
        "analysis_scopes",
        "project_name",
        "buyer_name",
        "rank",
        "discovery_method",
        "candidate_status",
        "score",
        "candidate_title",
        "candidate_url",
        "candidate_domain",
        "is_trusted_domain",
        "is_aggregator",
        "fetch_status",
        "final_url",
        "local_path",
        "matched_terms",
        "snippet",
    ]
    write_csv(run_dir / "trend_source_verification_results.csv", rows_out, result_fields)
    write_csv(run_dir / "trend_source_verification_candidates.csv", candidate_out, candidate_fields)

    PROCESS.mkdir(parents=True, exist_ok=True)
    TRACE.mkdir(parents=True, exist_ok=True)
    write_csv(PROCESS / "trend_source_verification_results.csv", rows_out, result_fields)
    write_csv(PROCESS / "trend_source_verification_candidates.csv", candidate_out, candidate_fields)
    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "run_dir": str(run_dir),
        "target_meta": meta,
        "processed_count": len(rows_out),
        "status_counts": Counter(r["verification_status"] for r in rows_out),
        "candidate_count": len(candidate_out),
        "caveat": "Search is used only for discovery. Verified source statuses require trusted/public page matching or existing A-grade evidence.",
        "outputs": {
            "results": str(PROCESS / "trend_source_verification_results.csv"),
            "candidates": str(PROCESS / "trend_source_verification_candidates.csv"),
        },
    }
    (run_dir / "manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=dict), encoding="utf-8")
    (TRACE / "manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=dict), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=dict))


if __name__ == "__main__":
    main()
