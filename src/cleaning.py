from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import CONFIG_DIR, SOURCE_FILES, UNIFIED_FIELDS
from .evidence import confidence_score, normalize_evidence
from .io_utils import read_csv, read_yaml
from .normalization import (
    clean_text,
    join_unique,
    map_buyer_type,
    normalize_stage,
    parse_amount,
    parse_date,
    project_key,
)
from .tagging import infer_relevance, infer_scene, module_fields, supplier_group, tag_by_keywords


def load_sources() -> dict[str, pd.DataFrame]:
    return {name: read_csv(path) for name, path in SOURCE_FILES.items()}


def build_unified_table() -> pd.DataFrame:
    sources = load_sources()
    raw = sources["unified_raw"].copy()
    if raw.empty:
        raw = _fallback_from_market_dashboard(sources["market_dashboard"])
    market = sources["market_dashboard"]
    aliases = read_yaml(CONFIG_DIR / "competitor_aliases.yml")
    product_keywords = read_yaml(CONFIG_DIR / "product_keywords.yml")
    scene_keywords = read_yaml(CONFIG_DIR / "scene_keywords.yml")

    if not market.empty and "market_record_id" in raw.columns:
        merge_cols = [
            c
            for c in [
                "market_record_id",
                "project_no",
                "publish_date_latest",
                "amount_yuan",
                "source_ids",
                "source_urls",
                "record_count",
                "all_stages",
            ]
            if c in market.columns
        ]
        raw = raw.merge(market[merge_cols], on="market_record_id", how="left", suffixes=("", "_market"))

    rows: list[dict[str, object]] = []
    for _, r in raw.iterrows():
        record_id = clean_text(r.get("market_record_id")) or clean_text(r.get("record_id"))
        name = clean_text(r.get("项目名称") or r.get("project_name"))
        stage = normalize_stage(r.get("阶段") or r.get("current_stage"))
        publish_ts = parse_date(r.get("发布日期") or r.get("publish_date_first") or r.get("publish_date_latest"))
        province = clean_text(r.get("省") or r.get("province"))
        city = clean_text(r.get("市") or r.get("city"))
        district = clean_text(r.get("区县") or r.get("district"))
        buyer_name = clean_text(r.get("需求方") or r.get("buyer_name"))
        buyer_type = map_buyer_type(r.get("需求方类型") or r.get("buyer_type"))
        supplier_name = clean_text(r.get("中标/供应商") or r.get("winner_name"))
        amount = parse_amount(r.get("amount_yuan"), "yuan")
        if amount is None:
            amount = parse_amount(r.get("金额_万元"), "wan")
        evidence_level = normalize_evidence(r.get("证据等级"), r.get("最佳证据层"), r.get("详情状态"))
        detail_status = clean_text(r.get("详情状态"))
        has_detail = evidence_level in {"A", "B"} or "evidence_found" in detail_status
        combined_text = " ".join(
            [
                name,
                buyer_name,
                supplier_name,
                clean_text(r.get("市场标签")),
                clean_text(r.get("需求标签")),
                clean_text(r.get("产品标签")),
                clean_text(r.get("需求摘要")),
                clean_text(r.get("参数摘要")),
                clean_text(r.get("参数触发词")),
                clean_text(r.get("硬件设备触发词")),
                clean_text(r.get("软件模块触发词")),
            ]
        )
        relevance_level, relevance_reason = infer_relevance(combined_text, r.get("智慧食堂相关性"))
        product_modules = tag_by_keywords(combined_text, product_keywords)
        product_modules = list(dict.fromkeys(product_modules + [x for x in str(r.get("产品标签", "")).replace("nan", "").split("；") if x]))
        scene_type = infer_scene(" ".join([name, buyer_name, combined_text]), scene_keywords, buyer_type)
        group, ctype = supplier_group(supplier_name or r.get("竞品/中标方"), aliases)
        mod_fields = module_fields(product_modules, combined_text)
        project_budget = amount if stage in {"招标公告", "采购意向", "意见征集", "重新招标", "招标预告"} else None
        winning_amount = amount if stage in {"中标通知", "合同公告", "候选人公示", "验收合同"} else None
        key = project_key(name, buyer_name, province, amount, publish_ts)
        discount_rate = None
        if project_budget and winning_amount:
            discount_rate = winning_amount / project_budget
        row = {
            "record_id": record_id,
            "project_key": key,
            "project_name": name,
            "tender_no": clean_text(r.get("project_no") or r.get("项目编号")),
            "stage": stage,
            "publish_date": "" if pd.isna(publish_ts) else publish_ts.date().isoformat(),
            "open_date": "",
            "year": "" if pd.isna(publish_ts) else publish_ts.year,
            "quarter": "" if pd.isna(publish_ts) else f"Q{publish_ts.quarter}",
            "month": "" if pd.isna(publish_ts) else f"{publish_ts.year}-{publish_ts.month:02d}",
            "province": province,
            "city": city,
            "district": district,
            "inferred_region": False if province else True,
            "buyer_name": buyer_name,
            "buyer_type": buyer_type,
            "agency_name": "",
            "supplier_name": supplier_name,
            "supplier_group": group,
            "project_budget": project_budget,
            "winning_amount": winning_amount,
            "amount_unit": "yuan",
            "amount_normalized_yuan": amount,
            "amount_outlier_flag": bool(amount and amount >= 10_000_000),
            "amount_low_flag": bool(amount and amount < 10_000),
            "discount_rate": discount_rate,
            "source_name": "authorized_export_or_public_detail",
            "source_url": clean_text(r.get("源站/聚合链接") or r.get("source_urls")),
            "source_file": str(SOURCE_FILES["unified_raw"]),
            "evidence_level": evidence_level,
            "has_detail": has_detail,
            "detail_extracted": has_detail,
            "relevance_level": relevance_level,
            "relevance_reason": relevance_reason,
            "scene_type": scene_type,
            "product_category": join_unique(product_modules),
            "product_modules": join_unique(product_modules),
            "scoring_items": "",
            "qualification_requirements": "",
            "certificate_requirements": "",
            "performance_requirements": "",
            "acceptance_requirements": "",
            "bid_risk_points": "证据等级不足或缺少源站详情时，逐标报价前必须回源核验。",
            "invalid_bid_reasons": "",
            "price_score_rule": "",
            "technical_score_rule": "",
            "business_score_rule": "",
            "service_score_rule": "",
            "competitor_name": supplier_name or clean_text(r.get("竞品/中标方")),
            "competitor_group": group,
            "competitor_type": ctype,
            "competitor_role": "中标方" if supplier_name else ("产品品牌" if clean_text(r.get("竞品/中标方")) else ""),
            "evidence_summary": clean_text(r.get("追溯说明")),
            "evidence_files": clean_text(r.get("附件路径")),
            "confidence_score": confidence_score(evidence_level, relevance_level, has_detail),
            "needs_backtrace": evidence_level in {"B", "C", "D"},
            "needs_manual_check": evidence_level in {"C", "D"} or bool(amount and amount >= 10_000_000),
            "comment": "",
        }
        row.update(mod_fields)
        rows.append(row)
    df = pd.DataFrame(rows)
    for col in UNIFIED_FIELDS:
        if col not in df.columns:
            df[col] = ""
    return df[UNIFIED_FIELDS]


def _fallback_from_market_dashboard(market: pd.DataFrame) -> pd.DataFrame:
    if market.empty:
        return pd.DataFrame()
    return market.rename(
        columns={
            "project_name": "项目名称",
            "current_stage": "阶段",
            "publish_date_first": "发布日期",
            "province": "省",
            "city": "市",
            "district": "区县",
            "buyer_name": "需求方",
            "winner_name": "中标/供应商",
        }
    )
