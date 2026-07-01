from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import ACTIVE_STAGES, CHART_DIR, CONFIG_DIR, OUTPUT_DIR, SOURCE_FILES, STAGE_ORDER, TABLE_DIR, TARGET_REGIONS
from .io_utils import ensure_dirs, read_csv, read_yaml, write_markdown, write_table
from .normalization import split_multi
from .tagging import supplier_group


def active_subset(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["relevance_level"].isin(["strong", "medium"])].copy()


def explode_modules(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in df.iterrows():
        modules = split_multi(r.get("product_modules"))
        if not modules:
            modules = ["未识别"]
        for module in modules:
            d = r.to_dict()
            d["module"] = module
            rows.append(d)
    return pd.DataFrame(rows)


def amount_sum(series: pd.Series) -> float:
    return float(pd.to_numeric(series, errors="coerce").fillna(0).sum())


def write_market_analysis(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    ensure_dirs(TABLE_DIR)
    sm = active_subset(df)
    stage_summary = (
        df.groupby("stage", dropna=False)
        .agg(project_count=("record_id", "count"), amount_total_yuan=("amount_normalized_yuan", amount_sum))
        .reset_index()
    )
    stage_summary["stage"] = pd.Categorical(stage_summary["stage"], STAGE_ORDER + ["其他"], ordered=True)
    stage_summary = stage_summary.sort_values("stage")
    trend = (
        df.groupby(["year", "quarter", "month"], dropna=False)
        .agg(
            project_count=("record_id", "count"),
            strong_count=("relevance_level", lambda s: (s == "strong").sum()),
            strong_medium_count=("relevance_level", lambda s: s.isin(["strong", "medium"]).sum()),
            budget_total_yuan=("project_budget", amount_sum),
            winning_total_yuan=("winning_amount", amount_sum),
        )
        .reset_index()
        .sort_values(["year", "month"])
    )
    recent = sm[sm["stage"].isin(ACTIVE_STAGES)].sort_values("publish_date", ascending=False).head(300)
    recent_cols = [
        "record_id",
        "project_name",
        "stage",
        "publish_date",
        "province",
        "city",
        "buyer_name",
        "buyer_type",
        "project_budget",
        "relevance_level",
        "product_modules",
        "evidence_level",
        "source_url",
    ]
    write_table(stage_summary, TABLE_DIR / "market_stage_summary.csv")
    write_table(trend, TABLE_DIR / "market_time_trend.csv")
    write_table(recent[recent_cols], TABLE_DIR / "recent_opportunity_list.csv")
    text = f"""# 模块A：市场规模与阶段结构

## 结论

- 全量去重市场记录：{len(df):,} 条。
- strong 项目：{(df['relevance_level'] == 'strong').sum():,} 条。
- strong + medium 项目：{len(sm):,} 条。
- 当前数据同时覆盖中标/合同等历史成交信号与采购意向/招标公告等销售线索，但证据层级以授权导出和部分公开详情为主；逐标报价必须回源核验。
- 近期机会清单已按采购意向、招标公告、意见征集、重新招标等阶段输出到 `outputs/tables/recent_opportunity_list.csv`。

## 阶段分布

{stage_summary.to_markdown(index=False)}

## 时间趋势口径

趋势表按 `year + quarter + month` 聚合，金额拆分预算金额和中标金额；异常大额不删除，只在主表与质量报告中标记。
"""
    write_markdown(text, OUTPUT_DIR / "analysis_market_scale.md")
    return {"market_stage_summary": stage_summary, "market_time_trend": trend, "recent_opportunity_list": recent}


def write_region_analysis(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    sm = active_subset(df)
    province = (
        df.groupby("province", dropna=False)
        .agg(project_count=("record_id", "count"), strong_medium_count=("relevance_level", lambda s: s.isin(["strong", "medium"]).sum()), amount_total_yuan=("amount_normalized_yuan", amount_sum), evidence_ab_count=("evidence_level", lambda s: s.isin(["A", "B"]).sum()))
        .reset_index()
        .sort_values(["strong_medium_count", "project_count"], ascending=False)
    )
    city = (
        sm.groupby(["province", "city"], dropna=False)
        .agg(project_count=("record_id", "count"), amount_total_yuan=("amount_normalized_yuan", amount_sum), evidence_ab_count=("evidence_level", lambda s: s.isin(["A", "B"]).sum()))
        .reset_index()
        .sort_values("project_count", ascending=False)
    )
    buyer = (
        sm.groupby("scene_type", dropna=False)
        .agg(project_count=("record_id", "count"), budget_total_yuan=("project_budget", amount_sum), winning_total_yuan=("winning_amount", amount_sum), amount_total_yuan=("amount_normalized_yuan", amount_sum))
        .reset_index()
        .sort_values("project_count", ascending=False)
    )
    recent = sm[sm["stage"].isin(ACTIVE_STAGES)]
    priority_rows = []
    for _, r in province.iterrows():
        p = r["province"]
        recent_count = len(recent[recent["province"] == p])
        evidence_rate = r["evidence_ab_count"] / r["project_count"] if r["project_count"] else 0
        if r["strong_medium_count"] >= province["strong_medium_count"].quantile(0.75) and evidence_rate >= 0.5 and recent_count > 0:
            priority = "P0"
        elif r["strong_medium_count"] >= province["strong_medium_count"].quantile(0.45) or r["amount_total_yuan"] >= province["amount_total_yuan"].quantile(0.75):
            priority = "P1"
        else:
            priority = "P2"
        priority_rows.append({"province": p, "priority": priority, "project_count": r["project_count"], "strong_medium_count": r["strong_medium_count"], "recent_opportunities": recent_count, "evidence_ab_rate": round(evidence_rate, 2), "amount_total_yuan": r["amount_total_yuan"], "is_target_region": p in TARGET_REGIONS})
    region_priority = pd.DataFrame(priority_rows).sort_values(["priority", "strong_medium_count"], ascending=[True, False])
    for name, table in [("province_summary", province), ("city_summary", city), ("buyer_type_summary", buyer), ("region_priority", region_priority)]:
        write_table(table, TABLE_DIR / f"{name}.csv")
    text = f"""# 模块B：区域与客户场景分析

## 结论

- strong + medium 子集按省市和场景统计，优先级规则综合项目量、A/B 级证据占比和近期机会。
- 重点关注区域包含用户指定省份及数据中高频省份，具体优先级见 `outputs/tables/region_priority.csv`。

## 需求方场景分布

{buyer.to_markdown(index=False)}
"""
    write_markdown(text, OUTPUT_DIR / "analysis_region_buyer.md")
    return {"province_summary": province, "city_summary": city, "buyer_type_summary": buyer, "region_priority": region_priority}


def write_product_analysis(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    sm = active_subset(df)
    exploded = explode_modules(sm)
    summary = (
        exploded.groupby("module")
        .agg(project_count=("record_id", "nunique"), budget_total_yuan=("project_budget", amount_sum), winning_total_yuan=("winning_amount", amount_sum), amount_total_yuan=("amount_normalized_yuan", amount_sum), typical_project=("project_name", "first"))
        .reset_index()
        .sort_values("project_count", ascending=False)
    )
    cross = pd.pivot_table(exploded, index="scene_type", columns="module", values="record_id", aggfunc="nunique", fill_value=0).reset_index()
    opportunity = summary.copy()
    opportunity["product_opportunity"] = opportunity.apply(lambda r: "P0：高频能力，优先产品化与投标材料沉淀" if r["project_count"] >= summary["project_count"].quantile(0.75) else ("P1：场景组合能力，补参数库和案例" if r["project_count"] >= summary["project_count"].quantile(0.4) else "P2：继续观察或作为组合能力"), axis=1)
    opportunity["bid_value"] = opportunity["module"].map({
        "前厅结算与消费": "提升结算效率和入口粘性，适合基础包。",
        "营养健康": "形成差异化，适合学校和医院场景加分。",
        "食安监管": "监管刚需，适合教育局/政府平台型项目。",
        "采购进销存/供应链": "绑定经费、供应商和食材闭环，适合扩展包。",
        "监管平台/数据大屏": "面向领导驾驶舱和多点监管，适合平台包。",
    }).fillna("作为组合能力进入方案和参数响应。")
    for name, table in [("product_module_summary", summary), ("product_scene_cross", cross), ("product_opportunity_map", opportunity)]:
        write_table(table, TABLE_DIR / f"{name}.csv")
    text = f"""# 模块C：产品模块与需求画像分析

## 结论

- 市场购买不是单一“智慧食堂系统”，而是结算入口、食安监管、营养健康、采购进销存、视频AI/硬件、监管大屏与持续服务的组合。
- 产品机会地图已输出到 `outputs/tables/product_opportunity_map.csv`，用于产品包和投标材料优先级。

## 产品模块摘要

{summary.head(20).to_markdown(index=False)}
"""
    write_markdown(text, OUTPUT_DIR / "analysis_product_modules.md")
    return {"product_module_summary": summary, "product_scene_cross": cross, "product_opportunity_map": opportunity}


def write_competitor_analysis(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    sm = active_subset(df)
    competitor_source = read_csv(SOURCE_FILES["competitor_summary"])
    base = sm[sm["competitor_group"].notna() & (sm["competitor_group"].astype(str).str.strip() != "")].copy()
    summary = (
        base.groupby(["competitor_group", "competitor_type"], dropna=False)
        .agg(project_count=("record_id", "nunique"), budget_total_yuan=("project_budget", amount_sum), winning_total_yuan=("winning_amount", amount_sum), amount_total_yuan=("amount_normalized_yuan", amount_sum), latest_project_date=("publish_date", "max"), typical_project=("project_name", "first"))
        .reset_index()
        .sort_values("project_count", ascending=False)
    )
    if not competitor_source.empty:
        aliases = read_yaml(CONFIG_DIR / "competitor_aliases.yml")
        source = competitor_source.rename(columns={"company_name": "competitor_group", "amount_total_yuan": "source_amount_total_yuan", "project_count": "source_project_count"})
        source[["competitor_group", "source_competitor_type"]] = source["competitor_group"].apply(lambda x: pd.Series(supplier_group(x, aliases)))
        summary = summary.merge(source[["competitor_group", "source_competitor_type", "competitor_class", "segment", "priority", "source_project_count", "source_amount_total_yuan", "sample_project"]], on="competitor_group", how="outer")
        summary["competitor_type"] = summary["competitor_type"].fillna(summary["source_competitor_type"])
        summary["project_count"] = pd.concat([pd.to_numeric(summary["project_count"], errors="coerce"), pd.to_numeric(summary["source_project_count"], errors="coerce")], axis=1).max(axis=1).fillna(0)
        summary["amount_total_yuan"] = pd.concat([pd.to_numeric(summary["amount_total_yuan"], errors="coerce"), pd.to_numeric(summary["source_amount_total_yuan"], errors="coerce")], axis=1).max(axis=1).fillna(0)
        summary["typical_project"] = summary["typical_project"].fillna(summary["sample_project"])
    summary = summary.sort_values(["project_count", "amount_total_yuan"], ascending=False)
    region = pd.pivot_table(base, index="competitor_group", columns="province", values="record_id", aggfunc="nunique", fill_value=0).reset_index()
    scene = pd.pivot_table(base, index="competitor_group", columns="scene_type", values="record_id", aggfunc="nunique", fill_value=0).reset_index()
    product = pd.pivot_table(explode_modules(base), index="competitor_group", columns="module", values="record_id", aggfunc="nunique", fill_value=0).reset_index()
    battlecard = summary[["competitor_group", "competitor_type", "project_count", "amount_total_yuan", "latest_project_date", "typical_project"]].copy()
    battlecard["relationship_to_us"] = battlecard["competitor_type"].map({
        "智慧食堂整体方案商": "直接竞争",
        "智慧校园/一卡通厂商": "可合作/直接竞争",
        "团餐管理系统厂商": "直接竞争",
        "食安监管平台厂商": "可合作/生态集成商",
        "支付/金融机构": "渠道伙伴",
        "安防/硬件厂商": "硬件伙伴",
        "物联网/集成商": "生态集成商",
    }).fillna("需要继续观察")
    battlecard["action"] = "按证据等级回源核验典型项目，提炼参数和评分项；金额仅作为招投标信号。"
    for name, table in [("competitor_summary", summary), ("competitor_region_cross", region), ("competitor_scene_cross", scene), ("competitor_product_cross", product), ("competitor_battlecard", battlecard)]:
        write_table(table, TABLE_DIR / f"{name}.csv")
    text = f"""# 模块D：竞品格局分析

## 结论

- 竞品金额合计只代表招投标信号，不代表真实收入。
- 南京小牛、雄伟科技、派客朴食、满客宝/正奇晟业、浙江云澎更接近智慧食堂或团餐系统直接竞品。
- 正元智慧、新开普偏智慧校园/一卡通入口；银联商务偏支付结算；海康威视、TP-LINK 等偏硬件与生态。

## 竞品摘要

{summary.head(20).to_markdown(index=False)}
"""
    write_markdown(text, OUTPUT_DIR / "analysis_competitors.md")
    return {"competitor_summary": summary, "competitor_region_cross": region, "competitor_scene_cross": scene, "competitor_product_cross": product, "competitor_battlecard": battlecard}


def write_price_analysis(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    sm = active_subset(df)
    price_by_scene = sm.groupby("scene_type").agg(project_count=("record_id", "count"), budget_median=("project_budget", "median"), winning_median=("winning_amount", "median"), amount_total_yuan=("amount_normalized_yuan", amount_sum)).reset_index()
    exploded = explode_modules(sm)
    price_by_product = exploded.groupby("module").agg(project_count=("record_id", "nunique"), budget_median=("project_budget", "median"), winning_median=("winning_amount", "median"), amount_total_yuan=("amount_normalized_yuan", amount_sum)).reset_index()
    price_by_region = sm.groupby("province").agg(project_count=("record_id", "count"), budget_median=("project_budget", "median"), winning_median=("winning_amount", "median"), amount_total_yuan=("amount_normalized_yuan", amount_sum)).reset_index().sort_values("project_count", ascending=False)
    bins = [0, 100000, 500000, 1000000, 3000000, 5000000, 10000000, float("inf")]
    labels = ["10万以下", "10-50万", "50-100万", "100-300万", "300-500万", "500-1000万", "1000万以上"]
    bucket_df = sm.copy()
    bucket_df["amount_bucket"] = pd.cut(pd.to_numeric(bucket_df["amount_normalized_yuan"], errors="coerce"), bins=bins, labels=labels, right=False)
    bucket = bucket_df.groupby("amount_bucket", observed=False).agg(project_count=("record_id", "count"), amount_total_yuan=("amount_normalized_yuan", amount_sum)).reset_index()
    outliers = sm[(sm["amount_outlier_flag"] == True) | (sm["amount_low_flag"] == True)].sort_values("amount_normalized_yuan", ascending=False)
    for name, table in [("price_by_scene", price_by_scene), ("price_by_product_module", price_by_product), ("price_by_region", price_by_region), ("amount_bucket_summary", bucket), ("price_outliers", outliers)]:
        write_table(table, TABLE_DIR / f"{name}.csv")
    text = f"""# 模块E：价格与预算分析

## 结论

- 价格分析以 strong + medium 子集为主，异常大额不剔除但已进入 `price_outliers.csv`。
- 1000 万以上项目可能包含土建、宽泛信息化、餐饮服务承包或系统集成，不能直接作为智慧食堂真实市场规模。
- 价格包建议：基础结算包、营养增强包、食安进销存扩展包、教育局监管平台包、软硬件集成项目包、运维服务包。
"""
    write_markdown(text, OUTPUT_DIR / "analysis_price_budget.md")
    return {"price_by_scene": price_by_scene, "price_by_product_module": price_by_product, "price_by_region": price_by_region, "amount_bucket_summary": bucket, "price_outliers": outliers}


def write_case_analysis() -> dict[str, pd.DataFrame]:
    tables = {
        "case_haidain_function_items": read_csv(SOURCE_FILES["haidian_software"]),
        "case_haidain_hardware_items": read_csv(SOURCE_FILES["haidian_items"]),
        "case_yangguangzhiyuan_projects": read_csv(SOURCE_FILES["yangguang_projects"]),
        "case_yangguangzhiyuan_module_cluster": read_csv(SOURCE_FILES["case_clusters"]),
    }
    for name, table in tables.items():
        write_table(table, TABLE_DIR / f"{name}.csv")
    haidian_hw = tables["case_haidain_hardware_items"]
    yg = tables["case_yangguangzhiyuan_projects"]
    write_markdown(
        f"""# 模块F：海淀区校园食安项目拆解

## 结论

海淀项目不是单一食堂系统，而是教委监管平台、学校端食安管理、视频AI、物联网设备、学校现场基础硬件、厨具/晨检等硬件、系统集成、评分与验收材料的组合项目。

## 数据口径

- 软硬件/功能行：{len(haidian_hw):,} 行。
- 来源：`{SOURCE_FILES['haidian_items']}` 与同目录软件、评分关键点表。

## 对我方启发

- 不能只报软件，需要同时准备硬件参数库、品牌兼容说明、实施交付和验收材料。
- 食安台账、明厨亮灶/AI巡检、采购进销存、营养食谱和多端监管要作为一个监管闭环表达。
""",
        OUTPUT_DIR / "analysis_case_haidain_food_safety.md",
    )
    write_markdown(
        f"""# 模块F：阳光智园教育局监管型项目拆解

## 结论

阳光智园相关项目更偏学校膳食经费管理、食材集采/采购、营养食谱、食品安全智慧管理云平台、明厨亮灶/AI巡检、日常台账，以及教育局、学校、供应商、家长多端协同。

## 数据口径

- 项目数：{len(yg):,} 个。
- 来源：`{SOURCE_FILES['yangguang_projects']}` 与功能池/聚类表。

## 对我方启发

- 学校/教育局方案必须把经费监管、供应商履约、营养、食安、明厨亮灶和家长透明放进同一张方案地图。
""",
        OUTPUT_DIR / "analysis_case_yangguangzhiyuan.md",
    )
    return tables


def write_bidding_strategy(df: pd.DataFrame, region_priority: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    sm = active_subset(df)
    scene = sm.groupby("scene_type").agg(project_count=("record_id", "count"), amount_total_yuan=("amount_normalized_yuan", amount_sum), recent_count=("stage", lambda s: s.isin(ACTIVE_STAGES).sum())).reset_index()
    scene["priority"] = scene.apply(lambda r: "P0" if r["project_count"] >= scene["project_count"].quantile(0.65) else ("P1" if r["amount_total_yuan"] >= scene["amount_total_yuan"].quantile(0.5) else "P2"), axis=1)
    packages = pd.DataFrame(
        [
            ["P0", "基础结算包", "刷脸/刷卡/扫码/称重/RFID/视觉识别结算 + 支付/一卡通兼容", "10-100万项目和改造增购"],
            ["P0", "营养增强包", "营养食谱、带量菜谱、营养报告、学生营养分析、家校透明", "学校/医院差异化加分"],
            ["P0", "食安进销存扩展包", "留样、晨检、健康证、台账、采购验收、库存、溯源、农残检测", "教育局/政府监管项目"],
            ["P1", "教育局监管平台包", "多校监管、风险预警、供应商履约、经费监管、数据大屏", "平台型项目"],
            ["P1", "集团/园区食堂监管包", "多食堂运营、员工餐结算、库存、报表复盘", "企业园区/物业"],
            ["P1", "金融支付联合场景包", "支付清结算、银行渠道、员工餐/校园餐入口", "银行渠道共建"],
        ],
        columns=["priority", "package", "scope", "target_scene"],
    )
    qual = pd.DataFrame(
        [
            ["公司资质", "营业执照、相关经营范围、政府采购资格", "投标前"],
            ["软件著作权", "智慧食堂/食安监管/营养/进销存/结算相关软著", "P0"],
            ["信息安全", "等保、数据安全、接口安全说明", "P0"],
            ["食安能力证明", "留样、晨检、台账、整改闭环能力材料", "P0"],
            ["硬件检测报告", "智能秤、摄像机、留样柜、终端等兼容和检测材料", "P1"],
            ["项目案例", "只能使用我方真实案例；招投标记录不得冒充我方案例", "P0"],
            ["售后服务承诺", "响应时间、本地化服务、培训方案、运维方案", "P0"],
            ["接口对接说明", "一卡通、支付、视频、IoT、第三方硬件接口", "P0"],
        ],
        columns=["item", "requirement", "priority"],
    )
    risks = pd.DataFrame(
        [
            ["证据等级不足", "B/C/D 级记录逐标报价前必须回源核验", "高"],
            ["硬件参数无法满足", "建立参数库和替代型号矩阵", "高"],
            ["接口对接不清", "提前出接口清单和联调边界", "高"],
            ["报价口径不完整", "软件、硬件、实施、运维、培训分项报价", "高"],
            ["资质或案例不匹配", "案例必须区分我方成交和市场招投标信号", "高"],
            ["忽视多角色需求", "教育局/学校/供应商/家长端要分别响应", "中"],
        ],
        columns=["risk", "mitigation", "severity"],
    )
    for name, table in [("scene_priority", scene), ("product_package_strategy", packages), ("qualification_checklist", qual), ("bid_risk_checklist", risks)]:
        write_table(table, TABLE_DIR / f"{name}.csv")
    write_markdown(
        f"""# 模块G：投标策略分析

## 结论

- 优先打 P0：前厅结算入口 + 营养健康差异化；校园食安监管平台。
- P1 补强硬件参数库、集成商生态和金融/银行渠道共建。
- 任何逐标响应前必须核验证据等级、评分办法、附件和硬件参数，不能把聚合线索当完整标书。

## 目标场景优先级

{scene.to_markdown(index=False)}
""",
        OUTPUT_DIR / "analysis_bidding_strategy.md",
    )
    return {"scene_priority": scene, "product_package_strategy": packages, "qualification_checklist": qual, "bid_risk_checklist": risks}


def write_sales_opportunities(df: pd.DataFrame) -> pd.DataFrame:
    sm = active_subset(df)
    opp = sm[sm["stage"].isin(ACTIVE_STAGES)].copy()
    def priority(row: pd.Series) -> str:
        budget = pd.to_numeric(row.get("project_budget"), errors="coerce")
        has_budget = pd.notna(budget) and budget > 0
        if row["relevance_level"] == "strong" and row["evidence_level"] in {"A", "B"} and has_budget and row["scene_type"] in {"学校/教育局", "政府/机关事业", "金融/银行"}:
            return "P0"
        if row["relevance_level"] in {"strong", "medium"} and row["evidence_level"] in {"A", "B", "C"}:
            return "P1"
        return "P2"
    opp["priority"] = opp.apply(priority, axis=1)
    opp["opportunity_id"] = [f"OPP-{i:04d}" for i in range(1, len(opp) + 1)]
    opp["suggested_action"] = opp["priority"].map({"P0": "48小时内回源核验并联系采购人/代理机构", "P1": "本周内补正文/附件并纳入区域销售池", "P2": "排队回源，先不投入售前方案"}).fillna("排队观察")
    opp["reason"] = opp.apply(lambda r: f"{r['relevance_level']}；{r['evidence_level']}级证据；{r['scene_type']}；阶段={r['stage']}", axis=1)
    opp["next_step"] = "核验源站/附件、确认预算和评分办法、匹配产品包、补联系人"
    cols = ["opportunity_id", "project_name", "stage", "publish_date", "province", "city", "buyer_name", "buyer_type", "project_budget", "relevance_level", "product_modules", "evidence_level", "source_url", "suggested_action", "priority", "reason", "next_step"]
    opp = opp[cols].sort_values(["priority", "publish_date"], ascending=[True, False])
    write_table(opp, OUTPUT_DIR / "sales_opportunity_list.csv")
    write_table(opp, OUTPUT_DIR / "sales_opportunity_list.xlsx")
    write_markdown(
        f"""# 模块H：销售线索与近期机会

## 结论

- 可跟进阶段包括采购意向、招标公告、意见征集、重新招标。
- 共筛出近期机会 {len(opp):,} 条，其中 P0 {len(opp[opp['priority']=='P0']):,} 条、P1 {len(opp[opp['priority']=='P1']):,} 条、P2 {len(opp[opp['priority']=='P2']):,} 条。
- P0 机会必须在 48 小时内完成源站/附件、预算、评分办法和联系人核验。
""",
        OUTPUT_DIR / "analysis_sales_opportunities.md",
    )
    return opp
