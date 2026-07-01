#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
TABLES = OUT / "tables"
BASE = ROOT / "data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market"


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def pct(n: float, d: float) -> str:
    if not d:
        return "0.0%"
    return f"{n / d:.1%}"


def source_audit_tables() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    unified = read_csv(OUT / "unified_smart_canteen_tender.csv")
    product_detail = read_csv(TABLES / "raw_product_signal_detail.csv")
    capability_summary = read_csv(TABLES / "raw_product_capability_summary.csv")
    coverage = read_csv(BASE / "process/bottom_up_deep_dive/coverage_summary.csv")
    fetch_log = read_csv(BASE / "process/bottom_up_deep_dive/source_fetch_log.csv")
    attachment = read_csv(BASE / "process/bottom_up_deep_dive/attachment_index.csv")
    detail_full = read_csv(BASE / "process/bottom_up_deep_dive/bottom_up_tender_detail_full.csv")
    authorized_manifest = read_csv(BASE / "trace/authorized_export_file_manifest.csv")

    run_manifest_path = BASE / "trace/run_manifest.json"
    run_manifest = json.loads(run_manifest_path.read_text()) if run_manifest_path.exists() else {}
    case_manifest_path = BASE / "trace/school_food_safety_cases/manifest.json"
    case_manifest = json.loads(case_manifest_path.read_text()) if case_manifest_path.exists() else {}

    total = len(unified)
    strong_medium = unified[unified["relevance_level"].isin(["strong", "medium"])] if not unified.empty else pd.DataFrame()
    a_count = int((unified["evidence_level"] == "A").sum()) if not unified.empty else 0
    b_count = int((unified["evidence_level"] == "B").sum()) if not unified.empty else 0
    sm_a = int((strong_medium["evidence_level"] == "A").sum()) if not strong_medium.empty else 0
    sm_b = int((strong_medium["evidence_level"] == "B").sum()) if not strong_medium.empty else 0

    fetched_ok = int((fetch_log["fetch_status"] == "ok").sum()) if not fetch_log.empty else 0
    fetched_useful = int(((fetch_log["fetch_status"] == "ok") & (pd.to_numeric(fetch_log["text_length"], errors="coerce").fillna(0) > 500)).sum()) if not fetch_log.empty else 0
    attachments_ok = int((attachment["fetch_status"] == "ok").sum()) if not attachment.empty else 0
    real_attachment = 0
    if not attachment.empty:
        ct = attachment["content_type"].fillna("").str.lower()
        bytes_ = pd.to_numeric(attachment["bytes"], errors="coerce").fillna(0)
        real_attachment = int(((attachment["fetch_status"] == "ok") & (~ct.str.contains("text/html")) & (bytes_ > 1000)).sum())

    source_audit = pd.DataFrame([
        ("authorized_exports", len(authorized_manifest), int(authorized_manifest["raw_rows"].sum()) if not authorized_manifest.empty else 0, "B", "5个授权导出文件，覆盖平台导出范围，不等于全网数据库。", "可用于市场扫描、线索分层；逐标报价需回源。"),
        ("market_master_deduped", 1, total, "B/C/D混合", f"去重后市场记录 {total} 条，其中 strong+medium {len(strong_medium)} 条。", "可做方向性分析；不能直接当完整市场规模。"),
        ("public_source_fetch_log", len(fetch_log), fetched_useful, "A/C混合", f"源站抓取尝试 {len(fetch_log)} 条，成功且文本长度>500的 {fetched_useful} 条。", "A类样本可做逐标样例；覆盖率不足。"),
        ("attachment_candidates", len(attachment), real_attachment, "A/C混合", f"附件候选 {len(attachment)} 条，疑似真实非HTML附件 {real_attachment} 条。", "附件证据偏少，硬件参数/评分办法不能泛化。"),
        ("haidian_case", 1, int(case_manifest.get("haidian_item_rows", 0)) + int(case_manifest.get("haidian_software_rows", 0)), "A/用户给定案例", "海淀 53 条清单 + 186 条软件需求。", "适合做标杆拆解，不代表一般项目平均需求。"),
        ("yangguang_case", int(case_manifest.get("yangguang_project_count", 0)), int(case_manifest.get("yangguang_function_rows", 0)), "A/用户给定案例", "阳光智园 8 个项目、859 条功能需求。", "适合教育局监管方向，不代表所有智慧食堂。"),
        ("raw_product_signal_detail", len(product_detail["source_dataset"].unique()) if not product_detail.empty else 0, len(product_detail), "A/B/C混合", "产品信号为多标签展开行，会放大频次。", "只能看方向和证据样本，不能把行数当项目数。"),
    ], columns=["source_group", "source_count", "row_or_signal_count", "evidence_grade", "coverage_note", "allowed_use"])

    weakness = pd.DataFrame([
        ("公开源站覆盖不足", f"A级全量记录仅 {a_count}/{total}，strong+medium 中 A级 {sm_a}/{len(strong_medium)}。", "逐标结论、评分办法、硬件参数、报价策略可信度不足。", "优先回源 P0/P1 销售机会和P2/P3标杆项目。"),
        ("授权导出占主干", f"B级记录 {b_count}/{total}，strong+medium 中 B级 {sm_b}/{len(strong_medium)}。", "可做聚类，不应直接做最终产品路线。", "把B级结论标注为假设，抽样回源验证。"),
        ("产品信号多标签膨胀", f"产品信号明细 {len(product_detail)} 行来自多标签展开。", "频次不等于独立项目数，能力强弱可能被关键词放大。", "用 unique_projects 和 A/B样本校验，不用signal_rows拍板。"),
        ("案例偏置", "海淀和阳光智园是强监管/教育场景。", "会高估监管、食安、采购进销存的重要性。", "补医院、金融、机关、园区、团餐集团样本。"),
        ("附件和评分样本少", f"真实非HTML附件约 {real_attachment} 个。", "资质/评分/硬件参数不能泛化。", "补标书附件、评分办法、技术参数表。"),
        ("金额口径不稳", "异常大额、餐饮服务、食材配送混入过。", "金额不能作为产品收入空间。", "产品策略只看需求方向，金额需单独去异常后复核。"),
    ], columns=["risk", "current_evidence", "impact", "fix"])

    conf_rows = []
    if not capability_summary.empty:
        for _, r in capability_summary.iterrows():
            cap = r["capability"]
            a_rows = int(r["a_signal_rows"])
            ab_rows = int(r["ab_signal_rows"])
            uniq = int(r["unique_projects"])
            source_mix = str(r["source_mix"])
            if cap in {"A3 学校/食堂食安日常闭环", "A2 营养健康与带量菜谱", "A5 明厨亮灶/视频AI/物联硬件"}:
                bias = "较高：海淀/阳光智园案例贡献大"
            elif cap == "A6 教育局/集团监管平台":
                bias = "较高：教育局监管场景偏置"
            elif cap == "A4 采购进销存与供应链":
                bias = "中高：仍可能受采购公告语义影响"
            else:
                bias = "中"
            if a_rows >= 150 and ab_rows >= 180:
                confidence = "中高"
            elif ab_rows >= 100:
                confidence = "中"
            else:
                confidence = "低"
            if "unified_strong_medium_tenders" in source_mix and a_rows < 100:
                confidence = "低" if confidence == "中" else confidence
            conf_rows.append({
                "capability": cap,
                "current_confidence": confidence,
                "unique_projects": uniq,
                "a_signal_rows": a_rows,
                "ab_signal_rows": ab_rows,
                "bias_risk": bias,
                "can_decide_now": "否" if confidence in {"低", "中"} else "部分可以",
                "decision_allowed": "可作为产品假设和销售话术，不建议作为研发排期最终依据" if confidence != "中高" else "可进入短期产品包设计，但仍需抽样回源",
                "needed_validation": "补充至少20个A级公开标书/附件样本，覆盖教育、医院、金融、机关、园区。",
            })
    confidence = pd.DataFrame(conf_rows)

    stats = {
        "total_records": total,
        "strong_medium_records": len(strong_medium),
        "a_count": a_count,
        "b_count": b_count,
        "sm_a": sm_a,
        "sm_b": sm_b,
        "source_attempt_rows": len(fetch_log),
        "source_fetch_ok": fetched_ok,
        "source_fetch_useful": fetched_useful,
        "attachment_attempt_rows": len(attachment),
        "real_attachment": real_attachment,
        "authorized_files": len(authorized_manifest),
        "authorized_rows": int(authorized_manifest["raw_rows"].sum()) if not authorized_manifest.empty else 0,
        "product_signal_rows": len(product_detail),
        "detail_full_rows": len(detail_full),
        "run_manifest": run_manifest,
        "case_manifest": case_manifest,
    }
    return source_audit, weakness, confidence, stats


