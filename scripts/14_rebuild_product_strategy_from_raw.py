#!/usr/bin/env python3
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
TABLES = OUT / "tables"
RAW_BASE = ROOT / "data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market"


CAPABILITY_KEYWORDS: dict[str, list[str]] = {
    "A1 前厅交易结算入口": ["刷脸", "刷卡", "扫码", "消费", "结算", "支付", "一卡通", "校园卡", "称重", "RFID", "视觉识别", "点餐", "订餐", "预约", "充值", "评价", "档口", "取餐", "叫号"],
    "A2 营养健康与带量菜谱": ["营养", "带量菜谱", "营养食谱", "食谱", "菜谱", "配餐", "膳食", "营养素", "营养报告", "推荐菜品", "学生营养", "家校"],
    "A3 学校/食堂食安日常闭环": ["食安", "食品安全", "晨检", "健康证", "留样", "陪餐", "消毒", "台账", "整改", "废弃物", "卫生检查", "培训", "风险预警"],
    "A4 采购进销存与供应链": ["采购计划", "采购管理", "采购订单", "采购单", "采购用量", "采购价格", "食材采购", "进销存", "供应商", "商品", "报价", "比价", "配送验收", "验收入库", "入库", "出库", "盘点", "库存", "库房", "溯源", "农残", "价格分析"],
    "A5 明厨亮灶/视频AI/物联硬件": ["明厨亮灶", "AI", "巡检", "行为识别", "摄像", "NVR", "硬盘录像机", "交换机", "POE", "传感", "温湿度", "网关", "物联", "留样柜", "智能秤", "识别算法"],
    "A6 教育局/集团监管平台": ["监管", "教育局", "教委", "多校", "多食堂", "集团", "大屏", "驾驶舱", "学校端", "供应商端", "家长端", "移动端", "经费监管", "履约"],
    "A7 运维维保与持续服务": ["运维", "维保", "维护", "升级", "云服务", "租用", "运营服务", "售后", "培训", "巡检服务"],
    "A8 硬件基础设施与集成": ["设备", "硬件", "厨具", "机柜", "路由器", "布线", "安装", "调试", "集成", "终端", "一体机", "手持机"],
}


