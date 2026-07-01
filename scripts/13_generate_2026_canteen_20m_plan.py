#!/usr/bin/env python3
from __future__ import annotations

import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
TMP = ROOT / "tmp/ceo_2000"
SALES_SOURCE = Path("/Users/jack/Downloads/【01】2026年年数科事业部销售数据冲刺表___________________________ 事业部__销售计划_254000 _销售完成_335409.32 _132%_预估完成_329416 _偏差_(81409)_____.xlsx")
JUDGMENT_MD = Path("/Users/jack/Downloads/结合销售冲刺表_2026团餐2000万经营判断.md")
INCOME_XLSX = ROOT / "data/canteen-growth/source-files/2026-05-06/2025-2026年项目收入与支出情况汇总表-团餐 （无成本）.xlsx"


def write_md(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def repair_sales_workbook() -> Path:
    TMP.mkdir(parents=True, exist_ok=True)
    target = TMP / SALES_SOURCE.name
    if not target.exists() or target.stat().st_mtime < SALES_SOURCE.stat().st_mtime:
        subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(TMP), str(SALES_SOURCE)], cwd=ROOT, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return target


def money_wan(value: float) -> str:
    return f"{value:.3f}万"


def read_sales_metrics(path: Path) -> dict[str, float]:
    total = pd.read_excel(path, sheet_name="总进度表", header=None)
    row = total[total[0].astype(str).str.strip() == "团餐业务中心"].iloc[0]
    metrics = {
        "annual_target_wan": float(row[2]),
        "confirmed_wan": float(row[3]),
        "completion_rate": float(row[4]),
        "q1_target_wan": float(row[5]),
        "q1_confirmed_wan": float(row[6]),
        "q2_target_wan": float(row[17]),
        "q2_confirmed_wan": float(row[18]),
        "apr_confirmed_wan": float(row[21]),
        "may_confirmed_wan": float(row[24]),
    }
    metrics["gap_wan"] = metrics["annual_target_wan"] - metrics["confirmed_wan"]
    metrics["monthly_required_jun_dec_wan"] = metrics["gap_wan"] / 7
    june = pd.read_excel(path, sheet_name="6月销售冲刺表", header=None)
    june_row = june[june[0].astype(str).str.strip() == "团餐业务中心"].iloc[0]
    metrics["june_plan_wan"] = float(june_row[3]) / 10000
    budget = pd.read_excel(path, sheet_name="季度销售计划（预算系统填报）", header=None)
    budget_row = budget[budget[0].astype(str).str.strip() == "团餐业务中心"].iloc[0]
    metrics["june_budget_system_wan"] = float(budget_row[10])
    return metrics


def read_june_projects(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name="6月销售冲刺表", header=None)
    header_idx = df[df[0].astype(str).str.strip() == "中心/部门"].index[0]
    data = df.iloc[header_idx + 1 :].copy()
    data.columns = ["中心/部门", "业务部门", "类别", "客户名称", "负责人", "月度销售计划", "预估完成", "实际达成", "偏差", "销售进度", "预估完成时间", "偏差及原因"]
    data["中心/部门"] = data["中心/部门"].ffill()
    data = data[(data["中心/部门"] == "团餐业务中心") & data["客户名称"].notna()]
    data = data[data["客户名称"].astype(str) != "nan"]
    data["计划金额_万"] = pd.to_numeric(data["月度销售计划"], errors="coerce").fillna(0) / 10000
    return data[["客户名称", "负责人", "业务部门", "计划金额_万", "预估完成时间", "偏差及原因"]]


def read_contract_pipeline(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name="已签合同未发货登记表", header=None)
    rows = []
    section = ""
    for _, r in df.iterrows():
        first = str(r[0]) if pd.notna(r[0]) else ""
        if first in {"已签合同交付中", "已中标正在签合同", "预挂网、待投标、预签合同"}:
            section = first
            continue
        if str(r[1]) == "团餐业务中心" and pd.notna(r[4]):
            amount = pd.to_numeric(r[6], errors="coerce")
            rows.append({
                "section": section,
                "customer": r[4],
                "owner": r[5],
                "amount_wan": float(amount) / 10000 if pd.notna(amount) else 0,
                "date_or_stage": r[7],
                "note": r[10] if pd.notna(r[10]) else r[8],
            })
    return pd.DataFrame(rows)