def write_report(source_audit: pd.DataFrame, weakness: pd.DataFrame, confidence: pd.DataFrame, stats: dict) -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    source_audit.to_csv(TABLES / "product_strategy_source_audit.csv", index=False, encoding="utf-8-sig")
    weakness.to_csv(TABLES / "product_strategy_source_risks.csv", index=False, encoding="utf-8-sig")
    confidence.to_csv(TABLES / "product_strategy_confidence_by_capability.csv", index=False, encoding="utf-8-sig")

    source_md = source_audit.to_markdown(index=False)
    risk_md = weakness.to_markdown(index=False)
    conf_md = confidence.to_markdown(index=False)
    report = f"""# 产品策略数据来源可信度审计

## 先纠偏

你的质疑成立。上一版产品策略虽然读取了原始表，但没有先把“来源覆盖率、证据等级、样本偏置、关键词误命中”摆在结论前面。因此它只能算 `产品假设版`，不能算 `CEO最终拍板版`。

我现在把结论降级为：

- 可以相信：市场确实反复出现交易结算、食安台账、采购库存、监管平台、视频AI/硬件、运维续费这些需求簇。
- 暂不能相信：各产品包的优先级、金额空间、研发排期、客单价假设。
- 必须补证：至少补一批可回源的 A 级公开标书/附件样本，再决定 2026 产品路线。

## 当前来源覆盖

{source_md}

## 关键覆盖数字

- 去重市场记录：{stats['total_records']} 条。
- strong+medium 记录：{stats['strong_medium_records']} 条。
- A级全量记录：{stats['a_count']} 条，占全量 {stats['a_count'] / stats['total_records']:.1%}。
- strong+medium 中 A级记录：{stats['sm_a']} 条，占 strong+medium {stats['sm_a'] / stats['strong_medium_records']:.1%}。
- 授权导出文件：{stats['authorized_files']} 个，授权导出原始行：{stats['authorized_rows']} 条。
- 源站抓取尝试：{stats['source_attempt_rows']} 条，成功且文本长度>500：{stats['source_fetch_useful']} 条。
- 附件候选：{stats['attachment_attempt_rows']} 条，疑似真实非HTML附件：{stats['real_attachment']} 条。
- 产品信号展开行：{stats['product_signal_rows']} 条，注意这是多标签展开，不是独立项目数。

## 为什么上一版不能直接信

{risk_md}

## 各产品能力当前可信度

{conf_md}

## 现在能做的决策

1. 可以把 P0/P1/P2/P3 当作销售沟通和样板报价框架。
2. 可以要求销售机会都绑定产品包和 T0-T5 层级。
3. 可以立即推进 P0 续费、P1 快单，因为它们交付边界清楚、风险低。
4. P2 食安供应链只能作为“高优先假设”，不能直接冻结研发排期。
5. P3 监管平台只能作为标杆方向，不应纳入自然完成 2000 万的主路径。

## 现在不能做的决策

1. 不能说“市场证明 P2 一定是最大机会”。
2. 不能用当前金额推算产品市场规模。
3. 不能用海淀/阳光智园样本代表医院、金融、机关、园区。
4. 不能承诺硬件参数、评分办法、资质要求已经充分覆盖。
5. 不能把关键词命中结果当成真实需求比例。

## 下一步补采清单

要把产品策略升到 CEO 可拍板，需要补齐：

1. 教育/学校 A级标书或附件样本 20 个，至少包含评分办法和技术参数。
2. 医院智慧食堂 A级样本 10 个，验证交易结算、营养、食安的真实组合。
3. 金融/银行渠道 A级样本 10 个，验证支付/一卡通/结算入口价值。
4. 政府/机关事业 A级样本 10 个，验证 P1/P2 是否能标准化。
5. 园区/物业/团餐集团 A级样本 10 个，验证集团监管和供应链需求。
6. 每个样本必须提取：项目名称、采购人、预算、中标金额、功能模块、硬件清单、评分办法、资质要求、验收要求、源站URL、附件路径。

## 更稳妥的阶段性结论

当前最稳妥的产品策略不是“确定 P2 是主产品”，而是：

`先用 P0/P1 拉收入和验证销售路径；并行用 A级标书补证 P2；P3 只做标杆；硬件和工程明确伙伴主导。`

这比上一版更保守，但更接近数据真实可信度。
"""
    (OUT / "产品策略_数据来源可信度审计.md").write_text(report, encoding="utf-8")

    conservative = f"""# 产品策略_保守修订版

## 先说结论

上一版产品策略不应被当作最终决策。基于当前来源覆盖，最稳妥的判断是：

`P0/P1 可以先卖；P2 是高优先验证方向；P3 只做标杆；硬件工程必须伙伴主导。`

这不是退缩，而是把“招投标认知”放回它应该有的位置：它能告诉我们市场反复出现哪些需求，但还不能单独决定研发排期、全年产品主线和金额承诺。

## 当前可信度边界

{conf_md}

## 可立即执行的产品动作

### 1. P0 续费/运维/云服务包

可信度：中。  
理由：它来自现有客户和持续服务逻辑，交付边界清楚，不依赖大量新标书验证。

立即动作：
- 拉存量客户清单。
- 做续费、升级、云服务、维保报价包。
- 每周进入确收表。

暂不做：
- 不承诺复杂新增定制。
- 不把小额维保拖成新项目实施。

### 2. P1 基础交易 + 营养结算包

可信度：低到中。  
理由：交易结算信号存在，但当前 A 级样本不够，且金融/医院/机关样本不足。

立即动作：
- 可以做标准演示和报价模板。
- 可以用于销售快单验证。
- 不能据此冻结大规模研发路线。

必须验证：
- 医院 10 个 A 级样本。
- 金融/银行 10 个 A 级样本。
- 机关/园区 10 个 A 级样本。

### 3. P2 食安供应链增强包

可信度：中，偏高但有样本偏置。  
理由：海淀和阳光智园强烈支持这个方向，但它们偏教育/监管场景，不能代表全部团餐市场。

立即动作：
- 作为 30 天验证主线，不直接作为全年唯一主产品。
- 产品团队先做需求清单、demo、投标响应模板、验收材料。
- 销售拿真实项目回源验证客户是否愿意为食安+供应链付费。

必须验证：
- 教育/学校 20 个 A 级标书或附件。
- 医院/机关/园区各 10 个 A 级样本。
- 至少 5 个真实销售机会验证报价接受度。

### 4. P3 教育局/集团监管平台包

可信度：中，战略价值高但不可规模化假设。  
理由：证据集中在监管型项目，金额高但周期和交付风险也高。

立即动作：
- 只做 1-2 个标杆方案。
- 必须一期/二期/三期拆分。
- 无分期验收不进 commit。

暂不做：
- 不作为完成 2000 万的自然主路径。
- 不做无限定制平台。

### 5. 硬件/视频AI/物联/工程

可信度：需求存在，但不是我方主产品。  
理由：硬件信号强，但硬件参数、施工、安装、验收和售后风险大。

立即动作：
- 做伙伴清单。
- 做硬件参数库。
- 做接口兼容表。
- 做 no-bid 规则。

暂不做：
- 不主导 EPC、装修、厨具、布线、劳务、食材供应、纯硬件总包。

## 30 天补证计划

| 周期 | 目标 | 样本要求 | 产出 |
|---|---|---|---|
| 第1周 | 修正样本池 | 过滤餐饮服务、食材配送、泛信息化、异常大额 | 可信样本清单 |
| 第2周 | 补 A 级标书 | 教育20、医院10、金融10、机关10、园区10 | A级功能证据表 |
| 第3周 | 销售验证 | 5个真实机会绑定P1/P2报价 | 报价接受度记录 |
| 第4周 | 产品定版 | 只保留被证实的模块 | P0/P1/P2/P3正式包 |

## 现在给 CEO 的话

不要现在拍“P2 就是全年主产品”。  
应该拍的是：

1. 允许 P0/P1 先卖，拉收入。
2. 要求 30 天内用 A 级标书和真实销售机会验证 P2。
3. P3 只做标杆，不进规模化承诺。
4. 硬件工程只走伙伴，不由我方主导。
5. 30 天后再开一次产品路线会，用补证结果决定研发排期。
"""
    (OUT / "产品策略_保守修订版.md").write_text(conservative, encoding="utf-8")


def main() -> None:
    source_audit, weakness, confidence, stats = source_audit_tables()
    write_report(source_audit, weakness, confidence, stats)


if __name__ == "__main__":
    main()