PRODUCT_STRATEGY = {
    "A1 前厅交易结算入口": {
        "product_layer": "P1 标准交易底座",
        "build_mode": "自研主导，保留支付/一卡通接口适配",
        "2026_priority": "P0",
        "why": "成交路径短、客单可控，是医院/机关/园区/金融渠道切入点。",
        "deliverable": "标准收银/称重/刷脸/扫码/一卡通接口包，7-15天可交付。",
    },
    "A2 营养健康与带量菜谱": {
        "product_layer": "P1+ 差异化增强层",
        "build_mode": "自研主导，作为康比特差异化，不单独孤立售卖",
        "2026_priority": "P0",
        "why": "营养在招投标中常与带量菜谱、采购计划、家校透明绑定，是差异化加分项。",
        "deliverable": "带量菜谱、营养分析、营养报告、采购用量联动、家校透明组件。",
    },
    "A3 学校/食堂食安日常闭环": {
        "product_layer": "P2 食安供应链主包",
        "build_mode": "自研主导，硬件采集伙伴适配",
        "2026_priority": "P0",
        "why": "海淀和阳光智园明细显示食安台账、留样、晨检、整改闭环是监管型项目核心。",
        "deliverable": "健康证、晨检、留样、消毒、陪餐、台账、整改、风险预警闭环。",
    },
    "A4 采购进销存与供应链": {
        "product_layer": "P2 食安供应链主包",
        "build_mode": "自研主导，财务/ERP深接口阶段化处理",
        "2026_priority": "P0",
        "why": "阳光智园功能池中采购/库房/价格/供应商信号最高，是教育局监管和集团食堂的预算理由。",
        "deliverable": "商品库、供应商资质、采购计划、报价比价、验收入库、库存盘点、价格分析、溯源。",
    },
    "A5 明厨亮灶/视频AI/物联硬件": {
        "product_layer": "P2/P3 硬件生态层",
        "build_mode": "伙伴主导硬件，我方做数据接入、告警和闭环",
        "2026_priority": "P1",
        "why": "需求高但硬件参数和施工风险高，应转成生态接口和参数库，不吞硬件总包风险。",
        "deliverable": "摄像机/NVR/AI算法终端/温湿度/留样柜/智能秤接入规范和伙伴清单。",
    },
    "A6 教育局/集团监管平台": {
        "product_layer": "P3 监管/集团平台",
        "build_mode": "项目制自研+配置，严格分期",
        "2026_priority": "P1",
        "why": "金额高、战略价值高，但周期长，必须限定为少量标杆，不作为自然完成2000万的主力。",
        "deliverable": "教育局/集团监管端、学校端、供应商端、家长端、数据大屏、经费/履约监管。",
    },
    "A7 运维维保与持续服务": {
        "product_layer": "P0 续费增购包",
        "build_mode": "客户成功主导，产品提供续费清单和升级包",
        "2026_priority": "P0",
        "why": "最快确收、毛利相对稳，是补齐6-12月现金节奏的底盘。",
        "deliverable": "云服务、系统升级、数据运营、设备维保、培训复盘、二期模块增购。",
    },
    "A8 硬件基础设施与集成": {
        "product_layer": "生态/交付边界",
        "build_mode": "伙伴主导，我方只做软件和接口责任边界",
        "2026_priority": "P2",
        "why": "海淀案例显示硬件金额巨大但不是我方软件能力核心，容易拖累毛利与验收。",
        "deliverable": "硬件参数库、兼容清单、伙伴报价模板、no-bid规则。",
    },
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def text_join(row: pd.Series, cols: list[str]) -> str:
    return " ".join(str(row.get(c, "")) for c in cols if pd.notna(row.get(c, "")))


def evidence_from_tier(tier: str) -> str:
    if tier in {"source_origin_public_fetch", "local_public_raw_html"}:
        return "A"
    if tier == "authorized_export_body":
        return "B"
    if tier == "origin_candidate_snippet":
        return "C"
    return "D"


def hit_capabilities(text: str) -> list[str]:
    hits = []
    for capability, kws in CAPABILITY_KEYWORDS.items():
        if any(k.lower() in text.lower() for k in kws):
            hits.append(capability)
    return hits


def add_signal_rows(rows: list[dict], *, source: str, source_file: str, project_id: str, project_name: str, text: str, evidence_level: str, amount_wan: float | None = None, scene_type: str | None = None, row_ref: str | None = None) -> None:
    caps = hit_capabilities(text)
    if not caps:
        return
    for cap in caps:
        rows.append({
            "source_dataset": source,
            "source_file": source_file,
            "project_id": project_id,
            "project_name": project_name,
            "scene_type": scene_type or "",
            "capability": cap,
            "evidence_level": evidence_level,
            "amount_wan": amount_wan,
            "row_ref": row_ref or "",
            "evidence_text": re.sub(r"\s+", " ", text).strip()[:500],
        })


def build_raw_signal_detail() -> pd.DataFrame:
    rows: list[dict] = []

    unified_path = OUT / "unified_smart_canteen_tender.csv"
    unified = read_csv(unified_path)
    if not unified.empty:
        unified = unified[unified["relevance_level"].isin(["strong", "medium"])].copy()
        text_cols = [
            "project_name", "buyer_name", "scene_type", "product_category", "product_modules",
            "hardware_items", "software_functions", "ai_functions", "nutrition_functions",
            "food_safety_functions", "supply_chain_functions", "payment_functions",
            "supervision_functions", "operation_service_functions", "relevance_reason",
        ]
        for _, r in unified.iterrows():
            is_outlier = str(r.get("amount_outlier_flag", "")).lower() in {"true", "1", "yes"}
            amount_yuan = pd.to_numeric(r.get("amount_normalized_yuan"), errors="coerce")
            add_signal_rows(
                rows,
                source="unified_strong_medium_tenders",
                source_file=str(unified_path),
                project_id=str(r.get("record_id", "")),
                project_name=str(r.get("project_name", "")),
                text=text_join(r, text_cols),
                evidence_level=str(r.get("evidence_level", "")),
                amount_wan=(amount_yuan / 10000 if pd.notna(amount_yuan) and not is_outlier else None),
                scene_type=str(r.get("scene_type", "")),
            )

    item_path = RAW_BASE / "process/bottom_up_deep_dive/product_item_signal_full.csv"
    items = read_csv(item_path)
    if not items.empty:
        for i, r in items.iterrows():
            add_signal_rows(
                rows,
                source="bottom_up_product_items",
                source_file=str(item_path),
                project_id=str(r.get("market_record_id", "")),
                project_name=str(r.get("project_name", "")),
                text=text_join(r, ["project_name", "item_name", "category_guess"]),
                evidence_level=evidence_from_tier(str(r.get("evidence_tier", ""))),
                row_ref=str(i + 2),
            )

    haidian_sw_path = RAW_BASE / "process/school_food_safety_cases/haidian_software_requirements.csv"
    haidian_sw = read_csv(haidian_sw_path)
    if not haidian_sw.empty:
        for _, r in haidian_sw.iterrows():
            add_signal_rows(
                rows,
                source="haidian_software_requirements",
                source_file=str(haidian_sw_path),
                project_id="case-haidian",
                project_name="海淀区校园食安监管项目",
                text=text_join(r, ["section", "module", "cluster", "requirement", "bid_key_signal"]),
                evidence_level="A",
                amount_wan=None,
                scene_type="学校/教育局",
                row_ref=str(r.get("row_no", "")),
            )

    haidian_item_path = RAW_BASE / "process/school_food_safety_cases/haidian_items.csv"
    haidian_items = read_csv(haidian_item_path)
    if not haidian_items.empty:
        for _, r in haidian_items.iterrows():
            add_signal_rows(
                rows,
                source="haidian_item_bom",
                source_file=str(haidian_item_path),
                project_id="case-haidian",
                project_name="海淀区校园食安监管项目",
                text=text_join(r, ["item_name", "item_type", "cluster", "manufacturer", "brand", "model", "key_parameters"]),
                evidence_level="A",
                amount_wan=(pd.to_numeric(r.get("amount_yuan"), errors="coerce") / 10000 if pd.notna(r.get("amount_yuan")) else None),
                scene_type="学校/教育局",
                row_ref=str(r.get("seq", "")),
            )

    yg_path = RAW_BASE / "process/school_food_safety_cases/yangguang_function_pool.csv"
    yg = read_csv(yg_path)
    if not yg.empty:
        for _, r in yg.iterrows():
            add_signal_rows(
                rows,
                source="yangguang_function_pool",
                source_file=str(yg_path),
                project_id=str(r.get("project", "case-yangguang")),
                project_name=str(r.get("project", "阳光智园教育局监管型项目")),
                text=text_join(r, ["project", "module", "cluster", "requirement_text"]),
                evidence_level="A",
                amount_wan=pd.to_numeric(r.get("amount_wan"), errors="coerce"),
                scene_type="学校/教育局",
                row_ref=str(r.get("row_no", "")),
            )

    return pd.DataFrame(rows)


def summarize_capabilities(detail: pd.DataFrame) -> pd.DataFrame:
    if detail.empty:
        return pd.DataFrame()
    grp = detail.groupby("capability").agg(
        signal_rows=("capability", "size"),
        unique_projects=("project_id", pd.Series.nunique),
        ab_signal_rows=("evidence_level", lambda s: int(s.isin(["A", "B"]).sum())),
        a_signal_rows=("evidence_level", lambda s: int((s == "A").sum())),
        amount_wan=("amount_wan", "sum"),
        source_mix=("source_dataset", lambda s: "；".join(sorted(set(map(str, s)))[:6])),
        top_scene=("scene_type", lambda s: s[s.astype(str).str.len() > 0].mode().iloc[0] if not s[s.astype(str).str.len() > 0].mode().empty else ""),
    ).reset_index()
    for col in ["product_layer", "build_mode", "2026_priority", "why", "deliverable"]:
        grp[col] = grp["capability"].map(lambda x: PRODUCT_STRATEGY[x][col])
    grp["evidence_strength"] = grp.apply(lambda r: "强" if r["a_signal_rows"] >= 20 or r["ab_signal_rows"] >= 100 else ("中" if r["ab_signal_rows"] >= 20 else "弱"), axis=1)
    return grp.sort_values(["2026_priority", "ab_signal_rows", "signal_rows"], ascending=[True, False, False])


def scene_matrix(detail: pd.DataFrame) -> pd.DataFrame:
    if detail.empty:
        return pd.DataFrame()
    d = detail[detail["scene_type"].astype(str).str.len() > 0].copy()
    return pd.pivot_table(d, index="scene_type", columns="capability", values="project_id", aggfunc=pd.Series.nunique, fill_value=0).reset_index()


def evidence_examples(detail: pd.DataFrame) -> pd.DataFrame:
    if detail.empty:
        return pd.DataFrame()
    keep = detail.sort_values(["evidence_level", "source_dataset"]).groupby("capability").head(8)
    return keep[["capability", "evidence_level", "source_dataset", "project_name", "scene_type", "amount_wan", "row_ref", "evidence_text", "source_file"]]


def backlog(summary: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, r in summary.iterrows():
        cap = r["capability"]
        strat = PRODUCT_STRATEGY[cap]
        if cap in {"A1 前厅交易结算入口", "A2 营养健康与带量菜谱"}:
            q2 = "冻结P1标准演示、报价、接口边界；拿医院/机关/金融渠道快单验证。"
            q3 = "把营养报告、带量菜谱与采购用量联动，形成P1+差异化。"
            q4 = "沉淀为可复制行业模板。"
        elif cap in {"A3 学校/食堂食安日常闭环", "A4 采购进销存与供应链"}:
            q2 = "优先补齐留样、晨检、健康证、台账、供应商、采购计划、验收入库核心闭环。"
            q3 = "打包P2食安供应链增强包，绑定80-200万项目。"
            q4 = "沉淀教育/医院/机关三套模板和验收材料。"
        elif cap == "A5 明厨亮灶/视频AI/物联硬件":
            q2 = "建立硬件参数库和伙伴清单。"
            q3 = "完成摄像机/NVR/AI/温湿度/留样柜/智能秤接入样板。"
            q4 = "只作为P2/P3生态扩展，不主导硬件总包。"
        elif cap == "A6 教育局/集团监管平台":
            q2 = "定义监管端最小闭环和分期验收模板。"
            q3 = "只选1-2个标杆推进，不进入无限定制。"
            q4 = "形成集团/教育局双模板。"
        elif cap == "A7 运维维保与持续服务":
            q2 = "拉清存量客户，生成续费/升级/云服务报价包。"
            q3 = "客户成功每周滚动增购清单。"
            q4 = "形成年度续费机制。"
        else:
            q2 = "明确伙伴主导和no-bid边界。"
            q3 = "沉淀兼容清单和硬件报价模板。"
            q4 = "只支持高毛利软件项目。"
        rows.append({
            "capability": cap,
            "product_layer": strat["product_layer"],
            "priority": strat["2026_priority"],
            "build_mode": strat["build_mode"],
            "q2_action": q2,
            "q3_action": q3,
            "q4_action": q4,
            "acceptance_metric": "有标准报价包、demo、交付清单、验收材料、不可承诺清单，并能绑定销售机会。",
        })
    return pd.DataFrame(rows)


def write_outputs(detail: pd.DataFrame, summary: pd.DataFrame, matrix: pd.DataFrame, examples: pd.DataFrame, backlog_df: pd.DataFrame) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    detail.to_csv(TABLES / "raw_product_signal_detail.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(TABLES / "raw_product_capability_summary.csv", index=False, encoding="utf-8-sig")
    matrix.to_csv(TABLES / "raw_product_scene_matrix.csv", index=False, encoding="utf-8-sig")
    examples.to_csv(TABLES / "raw_product_evidence_examples.csv", index=False, encoding="utf-8-sig")
    backlog_df.to_csv(TABLES / "raw_product_strategy_backlog.csv", index=False, encoding="utf-8-sig")

    package_matrix = pd.DataFrame([
        {
            "product_package": "P0 续费/运维/云服务包",
            "ceo_decision": "立即做，作为现金流底盘",
            "target_scenes": "存量客户、已交付项目、云服务、设备维保、软件升级",
            "must_have": "续费清单、升级权益、SLA、巡检报告、培训复盘、二期模块报价",
            "optional": "数据运营月报、设备维保、接口健康检查",
            "do_not_commit": "不承诺新增复杂定制和硬件改造",
            "owner": "客户成功+销售",
            "30_day_action": "拉出全部存量客户续费/升级清单，形成每周确收表",
            "evidence_basis": "A7 运维维保与持续服务信号强；最快确收",
        },
        {
            "product_package": "P1 基础交易+营养结算包",
            "ceo_decision": "立即冻结标准包，作为快单入口",
            "target_scenes": "机关、医院、银行、园区、学校单食堂",
            "must_have": "刷脸/刷卡/扫码、称重结算、订餐点餐、一卡通/支付接口、菜谱查看、营养报告",
            "optional": "视觉识别结算、叫号屏、评价反馈、手机充值",
            "do_not_commit": "不把P1扩展成监管平台或厨房工程",
            "owner": "产品+销售",
            "30_day_action": "输出标准报价、演示脚本、接口边界、7-15天交付SOP",
            "evidence_basis": "A1+A2均为强证据；营养必须绑定交易与采购用量",
        },
        {
            "product_package": "P2 食安供应链增强包",
            "ceo_decision": "2026主力产品包",
            "target_scenes": "教育/学校、机关、医院、团餐集团、国企园区",
            "must_have": "健康证、晨检、留样、消毒、陪餐、食安台账、整改闭环、供应商、采购计划、验收入库、库存盘点、价格分析、溯源",
            "optional": "农残检测、智能验货、AI巡检接入、数据大屏",
            "do_not_commit": "不承诺深度ERP/财务定制，不独立承接布线施工",
            "owner": "产品负责人+交付负责人",
            "30_day_action": "按海淀/阳光智园明细补齐需求清单、验收材料、截图证明和投标话术",
            "evidence_basis": "A3+A4为最强闭环；阳光智园采购/库房功能池和海淀食安台账均强命中",
        },
        {
            "product_package": "P3 教育局/集团监管平台包",
            "ceo_decision": "限量标杆，必须分期",
            "target_scenes": "教育局、教委、集团总部、多校/多食堂监管",
            "must_have": "监管端、学校端、供应商端、家长端、移动端、大屏、经费/履约监管、风险预警",
            "optional": "视频AI、物联网、家长透明、跨系统数据前置库",
            "do_not_commit": "不做无限定制；无分期验收不进commit",
            "owner": "CEO+产品+PMO",
            "30_day_action": "定义一期/二期/三期边界和验收口径，只选1-2个标杆推进",
            "evidence_basis": "A6信号强但周期长；应控制为战略项目",
        },
        {
            "product_package": "生态硬件与集成边界",
            "ceo_decision": "伙伴主导，不作为我方主产品",
            "target_scenes": "明厨亮灶、视频AI、物联网、现场硬件、厨房设备",
            "must_have": "硬件参数库、兼容清单、伙伴报价模板、接口协议、验收边界",
            "optional": "推荐品牌清单、联合投标材料",
            "do_not_commit": "不主导EPC、装修、厨具、布线、劳务、食材供应、纯硬件总包",
            "owner": "交付+生态伙伴",
            "30_day_action": "建立海康/TP-LINK/留样柜/智能秤等参数库和伙伴责任边界",
            "evidence_basis": "A5/A8信号强但硬件施工风险高",
        },
    ])
    package_matrix.to_csv(TABLES / "raw_product_package_decision_matrix.csv", index=False, encoding="utf-8-sig")

    with pd.ExcelWriter(OUT / "产品策略_原始证据重算工作簿.xlsx", engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="能力总览", index=False)
        matrix.to_excel(writer, sheet_name="场景能力矩阵", index=False)
        package_matrix.to_excel(writer, sheet_name="产品包决策", index=False)
        backlog_df.to_excel(writer, sheet_name="产品路线图", index=False)
        examples.to_excel(writer, sheet_name="证据样本", index=False)
        detail.head(5000).to_excel(writer, sheet_name="原始信号明细", index=False)

    top = summary.sort_values("ab_signal_rows", ascending=False)
    top_md = top[["capability", "signal_rows", "unique_projects", "ab_signal_rows", "a_signal_rows", "evidence_strength", "product_layer", "2026_priority", "build_mode"]].to_markdown(index=False)
    backlog_md = backlog_df[["capability", "product_layer", "priority", "q2_action", "q3_action"]].to_markdown(index=False)
    examples_md = examples.groupby("capability").head(2)[["capability", "evidence_level", "source_dataset", "project_name", "evidence_text"]].to_markdown(index=False)
    package_md = package_matrix[["product_package", "ceo_decision", "target_scenes", "must_have", "do_not_commit", "30_day_action"]].to_markdown(index=False)

    markdown = f"""# 智慧食堂产品策略_原始数据重算版

## 结论前置

产品策略应从“营养单点能力”调整为“交易结算入口 + 营养带量菜谱 + 食安日常闭环 + 采购进销存 + 监管多端协同”的组合产品。原始数据里，海淀和阳光智园案例都显示买方不是只买一个食堂系统，而是在买监管、学校日常食安、采购库存、视频AI/物联和多端协同的闭环。

2026 年不要把产品线做散。建议只保留四个可销售产品包：

1. `P0 续费/运维/云服务包`：最快确收，客户成功主导。
2. `P1 基础交易 + 营养结算包`：机关、医院、金融、园区快单入口。
3. `P2 食安供应链增强包`：2026 主力产品包，目标客单 80-200 万。
4. `P3 教育局/集团监管平台包`：只做少量标杆，必须分期签约、分期交付、分期验收。

## 原始数据口径

- 统一 strong+medium 招投标主表：用于项目数、场景、金额、证据等级。
- `product_item_signal_full.csv`：429 条产品/设备/模块信号。
- 海淀校园食安案例：186 条软件需求、53 条软硬件清单。
- 阳光智园教育局监管型案例：859 条功能需求。
- 本报告只把 A/B 证据作为产品路线主依据；C 级线索只用于发现，不用于逐项承诺。

## 产品能力证据强度

{top_md}

## 产品策略重排

### P0：续费/运维/云服务包

定位：现金流和确收底座。销售对象是已交付客户、云服务、维保、软件升级、设备维护和二期小模块。

动作：客户成功每周拉续费/升级清单，产品只提供标准报价、升级权益、SLA 和验收话术。

### P1：基础交易 + 营养结算包

定位：快速切入包，不做复杂监管平台。适合医院、机关、银行、园区、学校单食堂。

必须有：刷脸/刷卡/扫码、称重结算、订餐点餐、一卡通/支付接口、菜谱查看、消费记录、营养报告。

差异化：不要把营养讲成孤立模块，要讲成“带量菜谱 -> 采购用量 -> 结算消费 -> 营养报告”的闭环。

### P2：食安供应链增强包

定位：2026 年主力产品包。原始数据中采购进销存、学校食安日常、监管协同信号最强，说明预算理由不只是结算效率，而是食品安全、采购合规和监管闭环。

必须有：健康证、晨检、留样、消毒、陪餐、食安台账、整改闭环、供应商资质、商品库、采购计划、报价比价、验收入库、库存盘点、价格分析、食材溯源。

销售话术：帮客户把“吃饭系统”升级成“食安与采购监管系统”。

### P3：教育局/集团监管平台包

定位：少量标杆，不作为 2000 万自然完成主力。适合教育局、教委、集团总部、多校多食堂监管。

必须分期：一期监管端 + 学校端台账；二期采购/供应商/经费；三期视频AI/物联/家长透明。

CEO 控制点：没有分期验收、没有交付边界、硬件施工占比过高的项目不能进入 commit。

## 自研、伙伴、暂不做

- 自研主导：交易结算、营养报告、带量菜谱、食安台账、采购进销存、监管端数据闭环。
- 伙伴主导：摄像机、NVR、交换机、温湿度、智能留样柜、智能秤、布线施工、厨具设备。
- 暂不主导：EPC、装修、食材供应、劳务外包、纯硬件总包、深度非标 ERP 财务定制。

## 产品路线图

{backlog_md}

## CEO 产品包决策矩阵

{package_md}

## 关键证据样本

{examples_md}

## 给 CEO 的产品决策

1. 6 月冻结 P0/P1/P2 三个可报价包，P3 只做标杆方案，不进入标准报价。
2. 产品团队优先补齐 P2 食安供应链增强包，因为它同时覆盖教育、政府、医院、集团食堂的大部分高频需求。
3. 营养能力必须绑定带量菜谱、采购计划和消费结算，不能单独讲“营养报告”。
4. 视频AI和硬件不是我方 2026 主战场，应做伙伴生态、参数库和接口兼容。
5. 每个产品包必须有不可承诺清单，否则销售会把 T4 工程总包带进来，拖垮交付和毛利。
"""
    (OUT / "产品策略_原始数据重算版.md").write_text(markdown, encoding="utf-8")

    ceo_addendum = f"""# CEO一页纸_产品策略补充

## 一句话产品判断

2026 团餐产品不能继续按“营养、结算、食安、硬件”散点销售，必须收敛成 `P0快收 + P1快单 + P2主力 + P3标杆 + 硬件伙伴`。原始证据显示，真正可支撑 2000 万经营目标的是 P2 食安供应链增强包，而不是单点营养模块或纯硬件集成。

## CEO 要拍的 5 个板

1. P2 食安供应链增强包升为 2026 主产品，产品和交付 30 天内补齐标准材料。
2. P1 基础交易+营养结算包用于快单，不允许销售把它扩成监管平台。
3. P3 教育局/集团监管平台只做 1-2 个标杆，必须分期签约、分期验收。
4. 视频AI、摄像头、NVR、交换机、厨具、布线施工由伙伴主导，我方只承诺接口和数据闭环。
5. 每个销售机会进入 commit 前必须标注产品包、项目层级、交付周期、不可承诺项。

## 原始证据重算结果

{top_md}

## 产品包决策

{package_md}

## 30天动作

- 第 1 周：冻结 P1/P2 报价包、demo 脚本、不可承诺清单。
- 第 2 周：按海淀/阳光智园原始明细补齐食安台账、采购库存、带量菜谱、监管端截图和验收材料。
- 第 3 周：建立硬件参数库和伙伴清单，明确 no-bid 边界。
- 第 4 周：把销售机会清单逐条绑定 P0/P1/P2/P3 和 T0-T5 分层，进入 CEO 周会。
"""
    (OUT / "CEO一页纸_产品策略补充.md").write_text(ceo_addendum, encoding="utf-8")


def main() -> None:
    detail = build_raw_signal_detail()
    summary = summarize_capabilities(detail)
    matrix = scene_matrix(detail)
    examples = evidence_examples(detail)
    backlog_df = backlog(summary)
    write_outputs(detail, summary, matrix, examples, backlog_df)


if __name__ == "__main__":
    main()
