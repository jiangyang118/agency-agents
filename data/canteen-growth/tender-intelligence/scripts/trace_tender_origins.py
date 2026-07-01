#!/usr/bin/env python3
"""Trace original tender source candidates from authorized exports and raw evidence.

This script does not bypass login, CAPTCHA, paywalls, WAF, or anti-crawler
controls. It reads already available authorized/user-provided export files and
raw public evidence saved by the collector, then extracts upstream source
domains, URLs, and platform hints for manual or source-direct follow-up.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from collect_daily_tenders import now_shanghai, strip_tags, write_csv, write_xlsx


WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCES = WORKSPACE_ROOT / "config" / "sources.json"
DEFAULT_HISTORY_ORIGINAL = WORKSPACE_ROOT / "runs" / "smart" / "cutting_daily" / "smart_canteen_tender_historical_original.csv"
LEGACY_HISTORY_ORIGINAL = WORKSPACE_ROOT / "runs" / "master" / "history" / "historical_tender_original.csv"
DEFAULT_RAW_ROOT = WORKSPACE_ROOT / "raw" / "daily"
DEFAULT_OUTPUT_DIR = WORKSPACE_ROOT / "runs" / "smart" / "cutting_daily"

ORIGIN_COLUMNS = [
    "record_source",
    "record_index",
    "target_date",
    "project_name",
    "project_no",
    "buyer_name",
    "winner_name",
    "stage",
    "aggregator_url",
    "origin_domain",
    "origin_url",
    "origin_source_id",
    "origin_source_name",
    "origin_category",
    "origin_access_level",
    "origin_confidence",
    "origin_reason",
    "evidence_snippet",
    "next_action",
]

ROLLUP_COLUMNS = [
    "origin_domain",
    "origin_source_id",
    "origin_source_name",
    "origin_category",
    "origin_access_level",
    "candidate_count",
    "unique_project_count",
    "sample_project",
    "sample_origin_url",
    "next_action",
]

SOURCE_HINTS = {
    "中国政府采购网": "ccgp.gov.cn",
    "政府采购网": "ccgp.gov.cn",
    "全国公共资源交易平台": "ggzy.gov.cn",
    "公共资源交易": "ggzy.gov.cn",
    "中国招标投标公共服务平台": "cebpubservice.com",
    "军队采购网": "plap.cn",
    "政采云": "zcygov.cn",
    "重庆市政府采购云平台": "chinazhyc.zbj.com",
    "重庆政府采购云平台": "chinazhyc.zbj.com",
    "中国电信阳光采购网": "caigou.chinatelecom.com.cn",
    "中国联通采购与招标网": "chinaunicombidding.cn",
}

IGNORE_DOMAINS = {
    "beian.miit.gov.cn",
    "www.beian.gov.cn",
    "www.w3.org",
    "hm.baidu.com",
    "inews.gtimg.com",
    "mat1.gtimg.com",
    "s.iwan.qq.com",
    "cdn.001.bailian-ai.com",
    "yfbzb.com",
    "www.yfbzb.com",
    "m.yfbzb.com",
    "qianlima.com",
    "www.qianlima.com",
    "qiye.qianlima.com",
    "wap.qianlima.com",
    "yfb-new-pc-file.oss-cn-hangzhou.aliyuncs.com",
}

ASSET_EXTENSIONS = {
    ".css",
    ".js",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".ico",
    ".webp",
    ".woff",
    ".woff2",
    ".ttf",
    ".map",
}


def load_sources(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8")).get("sources", [])


def source_for_domain(domain: str, sources: list[dict[str, Any]]) -> dict[str, Any] | None:
    normalized = domain.lower().lstrip("www.")
    for source in sources:
        configured = str(source.get("domain", "")).lower().lstrip("www.")
        if not configured:
            continue
        if normalized == configured or normalized.endswith("." + configured) or configured.endswith("." + normalized):
            return source
    return None


def clean_domain(raw: str) -> str:
    value = (raw or "").lower().strip()
    value = re.split(r"[\s\"'<>，,。；;）)】\]]", value)[0]
    value = value.strip(".:/")
    return value


def normalize_url(raw: str) -> str:
    value = (raw or "").strip().strip("\"'<>")
    value = value.replace("&amp;", "&")
    parsed = urllib.parse.urlparse(value)
    if not parsed.scheme or not parsed.netloc:
        return ""
    return urllib.parse.urlunparse((parsed.scheme, parsed.netloc.lower(), parsed.path, "", parsed.query, ""))


def extract_urls(text: str) -> list[str]:
    urls: list[str] = []
    for match in re.findall(r"https?://[^\s\"'<>，,。；;）)】\]]+", text or ""):
        url = normalize_url(match)
        if url:
            urls.append(url)
    return urls


def domain_from_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    return clean_domain(parsed.netloc)


def is_noise_url(url: str, domain: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    path = parsed.path.lower()
    if any(path.endswith(ext) for ext in ASSET_EXTENSIONS):
        return True
    if "aliyuncs.com" in domain or domain.endswith(".gtimg.com") or domain.endswith(".baidu.com"):
        return True
    if "favicon" in path or "/static/" in path or "/assets/" in path or "/_nuxt/" in path:
        return True
    return False


def snippet_for(text: str, needle: str, limit: int = 220) -> str:
    plain = strip_tags(text or "")
    idx = plain.lower().find((needle or "").lower())
    if idx < 0:
        return plain[:limit]
    start = max(0, idx - limit // 3)
    return plain[start : start + limit]


def candidate_next_action(source: dict[str, Any] | None, domain: str) -> str:
    if not source:
        return "Add source registry entry after manual verification, then run direct public collection."
    access = source.get("access_level", "public_web")
    if "authorized" in access or "require_account" in access:
        return "Use authorized export or manual review; do not bypass login/CAPTCHA/paywall."
    return "Prefer direct collection from this source and use aggregator only as discovery evidence."


def make_candidate(
    *,
    record_source: str,
    record_index: str,
    row: dict[str, str],
    domain: str,
    origin_url: str,
    reason: str,
    text: str,
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    source = source_for_domain(domain, sources)
    confidence = "high" if origin_url and source else "medium" if source else "low"
    return {
        "record_source": record_source,
        "record_index": record_index,
        "target_date": row.get("信息发布时间", "") or row.get("target_date", ""),
        "project_name": row.get("项目名称", "") or row.get("project_name", ""),
        "project_no": row.get("项目编号", "") or row.get("project_no", ""),
        "buyer_name": row.get("招标单位名称", "") or row.get("buyer_name", ""),
        "winner_name": row.get("中标单位名称", "") or row.get("winner_name", ""),
        "stage": row.get("中标阶段", "") or row.get("stage", ""),
        "aggregator_url": row.get("官网查看地址", "") or row.get("source_url", ""),
        "origin_domain": domain,
        "origin_url": origin_url,
        "origin_source_id": source.get("id", "") if source else "",
        "origin_source_name": source.get("name", "") if source else "",
        "origin_category": source.get("category", "") if source else "",
        "origin_access_level": source.get("access_level", "public_web") if source else "",
        "origin_confidence": confidence,
        "origin_reason": reason,
        "evidence_snippet": snippet_for(text, origin_url or domain),
        "next_action": candidate_next_action(source, domain),
    }


def historical_candidates(path: Path, sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for idx, row in enumerate(csv.DictReader(f), start=2):
            text = "\n".join([row.get("正文摘要", ""), row.get("公告内容", ""), row.get("html内容", "")])
            seen: set[tuple[str, str]] = set()
            for url in extract_urls(text):
                domain = domain_from_url(url)
                if not domain or domain in IGNORE_DOMAINS or is_noise_url(url, domain):
                    continue
                key = (domain, url)
                if key in seen:
                    continue
                seen.add(key)
                rows.append(
                    make_candidate(
                        record_source="historical_authorized_export",
                        record_index=str(idx),
                        row=row,
                        domain=domain,
                        origin_url=url,
                        reason="explicit_url_in_export_text",
                        text=text,
                        sources=sources,
                    )
                )
            for phrase, domain in SOURCE_HINTS.items():
                if phrase not in text:
                    continue
                key = (domain, "")
                if key in seen:
                    continue
                seen.add(key)
                rows.append(
                    make_candidate(
                        record_source="historical_authorized_export",
                        record_index=str(idx),
                        row=row,
                        domain=domain,
                        origin_url="",
                        reason=f"platform_phrase:{phrase}",
                        text=text,
                        sources=sources,
                    )
                )
    return rows


def raw_candidates(raw_root: Path, sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not raw_root.exists():
        return rows
    for path in sorted(raw_root.glob("**/*.html")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        row = {
            "项目名称": "",
            "官网查看地址": "",
            "信息发布时间": path.parts[-3] if len(path.parts) >= 3 else "",
        }
        seen: set[tuple[str, str]] = set()
        for url in extract_urls(text):
            domain = domain_from_url(url)
            if not domain or domain in IGNORE_DOMAINS or is_noise_url(url, domain):
                continue
            key = (domain, url)
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                make_candidate(
                    record_source=f"raw_html:{path}",
                    record_index=path.name,
                    row=row,
                    domain=domain,
                    origin_url=url,
                    reason="explicit_url_in_raw_html",
                    text=text,
                    sources=sources,
                )
            )
        for phrase, domain in SOURCE_HINTS.items():
            if phrase not in text:
                continue
            key = (domain, "")
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                make_candidate(
                    record_source=f"raw_html:{path}",
                    record_index=path.name,
                    row=row,
                    domain=domain,
                    origin_url="",
                    reason=f"platform_phrase:{phrase}",
                    text=text,
                    sources=sources,
                )
            )
    return rows


def rollup(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in candidates:
        grouped[row["origin_domain"]].append(row)
    rows = []
    for domain, items in grouped.items():
        sample = items[0]
        unique_projects = {item.get("project_name", "") for item in items if item.get("project_name", "")}
        rows.append(
            {
                "origin_domain": domain,
                "origin_source_id": sample.get("origin_source_id", ""),
                "origin_source_name": sample.get("origin_source_name", ""),
                "origin_category": sample.get("origin_category", ""),
                "origin_access_level": sample.get("origin_access_level", ""),
                "candidate_count": len(items),
                "unique_project_count": len(unique_projects),
                "sample_project": sample.get("project_name", ""),
                "sample_origin_url": sample.get("origin_url", ""),
                "next_action": sample.get("next_action", ""),
            }
        )
    rows.sort(key=lambda row: int(row["candidate_count"]), reverse=True)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description="Trace upstream tender origin candidates from existing evidence.")
    parser.add_argument("--sources", default=str(DEFAULT_SOURCES))
    parser.add_argument("--history-original", default=str(DEFAULT_HISTORY_ORIGINAL))
    parser.add_argument("--raw-root", default=str(DEFAULT_RAW_ROOT))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    sources = load_sources(Path(args.sources))
    candidates = historical_candidates(Path(args.history_original), sources)
    if not candidates and Path(args.history_original) != LEGACY_HISTORY_ORIGINAL:
        candidates = historical_candidates(LEGACY_HISTORY_ORIGINAL, sources)
    candidates.extend(raw_candidates(Path(args.raw_root), sources))
    candidates.sort(key=lambda row: (row.get("origin_domain", ""), row.get("project_name", "")))
    rollup_rows = rollup(candidates)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    candidates_csv = output_dir / "tender_origin_candidates.csv"
    rollup_csv = output_dir / "tender_origin_domain_rollup.csv"
    workbook = output_dir / "tender_origin_trace.xlsx"
    run_log = output_dir / "tender_origin_trace_run_log.json"
    write_csv(candidates_csv, candidates, ORIGIN_COLUMNS)
    write_csv(rollup_csv, rollup_rows, ROLLUP_COLUMNS)
    write_xlsx(
        workbook,
        {
            "origin_candidates": [ORIGIN_COLUMNS] + [[row.get(col, "") for col in ORIGIN_COLUMNS] for row in candidates],
            "domain_rollup": [ROLLUP_COLUMNS] + [[row.get(col, "") for col in ROLLUP_COLUMNS] for row in rollup_rows],
        },
    )
    registered = sum(1 for row in rollup_rows if row.get("origin_source_id"))
    payload = {
        "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
        "candidate_count": len(candidates),
        "domain_count": len(rollup_rows),
        "registered_domain_count": registered,
        "unregistered_domain_count": len(rollup_rows) - registered,
        "top_domains": rollup_rows[:30],
        "candidates_csv": str(candidates_csv),
        "rollup_csv": str(rollup_csv),
        "workbook": str(workbook),
    }
    run_log.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({**payload, "run_log": str(run_log)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