def income_summary() -> pd.DataFrame:
    if not INCOME_XLSX.exists():
        return pd.DataFrame()
    df = pd.read_excel(INCOME_XLSX, sheet_name="总表")
    df = df[df["业务类别"].astype(str).str.contains("团餐", na=False)].copy()
    df["销售金额_万"] = pd.to_numeric(df["销售金额（元）"], errors="coerce").fillna(0) / 10000
    return df


def load_market() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    unified = pd.read_csv(OUT / "unified_smart_canteen_tender.csv")
    ceo_layered = pd.read_csv(OUT.parent / "outputs_ceo/tables/current_projects_layered.csv")
    opp = pd.read_csv(OUT / "sales_opportunity_list.csv")
    return unified, ceo_layered, opp


def package_for(row: pd.Series) -> str:
    text = " ".join(str(row.get(c, "")) for c in ["project_name", "product_modules", "must_have_products", "optional_products", "scene_type"] if pd.notna(row.get(c, "")))
    if any(k in text for k in ["运维", "维保", "维护", "升级", "云服务"]):
        return "P0 续费/运维/云服务包"
    if any(k in text for k in ["监管平台", "多校", "多食堂", "教育局", "集团监管", "数据大屏", "驾驶舱", "经费监管"]):
        return "P3 监管/集团平台包"
    if any(k in text for k in ["食安", "食品安全", "留样", "晨检", "健康证", "进销存", "库存", "供应商", "农残", "溯源"]):
        return "P2 食安供应链增强包"
    return "P1 基础交易+营养结算包"


def classify_sales_opportunities(layered: pd.DataFrame) -> pd.DataFrame:
    active = layered[layered["stage"].isin(["采购意向", "招标公告", "意见征集", "重新招标"])].copy()
    active["product_package"] = active.apply(package_for, axis=1)
    active["region"] = active["province"]
    def level(r: pd.Series) -> tuple[str, str]:
        budget = pd.to_numeric(r.get("amount_normalized_yuan"), errors="coerce")
        target_region = r.get("province") in ["北京", "江苏", "安徽"]
        good_scene = r.get("scene_type") in ["政府/机关事业", "学校/教育局", "金融/银行", "医院", "企业园区/物业"]
        evidence = r.get("evidence_level") in ["A", "B"]
        controllable = not str(r.get("delivery_tier", "")).startswith("T4") and not bool(r.get("partner_required")) or str(r.get("delivery_tier", "")).startswith(("T1", "T2", "T3", "T5"))
        if target_region and good_scene and evidence and pd.notna(budget) and budget > 0 and controllable:
            return "P0", "北京/江苏/安徽优先+A/B证据+预算明确+可匹配产品包"
        if r.get("relevance_level") in ["strong", "medium"] and r.get("evidence_level") in ["A", "B", "C"]:
            return "P1", "相关性和场景较清楚，需要销售回源核验"
        return "P2", "有价值但证据不足或交付边界不清，只能排队观察"
    tmp = active.apply(level, axis=1, result_type="expand")
    active["opportunity_level"] = tmp[0]
    active["reason"] = tmp[1]
    active["owner"] = active["province"].map({"北京": "薛桢/边磊/杜佳/北京责任人", "江苏": "高成君", "安徽": "高成君"}).fillna("团餐二部/渠道负责人")
    active["risk_level"] = active["delivery_tier"].apply(lambda x: "红" if str(x).startswith("T4") else ("黄" if str(x).startswith(("T0", "T3")) else "绿"))
    active["CEO_blocker"] = active.apply(lambda r: "需要CEO审批/伙伴牵头" if str(r["delivery_tier"]).startswith("T4") else ("需要48小时回源" if str(r["delivery_tier"]).startswith("T0") else ""), axis=1)
    active["budget"] = pd.to_numeric(active["amount_normalized_yuan"], errors="coerce").fillna(0) / 10000
    active["expected_amount"] = active["budget"]
    active["close_date"] = "待销售回源"
    active["revenue_date"] = "待交付评审"
    active["next_action"] = active.apply(lambda r: "48小时回源核验预算/评分/联系人/交付边界" if r["opportunity_level"] in ["P0", "P1"] else "排队观察，不进commit", axis=1)
    cols = ["record_id", "project_name", "buyer_name", "region", "city", "scene_type", "stage", "budget", "expected_amount", "evidence_level", "product_package", "delivery_tier", "owner", "next_action", "close_date", "revenue_date", "risk_level", "CEO_blocker", "opportunity_level", "reason", "source_url"]
    return active[cols].rename(columns={"record_id": "opportunity_id", "scene_type": "buyer_type", "delivery_tier": "project_tier"})


