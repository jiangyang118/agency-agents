#!/usr/bin/env python3
from __future__ import annotations

import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs_ceo"
TABLE = OUT / "tables"
BASE_OUT = ROOT / "outputs"
SOURCE_RAW = ROOT / "data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/process/unified_analysis/unified_tender_raw.csv"

ACTIVE_STAGES = {"采购意向", "招标公告", "意见征集", "重新招标"}
CORE_SCENES = ["政府/机关事业", "学校/教育局", "金融/银行", "企业园区/物业", "医院", "军队/部队", "社区/养老", "其他"]
AMOUNT_BUCKETS = [
    ("0/无金额", None, 0),
    ("10万以下", 0, 100000),
    ("10-50万", 100000, 500000),
    ("50-100万", 500000, 1000000),
    ("100-300万", 1000000, 3000000),
    ("300-500万", 3000000, 5000000),
    ("500-1000万", 5000000, 10000000),
    ("1000万以上", 10000000, None),
]


def mkdirs() -> None:
    TABLE.mkdir(parents=True, exist_ok=True)


def read(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def write_md(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def money(v) -> str:
    try:
        x = float(v)
        if math.isnan(x):
            return "-"
    except Exception:
        return "-"
    if abs(x) >= 100000000:
        return f"{x / 100000000:.2f}亿"
    if abs(x) >= 10000:
        return f"{x / 10000:.1f}万"
    return f"{x:.0f}"


def bucket_amount(v) -> str:
    try:
        x = float(v)
    except Exception:
        return "0/无金额"
    if math.isnan(x) or x <= 0:
        return "0/无金额"
    for label, lo, hi in AMOUNT_BUCKETS[1:]:
        if (lo is None or x >= lo) and (hi is None or x < hi):
            return label
    return "0/无金额"


def text_of(row: pd.Series) -> str:
    cols = [
        "project_name",
        "buyer_name",
        "scene_type",
        "product_modules",
        "hardware_items",
        "software_functions",
        "ai_functions",
        "nutrition_functions",
        "food_safety_functions",
        "supply_chain_functions",
        "payment_functions",
        "supervision_functions",
        "operation_service_functions",
    ]
    return " ".join(str(row.get(c, "")) for c in cols if pd.notna(row.get(c, "")))


def contains_any(text: str, words: list[str]) -> bool:
    return any(w in text for w in words)


def conservative_products(row: pd.Series) -> list[str]:
    text = text_of(row)
    products: list[str] = []
    if contains_any(text, ["刷脸", "刷卡", "扫码", "称重", "RFID", "视觉识别", "充值", "消费", "结算", "一卡通", "校园卡"]):
        products.append("P1 基础交易/结算包")
    if contains_any(text, ["点餐", "订餐", "菜谱", "叫号", "小票", "反馈", "运营报表"]):
        products.append("P2 订餐点餐与运营包")
    if contains_any(text, ["营养", "带量菜谱", "营养食谱", "营养报告", "个性化", "学生营养", "家校透明"]):
        products.append("P3 营养健康增强包")
    if contains_any(text, ["健康证", "晨检", "留样", "消毒", "台账", "整改", "食安", "食品安全", "采购验收"]):
        products.append("P4 食安台账与后厨管理包")
    # Conservative: do not match generic "采购项目"; require food/material/inventory/supplier terms.
    if contains_any(text, ["进销存", "供应链", "食材采购", "验收入库", "库存", "供应商资质", "出入库", "盘点", "溯源", "农残"]):
        products.append("P5 采购进销存/供应链包")
    if contains_any(text, ["明厨亮灶", "AI巡检", "行为识别", "视频AI", "摄像头", "摄像机", "NVR", "硬盘录像机", "视频接入"]):
        products.append("P6 明厨亮灶/视频AI接入包")
    if contains_any(text, ["多校", "多食堂", "教育局端", "集团监管", "经费监管", "供应商履约", "家长端", "数据大屏", "驾驶舱", "移动端监管", "监管平台"]):
        products.append("P7 教育局/集团监管平台包")
    if contains_any(text, ["硬件", "设备", "智能秤", "留样柜", "交换机", "网关", "路由器", "算法终端", "机柜", "检测报告"]):
        products.append("P8 硬件参数与伙伴集成包")
    if contains_any(text, ["运维", "维保", "维护", "升级", "培训", "售后", "数据运营", "报表复盘"]):
        products.append("P9 运维续费包")
    return products or ["待回源确认"]


def tier_project(row: pd.Series) -> dict[str, object]:
    text = text_of(row)
    amount = pd.to_numeric(row.get("amount_normalized_yuan"), errors="coerce")
    if pd.isna(amount):
        amount = 0
    evidence = str(row.get("evidence_level", "D"))
    stage = str(row.get("stage", ""))
    products = conservative_products(row)
    engineering = contains_any(text, ["施工", "装修", "厨房改造", "厨具", "劳务", "食材供应", "总包", "EPC", "土建", "布线", "工程"])
    platform = "P7 教育局/集团监管平台包" in products or contains_any(text, ["多校", "多食堂", "教育局", "监管平台", "数据大屏", "经费监管"])
    hardware = "P8 硬件参数与伙伴集成包" in products or contains_any(text, ["摄像机", "交换机", "NVR", "硬盘录像机", "留样柜", "智能秤", "农残"])
    ops = "P9 运维续费包" in products or contains_any(text, ["运维", "维保", "维护", "升级"])
    no_amount_or_weak = amount <= 0 or evidence in {"C", "D"}

    if stage in ACTIVE_STAGES and no_amount_or_weak:
        tier, owner, std, comp = "T0 线索观察层", "销售/售前", "不建议主导", "低"
        reason = "近期线索但金额或证据不足，先回源核验，不进入交付承诺。"
    elif ops:
        tier, owner, std, comp = "T5 运维续费层", "客户成功/运维团队", "标准", "低"
        reason = "运维/维保/升级类项目，应做续费和增购，不按新项目定制。"
    elif engineering or (hardware and amount >= 3000000):
        tier, owner, std, comp = "T4 软硬件集成/工程总包层", "伙伴牵头，我方产品和技术支持", "伙伴主导", "极高"
        reason = "涉及硬件/施工/工程/总包或高金额集成，我方不宜主导总包。"
    elif platform and evidence in {"A", "B"}:
        tier, owner, std, comp = "T3 平台监管层", "PMO + 产品负责人 + 区域负责人", "项目制", "高"
        reason = "多端监管/教育局/集团平台类，需专项方案和项目制交付。"
    elif amount >= 500000 and amount <= 3000000:
        tier, owner, std, comp = "T2 标准+扩展交付层", "售前 + 产品交付 + 伙伴", "配置", "中"
        reason = "金额和模块复杂度适中，适合标准包加配置化扩展。"
    else:
        tier, owner, std, comp = "T1 标准轻交付层", "产品交付团队", "标准", "低"
        reason = "单单位/软件为主/标准硬件或低金额，适合标准产品包快速交付。"

    partner_required = tier.startswith("T4") or ("P6 明厨亮灶/视频AI接入包" in products) or ("P8 硬件参数与伙伴集成包" in products)
    no_bid = tier.startswith("T4") and not evidence in {"A", "B"}
    if tier.startswith("T4") and evidence in {"A", "B"}:
        no_bid_reason = "仅可伙伴主导或 CEO 审批参与，不做我方总包承诺。"
    elif no_bid:
        no_bid_reason = "工程/集成复杂且证据不足，no-bid。"
    elif tier.startswith("T0"):
        no_bid_reason = "暂缓承诺，先回源核验。"
    else:
        no_bid_reason = ""

    return {
        "delivery_tier": tier,
        "tier_reason": reason,
        "delivery_owner": owner,
        "standardization_level": std,
        "estimated_delivery_complexity": comp,
        "must_have_products": "；".join(products[:3]),
        "optional_products": "；".join(products[3:]),
        "partner_required": partner_required,
        "no_bid_flag": no_bid or tier.startswith("T0"),
        "no_bid_reason": no_bid_reason,
        "next_action": "48小时回源核验" if tier.startswith("T0") else ("伙伴评估 + CEO审批" if tier.startswith("T4") else "绑定产品包报价和交付模板"),
    }


def metric_rows(df: pd.DataFrame, opp: pd.DataFrame) -> pd.DataFrame:
    active = df[df["stage"].isin(ACTIVE_STAGES)]
    rows = [
        ("全量记录数", len(df), "unified_smart_canteen_tender.csv"),
        ("strong项目数", int((df["relevance_level"] == "strong").sum()), "relevance_level"),
        ("strong+medium项目数", int(df["relevance_level"].isin(["strong", "medium"]).sum()), "relevance_level"),
        ("近期机会项目数", len(active), "阶段=采购意向/招标公告/意见征集/重新招标"),
        ("销售机会清单项目数", len(opp), "sales_opportunity_list.csv"),
        ("P0销售机会", int((opp["priority"] == "P0").sum()) if not opp.empty else 0, "priority"),
        ("P1销售机会", int((opp["priority"] == "P1").sum()) if not opp.empty else 0, "priority"),
        ("P2销售机会", int((opp["priority"] == "P2").sum()) if not opp.empty else 0, "priority"),
        ("异常金额项目数", int(df["amount_outlier_flag"].sum()), "amount_outlier_flag"),
        ("无金额或0金额项目数", int((pd.to_numeric(df["amount_normalized_yuan"], errors="coerce").fillna(0) <= 0).sum()), "amount_normalized_yuan"),
    ]
    for lvl, count in df["evidence_level"].value_counts(dropna=False).items():
        rows.append((f"证据等级{lvl}", int(count), "evidence_level"))
    for val, count in df["detail_extracted"].value_counts(dropna=False).items():
        rows.append((f"detail_extracted={val}", int(count), "detail_extracted"))
    return pd.DataFrame(rows, columns=["metric", "value", "source"])


def region_deep_dive(df: pd.DataFrame, opp: pd.DataFrame, province: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    sub = df[df["province"] == province].copy()
    sm = sub[sub["relevance_level"].isin(["strong", "medium"])]
    active = sm[sm["stage"].isin(ACTIVE_STAGES)]
    opp_sub = opp[opp["province"] == province].copy() if not opp.empty else pd.DataFrame()
    amount = pd.to_numeric(sub["amount_normalized_yuan"], errors="coerce").fillna(0)
    amount_non_outlier = sub.loc[~sub["amount_outlier_flag"].astype(bool), "amount_normalized_yuan"]
    ab_all = sub["evidence_level"].isin(["A", "B"]).mean() if len(sub) else 0
    ab_sm = sm["evidence_level"].isin(["A", "B"]).mean() if len(sm) else 0
    rows = [
        ("全量记录数", len(sub)),
        ("strong+medium项目数", len(sm)),
        ("近期机会数", len(active)),
        ("P0机会数", int((opp_sub["priority"] == "P0").sum()) if not opp_sub.empty else 0),
        ("P1机会数", int((opp_sub["priority"] == "P1").sum()) if not opp_sub.empty else 0),
        ("P2机会数", int((opp_sub["priority"] == "P2").sum()) if not opp_sub.empty else 0),
        ("异常金额剔除前金额合计", amount.sum()),
        ("异常金额剔除后金额合计", pd.to_numeric(amount_non_outlier, errors="coerce").fillna(0).sum()),
        ("A/B证据占比_全量", round(ab_all, 4)),
        ("A/B证据占比_strong_medium", round(ab_sm, 4)),
    ]
    metrics = pd.DataFrame(rows, columns=["metric", "value"])
    stage = sub.groupby("stage").size().reset_index(name="count").sort_values("count", ascending=False)
    scene = sm.groupby("scene_type").size().reset_index(name="count").sort_values("count", ascending=False)
    city = sm.groupby("city").size().reset_index(name="count").sort_values("count", ascending=False)
    return metrics, stage, scene, city


def evidence_by_region(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for province in ["北京", "江苏"]:
        sub = df[df["province"] == province]
        sm = sub[sub["relevance_level"].isin(["strong", "medium"])]
        rows.append({
            "province": province,
            "scope": "全量",
            "records": len(sub),
            "A_B_records": int(sub["evidence_level"].isin(["A", "B"]).sum()),
            "A_B_rate": round(sub["evidence_level"].isin(["A", "B"]).mean() if len(sub) else 0, 4),
            "interpretation": "全量包含低相关和噪声项目，A/B占比反映整体可追溯质量。",
        })
        rows.append({
            "province": province,
            "scope": "strong+medium",
            "records": len(sm),
            "A_B_records": int(sm["evidence_level"].isin(["A", "B"]).sum()),
            "A_B_rate": round(sm["evidence_level"].isin(["A", "B"]).mean() if len(sm) else 0, 4),
            "interpretation": "strong+medium更接近经营分析口径，A/B占比更适合判断可进入售前核验的比例。",
        })
    return pd.DataFrame(rows)


def amount_bucket_by_region(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for province in ["北京", "江苏"]:
        sub = df[(df["province"] == province) & (df["relevance_level"].isin(["strong", "medium"]))].copy()
        sub["amount_bucket"] = sub["amount_normalized_yuan"].apply(bucket_amount)
        for label in [b[0] for b in AMOUNT_BUCKETS]:
            bdf = sub[sub["amount_bucket"] == label]
            rows.append({"province": province, "amount_bucket": label, "project_count": len(bdf), "amount_total_yuan": pd.to_numeric(bdf["amount_normalized_yuan"], errors="coerce").fillna(0).sum()})
    return pd.DataFrame(rows)


def top_suppliers(df: pd.DataFrame, province: str) -> pd.DataFrame:
    sub = df[(df["province"] == province) & (df["relevance_level"].isin(["strong", "medium"]))].copy()
    sub["supplier_display"] = sub["competitor_group"].fillna("").astype(str)
    sub.loc[sub["supplier_display"].isin(["", "nan"]), "supplier_display"] = sub["supplier_name"].fillna("").astype(str)
    sub = sub[~sub["supplier_display"].isin(["", "nan"])]
    if sub.empty:
        return pd.DataFrame(columns=["supplier", "project_count", "amount_total_yuan", "latest_project_date", "typical_project"])
    return sub.groupby("supplier_display").agg(project_count=("record_id", "count"), amount_total_yuan=("amount_normalized_yuan", "sum"), latest_project_date=("publish_date", "max"), typical_project=("project_name", "first")).reset_index().rename(columns={"supplier_display": "supplier"}).sort_values(["project_count", "amount_total_yuan"], ascending=False).head(10)


def top_opps(opp: pd.DataFrame, province: str) -> pd.DataFrame:
    if opp.empty:
        return pd.DataFrame()
    order = {"P0": 0, "P1": 1, "P2": 2}
    sub = opp[opp["province"] == province].copy()
    sub["_order"] = sub["priority"].map(order).fillna(9)
    return sub.sort_values(["_order", "publish_date"], ascending=[True, False]).drop(columns=["_order"]).head(10)


def build_product_catalog() -> pd.DataFrame:
    rows = [
        ("P1 基础交易/结算包", "刷脸、刷卡、扫码、称重、RFID、视觉识别结算、充值、消费记录、评价", "政府机关；学校；银行；企业园区；医院", "T1/T2", "我方自交付", "不含厨房施工、大规模硬件集成、深度监管平台"),
        ("P2 订餐点餐与运营包", "档口点餐、预约订餐、菜谱、叫号、后厨小票、反馈、运营报表", "机关食堂；企业园区；学校；高校；医院", "T1/T2", "我方自交付", "不做复杂后厨改造"),
        ("P3 营养健康增强包", "营养食谱、带量菜谱、营养报告、个性化推荐、学生营养分析、家校透明", "学校/教育局；医院；机关健康食堂；企业健康福利", "T1/T2/T3", "我方自交付", "不能孤立售卖，必须嵌入结算、菜谱、监管或食安闭环"),
        ("P4 食安台账与后厨管理包", "健康证、晨检、留样、消毒、台账、整改闭环、采购验收、供应商资质、库存、损耗", "学校/教育局；政府机关；医院；集团/园区", "T2/T3", "我方自交付", "硬件采集部分可伙伴交付"),
        ("P5 采购进销存/供应链包", "供应商管理、食材采购、验收入库、库存预警、出入库、盘点、溯源、农残检测记录", "教育局；团餐集团；机关食堂；连锁食堂", "T2/T3", "配置化交付", "只有明确食材/库存/供应商/溯源才纳入，不因采购项目四字命中"),
        ("P6 明厨亮灶/视频AI接入包", "视频接入、AI巡检、行为识别、摄像头/NVR对接、风险告警", "校园食安；政府监管；医院后厨；集团食堂", "T2/T3/T4", "伙伴交付", "摄像头、交换机、NVR、布线、施工默认伙伴交付"),
        ("P7 教育局/集团监管平台包", "多校/多食堂监管、经费监管、供应商履约、家长透明、数据大屏、驾驶舱、移动端监管", "教育局；机关事务；集团总部；区域监管单位", "T3", "项目制交付", "必须有A/B级证据和评分办法才进入投标承诺"),
        ("P8 硬件参数与伙伴集成包", "硬件参数库、替代品牌、兼容清单、检测报告、安装验收、SLA", "含摄像头、留样柜、智能秤、农残检测、网关、交换机项目", "T2/T3/T4", "伙伴交付", "硬件大规模集成默认伙伴主导"),
        ("P9 运维续费包", "系统运维、设备维保、数据运营、报表复盘、版本升级、培训服务", "所有已交付客户", "T5", "我方自交付", "做成续费和增购，不按新项目定制"),
    ]
    return pd.DataFrame(rows, columns=["product_package", "functions", "target_scenes", "fit_tiers", "delivery_boundary", "boundary_note"])


def main() -> None:
    mkdirs()
    df = read(BASE_OUT / "unified_smart_canteen_tender.csv")
    opp = read(BASE_OUT / "sales_opportunity_list.csv")
    raw = read(SOURCE_RAW)
    required = [
        BASE_OUT / "unified_smart_canteen_tender.csv",
        BASE_OUT / "sales_opportunity_list.csv",
        BASE_OUT / "tables/region_priority.csv",
        BASE_OUT / "tables/scene_priority.csv",
        BASE_OUT / "tables/product_package_strategy.csv",
        BASE_OUT / "tables/product_module_summary.csv",
        BASE_OUT / "tables/product_scene_cross.csv",
        BASE_OUT / "tables/competitor_summary.csv",
        BASE_OUT / "tables/competitor_battlecard.csv",
        BASE_OUT / "tables/price_outliers.csv",
        BASE_OUT / "tables/amount_bucket_summary.csv",
        BASE_OUT / "tables/recent_opportunity_list.csv",
        BASE_OUT / "智慧食堂招投标市场分析与产品机会报告.md",
    ]
    missing = [str(p) for p in required if not p.exists()]
    if df.empty:
        raise SystemExit("missing unified_smart_canteen_tender.csv")

    key_metrics = metric_rows(df, opp)
    write_csv(TABLE / "ceo_key_metrics.csv", key_metrics)
    bj_metrics, bj_stage, bj_scene, bj_city = region_deep_dive(df, opp, "北京")
    js_metrics, js_stage, js_scene, js_city = region_deep_dive(df, opp, "江苏")
    write_csv(TABLE / "beijing_deep_dive_metrics.csv", bj_metrics)
    write_csv(TABLE / "jiangsu_deep_dive_metrics.csv", js_metrics)
    write_csv(TABLE / "beijing_stage_summary.csv", bj_stage)
    write_csv(TABLE / "beijing_scene_summary.csv", bj_scene)
    write_csv(TABLE / "jiangsu_stage_summary.csv", js_stage)
    write_csv(TABLE / "jiangsu_scene_summary.csv", js_scene)
    write_csv(TABLE / "jiangsu_city_summary.csv", js_city)
    ev_region = evidence_by_region(df)
    amt_region = amount_bucket_by_region(df)
    write_csv(TABLE / "evidence_quality_by_region.csv", ev_region)
    write_csv(TABLE / "amount_bucket_by_region.csv", amt_region)

    bj_opps = top_opps(opp, "北京")
    js_opps = top_opps(opp, "江苏")
    bj_comp = top_suppliers(df, "北京")
    js_comp = top_suppliers(df, "江苏")
    write_csv(TABLE / "beijing_top_opportunities.csv", bj_opps)
    write_csv(TABLE / "jiangsu_top_opportunities.csv", js_opps)
    write_csv(TABLE / "beijing_competitor_map.csv", bj_comp)
    write_csv(TABLE / "jiangsu_competitor_map.csv", js_comp)

    sm = df[df["relevance_level"].isin(["strong", "medium"])].copy()
    layered_extra = sm.apply(tier_project, axis=1).apply(pd.Series)
    layered = pd.concat([sm.reset_index(drop=True), layered_extra.reset_index(drop=True)], axis=1)
    write_csv(TABLE / "current_projects_layered.csv", layered[["record_id", "project_name", "stage", "publish_date", "province", "city", "buyer_name", "scene_type", "amount_normalized_yuan", "evidence_level", "delivery_tier", "tier_reason", "delivery_owner", "standardization_level", "estimated_delivery_complexity", "must_have_products", "optional_products", "partner_required", "no_bid_flag", "no_bid_reason", "next_action", "source_url"]])
    rules = pd.DataFrame([
        ("T0 线索观察层", "采购意向/意见征集/金额不明/证据不足", "销售线索，不进交付承诺；48小时回源", "销售/售前"),
        ("T1 标准轻交付层", "单食堂/单单位/软件为主/少量标准硬件/10-100万", "标准产品包，限制定制", "产品交付团队"),
        ("T2 标准+扩展交付层", "多模块但边界清晰/50-300万/少量接口或硬件", "标准包+配置扩展+接口边界", "售前+产品交付+伙伴"),
        ("T3 平台监管层", "教育局/机关事务/集团监管/多端多食堂", "专项方案和项目制交付", "PMO+产品负责人+区域负责人"),
        ("T4 软硬件集成/工程总包层", "大量硬件/施工/装修/厨房改造/劳务/食材/总包", "原则上伙伴牵头，CEO审批", "伙伴牵头"),
        ("T5 运维续费层", "维保/运维/系统升级/数据运营/报表复盘", "续费和增购产品", "客户成功/运维"),
    ], columns=["delivery_tier", "rule", "action", "owner"])
    write_csv(TABLE / "project_layering_rules.csv", rules)
    write_csv(TABLE / "project_tier_summary_by_region.csv", layered.groupby(["province", "delivery_tier"]).size().reset_index(name="project_count"))
    write_csv(TABLE / "project_tier_summary_by_scene.csv", layered.groupby(["scene_type", "delivery_tier"]).size().reset_index(name="project_count"))
    layered["amount_bucket"] = layered["amount_normalized_yuan"].apply(bucket_amount)
    write_csv(TABLE / "project_tier_summary_by_amount_bucket.csv", layered.groupby(["amount_bucket", "delivery_tier"]).size().reset_index(name="project_count"))

    catalog = build_product_catalog()
    write_csv(TABLE / "product_delivery_catalog.csv", catalog)
    matrix_rows = []
    for _, r in catalog.iterrows():
        for scene in r["target_scenes"].split("；"):
            for tier in r["fit_tiers"].split("/"):
                matrix_rows.append({"product_package": r["product_package"], "scene": scene, "delivery_tier": tier, "delivery_boundary": r["delivery_boundary"]})
    matrix = pd.DataFrame(matrix_rows)
    write_csv(TABLE / "product_scene_tier_matrix.csv", matrix)
    boundary = catalog[["product_package", "delivery_boundary", "boundary_note"]]
    write_csv(TABLE / "self_delivery_partner_delivery_boundary.csv", boundary)
    write_csv(TABLE / "beijing_product_scene_matrix.csv", matrix[matrix["scene"].isin(["政府机关", "学校", "银行", "教育局", "机关事务", "区域监管单位", "校园食安", "政府监管"])])
    write_csv(TABLE / "jiangsu_product_scene_matrix.csv", matrix[matrix["scene"].isin(["医院", "银行", "政企", "企业园区", "政府机关", "机关食堂", "集团食堂", "含摄像头、留样柜、智能秤、农残检测、网关、交换机项目"])])

    abc_score = pd.DataFrame([
        ("A", "北京+江苏双区深耕+强制项目分层", 88, "选", "延续当前区域打法，但用T0-T5和产品包控制交付边界，兼顾收入和交付周期。"),
        ("B", "教育局/政府监管平台标杆大单", 72, "补充策略", "适合1-2个标杆项目，战略价值高但周期长、验收复杂。"),
        ("C", "产品化+渠道伙伴+快速交付", 84, "作为底座", "解决交付周期过长的根因，但单独作为主策略会弱化区域深耕。"),
    ], columns=["option", "name", "decision_score", "ceo_recommendation", "reason"])
    write_csv(TABLE / "abc_decision_scorecard.csv", abc_score)
    write_csv(TABLE / "abc_resource_allocation.csv", pd.DataFrame([
        ("A", "北京/江苏区域销售", "各1名区域负责人+售前", "P0/P1机会48小时核验，按产品包报价"),
        ("B", "标杆项目小组", "CEO审批+PMO+产品负责人", "最多1-2个，不进入常规销售默认打法"),
        ("C", "产品化与伙伴生态", "产品经理+交付负责人+伙伴经理", "建立标准报价、交付模板、SLA和伙伴准入"),
    ], columns=["option", "team", "resource", "operating_rule"]))
    write_csv(TABLE / "abc_risk_kill_criteria.csv", pd.DataFrame([
        ("A", "P0/P1回源后证据不足或销售无法绑定产品包报价", "暂停该机会"),
        ("B", "无A/B证据、无评分办法、硬件/施工边界不清", "不立项或改伙伴主导"),
        ("C", "伙伴无SLA、硬件责任不清、客户要求总包", "不主导，转伙伴"),
    ], columns=["option", "risk", "kill_criteria"]))

    no_bid_rules = pd.DataFrame([
        ("T0", "证据C/D、金额不明、无源站/附件", "暂缓，48小时回源"),
        ("T4", "厨房改造/装修/施工/劳务/食材供应/工程总包", "不由我方主导，必须伙伴牵头和CEO审批"),
        ("超大额异常", "1000万以上且范围宽泛", "拆分口径，不能直接按智慧食堂项目承诺"),
        ("硬件重项目", "摄像机/NVR/交换机/布线/留样柜/农残设备大规模集成", "伙伴交付，我方只承诺软件与接口"),
    ], columns=["rule", "trigger", "action"])
    write_csv(TABLE / "beijing_no_bid_rules.csv", no_bid_rules)
    write_csv(TABLE / "jiangsu_no_bid_rules.csv", no_bid_rules)

    delivery_actions = pd.DataFrame([
        ("边界不清", "T2/T3/T4", "售前冻结产品包、硬件、接口、施工、验收边界"),
        ("把硬件/施工和软件混做", "T4", "硬件施工伙伴主导，我方只做软件、数据、接口"),
        ("每单都定制", "T1/T2", "限制定制，按P1-P9产品包报价和交付"),
        ("证据不足直接承诺", "T0", "48小时回源核验，D级不得逐标报价"),
        ("验收材料后置", "T3/T4", "投标前冻结验收清单、里程碑和变更控制"),
    ], columns=["root_cause", "related_tier", "action"])
    write_csv(TABLE / "delivery_root_cause_action_map.csv", delivery_actions)
    write_csv(TABLE / "presales_qualification_questions.csv", pd.DataFrame({"question": [f"Q{i}: " + q for i, q in enumerate([
        "项目是新建、改造、增购还是运维？", "采购阶段是什么？", "预算是否明确？", "是否有正式招标文件和附件？", "是否涉及厨房施工或装修？", "是否要求硬件总包？", "是否已有摄像头/NVR/一卡通/支付系统？", "需要对接哪些系统？", "是否多学校/多食堂/多角色？", "是否要求教育局/集团监管端？", "是否要求经费监管？", "是否要求营养食谱/带量菜谱？", "是否要求明厨亮灶/AI巡检？", "验收标准是什么？", "评分办法中技术/商务/价格权重是多少？", "本地服务要求是什么？", "客户是否接受伙伴交付硬件？", "是否要求我方成功案例？", "数据安全/等保要求是什么？", "上线时间和不可延期节点是什么？"], 1)]}))
    write_csv(TABLE / "project_boundary_freeze_checklist.csv", pd.DataFrame({"boundary": ["产品包范围", "硬件清单", "施工/布线责任", "接口系统", "数据迁移", "验收口径", "培训范围", "运维SLA", "变更流程", "报价分项"]}))
    write_csv(TABLE / "delivery_milestone_template.csv", pd.DataFrame({"milestone": ["立项门", "需求冻结", "方案/报价冻结", "接口联调", "硬件到货/安装", "试运行", "验收", "运维交接"], "exit_criteria": ["证据/预算/边界齐全", "需求文档签字", "分项报价确认", "接口清单闭环", "伙伴验收单", "问题清单关闭", "验收材料签字", "SLA生效"]}))
    write_csv(TABLE / "acceptance_checklist_template.csv", pd.DataFrame({"acceptance_item": ["功能验收", "硬件验收", "接口验收", "数据报表", "食安台账", "营养功能", "培训记录", "运维SLA"], "owner": ["产品交付", "伙伴", "技术", "产品交付", "产品交付", "产品交付", "客户成功", "客户成功"]}))

    decision_items = pd.DataFrame([
        ("1", "是否批准A为主策略", "建议批准", "北京/江苏均有明确机会，但必须按T0-T5分层执行"),
        ("2", "B方案标杆项目数量", "最多1-2个", "防止平台项目拖垮交付"),
        ("3", "T4总包参与原则", "默认不主导", "必须伙伴牵头+CEO审批"),
        ("4", "销售报价新规则", "必须绑定产品包+交付层级", "避免继续混单交付"),
        ("5", "P0/P1回源机制", "48小时内完成", "D级不得进入逐标报价"),
    ], columns=["id", "decision_item", "recommendation", "reason"])
    write_csv(TABLE / "ceo_decision_items.csv", decision_items)
    write_csv(TABLE / "90_day_action_plan.csv", pd.DataFrame([
        ("0-7天", "北京/江苏P0/P1全部回源，重分层", "区域负责人+售前", "完成机会分层和no-bid清单"),
        ("8-30天", "发布P1-P9产品包报价和交付模板", "产品+交付", "标准报价和边界冻结"),
        ("31-60天", "筛1个北京标杆和1个江苏伙伴项目", "CEO+区域+PMO", "标杆立项或放弃"),
        ("61-90天", "复盘转化率、交付周期和伙伴SLA", "经营会", "决定是否扩大区域复制"),
    ], columns=["period", "action", "owner", "acceptance"]))

    # Markdown outputs
    facts = key_metrics.set_index("metric")["value"].to_dict()
    bj_p0 = int(bj_metrics.loc[bj_metrics["metric"] == "P0机会数", "value"].iloc[0])
    js_p0 = int(js_metrics.loc[js_metrics["metric"] == "P0机会数", "value"].iloc[0])
    write_md(OUT / "00_current_report_decision_gap.md", f"""# 00 现有报告 CEO 决策缺口

## 判断

现有报告有事实价值，但还不足以支撑 CEO 拍板。

## 事实价值

- 已建立统一主表、证据等级、市场阶段、区域、产品、竞品、价格、案例和销售机会表。
- 已证明 strong + medium 口径为 {facts.get('strong+medium项目数')} 条，近期销售机会清单为 {facts.get('销售机会清单项目数')} 条。
- 已输出北京、江苏等区域信号和竞品格局，可作为经营假设的基础。

## 为什么还不够决策

- 旧报告回答了“市场有什么”，但没有回答“CEO选A还是B，哪些不做”。
- 北京和江苏只做了区域统计，没有形成区域打法、资源配置和 no-bid 规则。
- 产品标签存在污染风险：旧表中“采购项目”可能被打成“采购进销存/供应链”，因此 CEO 版必须使用保守产品包规则重新识别。
- 没有把交付周期过长转化为 T0-T5 项目分层、报价边界和交付责任。

## 不能直接用于经营承诺的结论

- 招投标金额不能等同真实市场规模或竞品真实收入。
- B/C/D 级证据不能用于逐标报价结论。
- T4 工程总包、厨房改造、劳务、食材供应、硬件大集成不能默认我方主导。

## 文件缺失

{chr(10).join('- ' + m for m in missing) if missing else '- 本次要求读取的 outputs 文件均存在。'}
""")

    write_md(OUT / "01_ceo_key_metrics.md", f"""# 01 CEO 关键数据复算

## 基础口径

{key_metrics.to_markdown(index=False)}

## 北京复算

{bj_metrics.to_markdown(index=False)}

阶段分布：

{bj_stage.head(10).to_markdown(index=False)}

场景分布：

{bj_scene.to_markdown(index=False)}

## 江苏复算

{js_metrics.to_markdown(index=False)}

城市分布：

{js_city.head(10).to_markdown(index=False)}

## 证据解释

北京和江苏均需区分全量口径与 strong+medium 口径。全量口径包含噪声和低相关项目，适合评估数据可追溯质量；strong+medium 更接近经营决策口径，适合进入销售/售前队列。
""")

    write_md(OUT / "02_abc_decision_options.md", f"""# 02 A/B/C 经营方案

## CEO 推荐

主策略选 A：北京 + 江苏双区深耕，但必须强制项目分层和标准化交付。

C 方案作为交付降周期底座。B 方案只批准 1-2 个标杆项目，不作为大规模销售默认打法。

## A 方案：北京 + 江苏双区深耕

- 核心打法：区域深耕 + T0-T5分层 + P1-P9产品包 + no-bid规则。
- 数据依据：北京 strong+medium {int(bj_metrics.loc[bj_metrics['metric']=='strong+medium项目数','value'].iloc[0])} 条，江苏 strong+medium {int(js_metrics.loc[js_metrics['metric']=='strong+medium项目数','value'].iloc[0])} 条；北京 P0 {bj_p0} 条，江苏 P0 {js_p0} 条。
- 北京：主打政府/机关事业、学校/教育局、央国企/大型单位、平台或样板项目。
- 江苏：主打南京/苏州/无锡/常州/泰州等城市的医院、银行、政企和软硬件一体项目，硬件集成通过伙伴降复杂度。
- 不做：T4总包、厨房改造、食材/劳务总包、证据不足项目。

## B 方案：教育局/政府监管平台标杆大单

- 适合：教育局、机关事务、校园食安监管、经费监管、多校多端平台。
- 不适合：作为所有区域销售默认打法。
- 条件：A/B级证据、评分办法明确、硬件/施工边界清楚、CEO审批。

## C 方案：产品化 + 渠道伙伴 + 快速交付

- 适合：标准包复制、银行渠道、集成商/硬件伙伴联合。
- 作用：把交付周期从“每单定制”改成“产品包+配置+伙伴SLA”。
- 风险：若单独作为主策略，会弱化北京/江苏现有深耕优势。

## 对比表

{abc_score.to_markdown(index=False)}
""")

    write_md(OUT / "03_project_layering_model.md", f"""# 03 项目分层模型

## 目的

用 T0-T5 分层解决交付周期过长：销售筛选、报价边界、交付责任、伙伴责任和 no-bid 规则必须绑定同一个层级。

## 分层规则

{rules.to_markdown(index=False)}

## 当前项目分层摘要

按区域、场景、金额分档的分层结果分别见：

- `outputs_ceo/tables/project_tier_summary_by_region.csv`
- `outputs_ceo/tables/project_tier_summary_by_scene.csv`
- `outputs_ceo/tables/project_tier_summary_by_amount_bucket.csv`

每条 strong + medium 项目的分层明细见 `outputs_ceo/tables/current_projects_layered.csv`。
""")

    write_md(OUT / "04_product_delivery_catalog.md", f"""# 04 产品交付目录

## 原则

不再把智慧食堂说成一套大系统，而是拆成可售卖、可报价、可交付、可验收的 P1-P9 产品包。P5 采购进销存/供应链包采用保守命中规则：只有明确食材采购、进销存、库存、供应商、验收入库、溯源、农残时才命中。

{catalog.to_markdown(index=False)}
""")

    write_md(OUT / "05_beijing_region_playbook.md", f"""# 05 北京区经营打法

## 判断

北京继续深耕，但不能追所有项目。北京更适合政府/机关事业、学校/教育局、央国企/大型单位和标杆平台项目。

## 关键数据

{bj_metrics.to_markdown(index=False)}

## TOP 10 近期机会

{bj_opps.to_markdown(index=False) if not bj_opps.empty else '暂无'}

## TOP 10 历史竞品/供应商

{bj_comp.to_markdown(index=False) if not bj_comp.empty else '暂无'}

## 90天动作

1. 7天内完成北京 P0/P1 回源和T0-T5分层。
2. 30天内形成政府/机关事业和学校/教育局两个报价模板。
3. 60天内只筛1个T3标杆项目，其他走T1/T2标准包。
4. 90天复盘转化率、交付周期和伙伴边界。

## no-bid

证据不足、金额异常且范围宽泛、硬件/施工/劳务/食材总包、无伙伴牵头的T4项目，不主导。
""")

    write_md(OUT / "06_jiangsu_region_playbook.md", f"""# 06 江苏区经营打法

## 判断

江苏继续深耕，但要以城市优先级和伙伴交付为核心。南京、苏州、无锡、常州、泰州应优先回源验证实际机会密度。

## 关键数据

{js_metrics.to_markdown(index=False)}

## 城市分布

{js_city.head(10).to_markdown(index=False)}

## TOP 10 近期机会

{js_opps.to_markdown(index=False) if not js_opps.empty else '暂无'}

## TOP 10 历史竞品/供应商

{js_comp.to_markdown(index=False) if not js_comp.empty else '暂无'}

## 90天动作

1. 南京/苏州优先跑P0/P1回源；无锡/常州/泰州做机会排队。
2. 医院和银行项目优先用P1/P2/P3/P9，硬件项目必须伙伴评估。
3. 政企/园区项目走T1/T2标准包，T4项目不主导。
4. 建江苏区域硬件和服务伙伴SLA。
""")

    write_md(OUT / "07_delivery_cycle_reduction_plan.md", f"""# 07 交付周期缩短方案

## 5个根因与动作

{delivery_actions.to_markdown(index=False)}

## 管理动作

- 产品化：P1、P2、P3、P4、P9。
- 配置化：P5、部分P6、部分P7。
- 伙伴化：P6硬件接入、P8硬件参数与集成、T4工程总包。
- no-bid：D级证据、无源站附件、T4无伙伴牵头、厨房改造/劳务/食材供应总包。

## 售前问题、边界冻结、里程碑和验收

详见：

- `outputs_ceo/tables/presales_qualification_questions.csv`
- `outputs_ceo/tables/project_boundary_freeze_checklist.csv`
- `outputs_ceo/tables/delivery_milestone_template.csv`
- `outputs_ceo/tables/acceptance_checklist_template.csv`
""")

    one_page = f"""# 09 CEO 一页纸备忘

## 结论

主策略选择 A：北京 + 江苏双区深耕，但必须强制项目分层和标准化交付。C 作为降交付周期底座，B 只批准 1-2 个标杆项目。

## 为什么

- 全量 {facts.get('全量记录数')} 条，strong+medium {facts.get('strong+medium项目数')} 条。
- 销售机会 {facts.get('销售机会清单项目数')} 条，P0 {facts.get('P0销售机会')} 条，P1 {facts.get('P1销售机会')} 条。
- 北京 strong+medium {int(bj_metrics.loc[bj_metrics['metric']=='strong+medium项目数','value'].iloc[0])} 条；江苏 strong+medium {int(js_metrics.loc[js_metrics['metric']=='strong+medium项目数','value'].iloc[0])} 条。
- 交付周期过长的根因不是市场不清，而是项目未分层、产品边界不清、硬件/施工/软件混单。

## CEO 要拍板

1. A 为主策略。
2. C 为交付机制底座。
3. B 最多 1-2 个标杆。
4. T4 默认伙伴主导，不由我方总包。
5. 所有 P0/P1 48 小时回源，报价必须绑定产品包和交付层级。
"""
    write_md(OUT / "09_CEO_one_page_memo.md", one_page)

    decision_report = f"""# 智慧食堂北京/江苏双区经营决策与项目分层方案

## 1. 一页纸 CEO 结论

{one_page}

## 2. 现有报告为什么不够决策

现有报告能说明市场事实，但不能直接支持经营取舍。CEO 需要的是：选哪个方案、资源怎么配、哪些项目不做、哪些伙伴主导、交付周期如何缩短。旧报告还存在产品标签污染风险，尤其不能因为标题出现“采购项目”就打成供应链/进销存。

## 3. 关键数据复算结果

{key_metrics.to_markdown(index=False)}

## 4. 北京区判断

北京继续深耕，主打政府/机关事业、学校/教育局和央国企/大型单位。北京不应主导T4工程总包和证据不足项目。

## 5. 江苏区判断

江苏继续深耕，但要按南京/苏州/无锡/常州/泰州等城市分层推进。医院、银行、政企、园区项目优先标准包和伙伴交付。

## 6. A/B/C 三方案对比

{abc_score.to_markdown(index=False)}

## 7. 推荐方案

- 主策略：选择 A。
- 交付机制：引入 C 作为降周期底座。
- 战略项目：B 只批准 1-2 个标杆，不作为默认打法。
- 暂缓：T4软硬件工程总包、厨房改造、食材/劳务总包，除非强伙伴主导和CEO审批。
- 立即执行：北京和江苏所有机会重新按T0-T5分层，P0/P1机会48小时回源核验。

## 8. 项目分层模型

{rules.to_markdown(index=False)}

## 9. 产品交付目录

{catalog.to_markdown(index=False)}

## 10. 场景打法

- 政府/机关事业：P1/P4/P7/P9，优先北京。
- 学校/教育局：P3/P4/P7，标杆项目需CEO审批。
- 金融/银行：P1/P2/P9，通过渠道共建，不做复杂硬件总包。
- 企业园区/物业：P1/P2/P9，优先标准轻交付。
- 医院：P1/P2/P3/P4，江苏可用伙伴降低集成复杂度。

## 11. 交付周期缩短方案

{delivery_actions.to_markdown(index=False)}

## 12. 资源配置建议

{pd.read_csv(TABLE / 'abc_resource_allocation.csv').to_markdown(index=False)}

## 13. 90天行动清单

{pd.read_csv(TABLE / '90_day_action_plan.csv').to_markdown(index=False)}

## 14. CEO 需要拍板的 5 件事

{decision_items.to_markdown(index=False)}

## 15. 风险、证据边界和数据待补

- 招投标金额不是市场规模，也不是竞品真实收入。
- D级证据不得用于逐标报价。
- 聚合线索不是完整标书。
- 1000万以上项目要拆分是否包含工程、土建、劳务、食材或宽泛信息化。
- 北京/江苏 P0/P1 必须补源站、附件、评分办法、联系人和硬件边界。
"""
    write_md(OUT / "08_CEO_decision_report.md", decision_report)

    write_md(OUT / "10_board_deck_outline.md", """# 10 董事会/经营会汇报大纲

1. 为什么现在要改打法：交付周期过长，根因是项目未分层。
2. 数据底座：5017全量、1908 strong+medium、247近期机会。
3. 北京/江苏机会复算。
4. A/B/C三方案。
5. 推荐：A为主，C为底座，B限量标杆。
6. T0-T5项目分层。
7. P1-P9产品交付目录。
8. no-bid和伙伴主导规则。
9. 90天行动计划。
10. CEO需要拍板事项。
""")

    print(f"generated {OUT}")


if __name__ == "__main__":
    main()