def build_outputs() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    sales_path = repair_sales_workbook()
    metrics = read_sales_metrics(sales_path)
    june_projects = read_june_projects(sales_path)
    contract_pipeline = read_contract_pipeline(sales_path)
    income = income_summary()
    unified, layered, opp = load_market()

    gap = metrics["gap_wan"]
    battlefield = pd.DataFrame([
        ("北京战场", 750.0, "薛桢/边磊/杜佳/北京责任人", "政府/机关事业、央国企、教育/学校、园区、存量二期", "P1/P2/P3"),
        ("江苏/安徽战场", 450.0, "高成君", "医院、国信体系、政企、金融/银行、园区食堂", "P1/P2，少量P3"),
        ("团餐二部/新区域战场", 400.0, "团餐二部负责人待定", "渠道伙伴、地方集成商、医院、企业园区", "P1/P2"),
        ("渠道/伙伴/存量增购战场", round(gap - 750 - 450 - 400, 3), "客户成功+伙伴经理+区域销售", "云服务、运维、硬件补采、二期模块、银行渠道", "P0/P1/P2"),
    ], columns=["战场", "6-12月目标_万", "建议责任人", "主攻方向", "主推产品"])
    write_csv(OUT / "2026团餐目标拆解表.csv", battlefield)

    product_matrix = pd.DataFrame([
        ("P0 续费/运维/云服务包", "5-30万", "已交付客户、云服务、维保、软件升级、小额增购", "云服务、运维、版本升级、设备维保", "3-7天", "客户成功快收", "不承诺新增复杂定制"),
        ("P1 基础交易+营养结算包", "30-80万", "单食堂、机关、医院、园区、银行、学校", "刷脸/刷卡/扫码、称重结算、订餐、菜谱、营养报告、消费记录", "7-15天", "标准切入包", "不含厨房施工和大规模硬件集成"),
        ("P2 食安供应链增强包", "80-200万", "机关、医院、学校、团餐集团、国企园区", "食安台账、健康证、晨检、留样、采购验收、库存、供应商资质、农残、数据大屏", "20-45天", "2026主力包", "硬件安装和非标准接口需另评估"),
        ("P3 监管/集团平台包", "200万以上", "教育局、机关事务、集团总部、多校/多食堂监管", "多端协同、监管平台、经费监管、明厨亮灶、AI巡检、供应商履约、家长透明、驾驶舱", "60-120天", "少量标杆", "必须分阶段签约/交付/验收，不做无限定制"),
    ], columns=["产品包", "价格带", "适合场景", "对应招投标模块", "交付周期", "2026角色", "不能承诺"])
    write_csv(OUT / "P0-P3产品包矩阵.csv", product_matrix)

    tier_rules = pd.DataFrame([
        ("T0 线索观察层", "信息不全、预算不明、客户不明确、证据不足", "48小时回源核验，不进commit", "无交付承诺", "低毛利风险未判定", "回款路径不明", "不允许"),
        ("T1 标准轻交付层", "单食堂、软件为主、少量硬件、无复杂接口", "快速报价、快速签约", "标准交付", "低", "低", "允许"),
        ("T2 标准+扩展层", "食安、库存、采购、营养、大屏，边界清晰", "2026主推项目层级", "产品+配置+伙伴", "中", "中", "允许"),
        ("T3 平台监管层", "多食堂、多端、多角色、集团/教育局/医院监管平台", "项目制管理，分期验收", "PMO项目制", "高", "高", "限量允许"),
        ("T4 工程/集成总包层", "装修、厨具、EPC、布线施工、食材劳务、硬件占比极高", "原则上no-bid或伙伴牵头", "伙伴主导", "极高", "极高", "不允许我方主导"),
        ("T5 续费增购层", "运维、维保、云服务、二期模块、设备增购", "客户成功+销售推进", "快交付", "低", "低", "允许"),
    ], columns=["项目层级", "识别规则", "销售动作", "交付动作", "毛利风险", "回款风险", "是否进入2026_commit"])
    write_csv(OUT / "T0-T5项目分层规则.csv", tier_rules)

    sales_opp = classify_sales_opportunities(layered)
    write_csv(OUT / "销售机会分级清单.csv", sales_opp)

    raci = pd.DataFrame([
        ("销售", "每周提交项目名、客户、区域、责任人、金额、产品包、项目层级、阶段、签约/确收时间、决策人、合同路径、交付卡点、CEO清障项", "R", "销售负责人"),
        ("产品", "P0-P3说明书、报价模板、功能清单、交付物、不可承诺清单、battlecard、投标材料、demo、区域方案", "A/R", "产品负责人"),
        ("交付", "报价前评审周期、边界、硬件、接口、验收、风险颜色", "A/R", "交付负责人"),
        ("CEO/经营会", "每周看8个数，清障关键合同、回款、T4伙伴、标杆立项", "A", "CEO"),
    ], columns=["角色", "职责", "RACI", "责任人"])
    write_csv(OUT / "销售产品交付RACI表.csv", raci)

    monthly = pd.DataFrame([
        ("6月", 200, 150, 1000, "北京副中心、三全、重庆电信、国家康复、慈航医疗", "薛桢/高成君/CEO", "合同路径和确收条件"),
        ("7月", 280, 250, 1200, "北京政企、江苏医院/政企、渠道伙伴首批", "区域负责人", "交付资源排期"),
        ("8月", 320, 280, 1300, "P2食安供应链包批量推进", "销售+产品", "标准报价执行"),
        ("9月", 350, 300, 1300, "三季度主攻收口", "经营会", "验收和回款"),
        ("10月", 350, 320, 1000, "四季度确收项目锁定", "销售+交付", "已签未确收"),
        ("11月", 300, 280, 800, "存量增购和渠道快单", "客户成功+伙伴经理", "验收单"),
        ("12月", 250, round(gap - 150 - 250 - 280 - 300 - 320 - 280, 3), 600, "全年收口和未确收清零", "CEO/财务/交付", "回款和确认收入"),
    ], columns=["月份", "签约目标_万", "确收目标_万", "pipeline目标_万", "重点项目", "责任人", "交付风险"])
    write_csv(OUT / "6-12月销售签约与确收节奏表.csv", monthly)

    # Markdown reports
    market_sm = unified[unified["relevance_level"].isin(["strong", "medium"])]
    scene_top = market_sm.groupby("scene_type").size().reset_index(name="项目数").sort_values("项目数", ascending=False)
    region_top = market_sm.groupby("province").size().reset_index(name="项目数").sort_values("项目数", ascending=False).head(10)
    amount_by_tier = pd.read_csv(ROOT / "outputs_ceo/tables/project_tier_summary_by_amount_bucket.csv")

    core_judgment = (
        f"2026 年团餐 2000 万目标不下调，但当前是红灯状态；不是市场没有机会，而是现有项目池、产品包、销售责任、交付边界和确收节奏不足以自然支撑 2000 万。"
        f"6 月必须完成经营重构：把团餐从项目散打，改成招投标认知驱动的区域战队 + 产品包 + 项目分层 + 交付确收闭环。"
    )
    data_note = (
        f"销售冲刺表经 LibreOffice 修复后读取：全年目标 {metrics['annual_target_wan']:.0f} 万，累计确认收入 {metrics['confirmed_wan']:.3f} 万，"
        f"完成率 {metrics['completion_rate']:.2%}，缺口 {metrics['gap_wan']:.3f} 万，6-12 月月均要求 {metrics['monthly_required_jun_dec_wan']:.2f} 万；"
        f"6 月销售冲刺表计划 {metrics['june_plan_wan']:.2f} 万。预算系统填报 sheet 中 6 月为 {metrics['june_budget_system_wan']:.2f} 万，两者口径不同，经营判断采用冲刺表口径。"
    )

    write_md(OUT / "CEO_2026团餐2000万经营判断.md", f"""# CEO_2026团餐2000万经营判断

## 一句话判断

{core_judgment}

## 2000万目标当前差距

{data_note}

## 为什么不是市场问题

招投标统一主表显示全量 {len(unified)} 条，strong+medium {len(market_sm)} 条，市场需求覆盖政府/机关事业、学校/教育局、金融/银行、医院、企业园区等场景。问题不是没有买方，而是我方没有把市场认知转成区域战队、产品包、项目分层和确收节奏。

## 为什么是经营组织问题

- 7 月以后销售冲刺表计划为空。
- 团餐二部 800 万目标当前缺少可见项目支撑。
- 6 月团餐计划 {metrics['june_plan_wan']:.2f} 万，仅为剩余月均要求 {metrics['monthly_required_jun_dec_wan']:.2f} 万的一半左右。
- 已完成收入集中在少数责任人，未形成全团队经营盘。

## CEO 推荐

采用“主 A + 强 C + 控 B”：北京 + 江苏/安徽双区深耕为主策略；产品包标准化 + 渠道伙伴 + 快速交付作为底座；教育局/政府监管平台大单只做少量标杆，必须分期签约、分期交付、分期验收。
""")

    write_md(OUT / "招投标认知到经营策略闭环.md", f"""# 招投标认知到经营策略闭环

## 招投标数据能回答什么

1. 谁在买：{scene_top.head(7).to_markdown(index=False)}

2. 哪些区域有信号：{region_top.to_markdown(index=False)}

3. 怎么买：采购意向、招标公告、候选人公示、中标通知、合同公告、重新招标、废标/流标、意见征集共同构成线索和历史信号。

4. 谁在卖：南京小牛、正元智慧、新开普、雄伟科技、派客朴食、满客宝/正奇晟业、浙江云澎、阳光智园、银联商务、海康威视、TP-LINK 和本地集成商。

## 7张经营地图

- 区域机会地图：北京、江苏/安徽继续作为主战场；浙江、四川、福建、山东、广东作为观察和渠道外溢区域。
- 客户场景地图：2026 最适合冲销售额的是政府/机关事业、学校/教育局、金融/银行/医院/国企园区。
- 产品需求地图：P0续费、P1基础交易营养、P2食安供应链、P3监管平台。
- 竞品打法地图：一卡通厂商从入口切，食安平台从监管切，硬件厂商从明厨亮灶切，我方要用营养+食安+结算+数据闭环差异化。
- 价格与规模地图：2000万不能靠10万以下小单堆，主力客单价应落在80-200万P2和少量200万以上P3。
- 评分资质地图：软著、信息安全、食安能力、检测报告、本地服务、案例、运维承诺、接口能力必须产品和交付提前补齐。
- 交付风险地图：T4工程总包、厨具装修、劳务食材和硬件重集成不由我方主导。
""")

    write_md(OUT / "北京战场打法.md", f"""# 北京战场打法

## 目标

6-12 月目标：750 万。

## 负责人

边磊、薛桢、杜佳、北京未定责任人需要重新编组，CEO 指定一个北京战场负责人。

## 主攻客户

政府/机关事业、央国企、教育/学校、园区、存量客户二期。

## 主卖产品

P1 基础交易+营养结算包、P2 食安供应链增强包、少量 P3 监管/集团平台包。

## 6月近端项目

北京城市副中心、国家康复、慈航医疗、北京金丽厨、九韶/首通等必须逐个锁定签约和确收日期。

## no-bid

装修、厨具、EPC、劳务、食材供应、硬件总包无伙伴牵头的项目不主导；D级证据和无合同路径项目不进 commit。
""")

    write_md(OUT / "江苏安徽战场打法.md", f"""# 江苏安徽战场打法

## 目标

6-12 月目标：450 万。

## 负责人

高成君为核心负责人。

## 主攻客户

医院、国信体系、政企、金融/银行、园区食堂。安徽作为江苏战场外溢和渠道补充，不单独铺大面。

## 主卖产品

P1 基础交易+营养结算包，P2 食安供应链增强包，少量 P3 平台项目。

## 动作

江苏/安徽机会必须每周更新客户、预算、合同路径、产品包、交付层级和预计确收时间；硬件/施工部分优先伙伴交付。
""")

    write_md(OUT / "渠道伙伴与存量增购打法.md", f"""# 渠道伙伴与存量增购打法

## 目标

渠道/伙伴/存量增购目标：{battlefield.loc[battlefield['战场']=='渠道/伙伴/存量增购战场','6-12月目标_万'].iloc[0]:.3f} 万。

## 打法

- P0：云服务、运维、软件升级、维保，小额快速确收。
- P1/P2：银行渠道、集成商分包、硬件伙伴联合。
- 存量客户：二期模块、设备补采、报表复盘、培训和运维续费。

## 伙伴边界

硬件、施工、布线、厨房改造、留样柜、摄像头、NVR、交换机默认伙伴交付；我方承诺软件、营养、食安台账、数据报表、接口和运维。
""")

    write_md(OUT / "CEO周会看板.md", f"""# CEO周会看板

## 每周只看8个数

1. 全年目标完成率：当前 {metrics['completion_rate']:.2%}。
2. 本月签约目标完成率。
3. 本月确收目标完成率。
4. 6-12 月有效 pipeline 金额。
5. 北京战场 pipeline 金额。
6. 江苏/安徽战场 pipeline 金额。
7. T4 高风险项目占比。
8. 已签未确收金额和卡点。

## 日报模板

| 日期 | 战场 | 责任人 | 新增线索 | P0/P1机会 | 签约推进 | 确收推进 | 交付卡点 | CEO清障 |
|---|---|---|---:|---:|---|---|---|---|

## 周会模板

| 战场 | 本周签约 | 本周确收 | 有效pipeline | 高风险T4 | 已签未确收 | 下周动作 | 需要CEO拍板 |
|---|---:|---:|---:|---:|---:|---|---|
""")

    write_md(OUT / "CEO一页纸决策摘要.md", f"""# CEO一页纸决策摘要

## 一句话判断

{core_judgment}

## 当前差距

- 全年目标：{metrics['annual_target_wan']:.0f} 万。
- 累计确认收入：{metrics['confirmed_wan']:.3f} 万。
- 完成率：{metrics['completion_rate']:.2%}。
- 剩余缺口：{metrics['gap_wan']:.3f} 万。
- 6-12月月均要求：{metrics['monthly_required_jun_dec_wan']:.2f} 万/月。
- 6月冲刺表计划：{metrics['june_plan_wan']:.2f} 万。

## 推荐打法

主 A + 强 C + 控 B：北京 + 江苏/安徽双区深耕；产品包标准化 + 渠道伙伴 + 快速交付；教育局/政府监管平台大单只做少量标杆。

## 四大战场

{battlefield.to_markdown(index=False)}

## 6月必须做

1. 6月确收保底130万，签约目标200万，有效pipeline不低于1000万。
2. 北京副中心、三全、重庆电信、国家康复、慈航医疗逐个锁定签约/确收日期。
3. 团餐二部6月底前提交400万有效pipeline，否则重拆800万目标。
4. P0-P3报价包冻结，T0-T5分层进入周会。
""")

    # Excel dashboard
    with pd.ExcelWriter(OUT / "2026团餐2000万经营作战看板.xlsx", engine="openpyxl") as writer:
        pd.DataFrame([
            ["全年目标_万", metrics["annual_target_wan"]],
            ["累计确认收入_万", metrics["confirmed_wan"]],
            ["完成率", metrics["completion_rate"]],
            ["剩余缺口_万", metrics["gap_wan"]],
            ["6-12月月均要求_万", metrics["monthly_required_jun_dec_wan"]],
            ["6月冲刺表计划_万", metrics["june_plan_wan"]],
        ], columns=["指标", "值"]).to_excel(writer, sheet_name="CEO看板", index=False)
        battlefield.to_excel(writer, sheet_name="目标拆解", index=False)
        battlefield.to_excel(writer, sheet_name="战场拆解", index=False)
        product_matrix.to_excel(writer, sheet_name="产品包矩阵", index=False)
        tier_rules.to_excel(writer, sheet_name="项目分层", index=False)
        sales_opp.head(500).to_excel(writer, sheet_name="销售机会清单", index=False)
        contract_pipeline.to_excel(writer, sheet_name="已签未确收", index=False)
        amount_by_tier.to_excel(writer, sheet_name="交付风险", index=False)
        monthly.to_excel(writer, sheet_name="周会追踪", index=False)

    # Extra machine-readable validation
    write_csv(OUT / "6月团餐项目清单_表格重算.csv", june_projects)
    write_csv(OUT / "已签未确收与近端项目池_表格重算.csv", contract_pipeline)
    if not income.empty:
        write_csv(OUT / "历史收入表_团餐项目重算.csv", income)


if __name__ == "__main__":
    build_outputs()
