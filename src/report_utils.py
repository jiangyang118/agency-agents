from __future__ import annotations

from pathlib import Path

import pandas as pd
from docx import Document

from .config import OUTPUT_DIR, SOURCE_ROOT, TABLE_DIR
from .io_utils import read_csv, write_markdown


def generate_report(df: pd.DataFrame) -> Path:
    stage = read_csv(TABLE_DIR / "market_stage_summary.csv")
    region = read_csv(TABLE_DIR / "region_priority.csv")
    product = read_csv(TABLE_DIR / "product_module_summary.csv")
    competitors = read_csv(TABLE_DIR / "competitor_summary.csv")
    opp = read_csv(OUTPUT_DIR / "sales_opportunity_list.csv")
    price_outliers = read_csv(TABLE_DIR / "price_outliers.csv")
    sm = df[df["relevance_level"].isin(["strong", "medium"])]
    p0 = len(opp[opp.get("priority", "") == "P0"]) if not opp.empty else 0
    top_regions = "、".join(region.head(8)["province"].astype(str).tolist()) if not region.empty else "待补"
    top_products = "、".join(product.head(8)["module"].astype(str).tolist()) if not product.empty else "待补"
    top_competitors = "、".join(competitors.head(10)["competitor_group"].astype(str).tolist()) if not competitors.empty else "待补"
    text = f"""# 智慧食堂招投标市场分析与产品机会报告

## 1. 一句话结论

当前招投标库更适合用于“市场信号 + 销售线索 + 竞品与产品参数方向”的组合判断：全量 {len(df):,} 条记录中，strong + medium 相关项目 {len(sm):,} 条；最可落地的动作不是泛泛扩大市场口径，而是围绕学校/教育局、政府/机关事业、金融/银行三类场景，把结算入口、营养健康、食安监管、采购进销存和监管平台拆成可投标产品包。

## 2. 数据来源与口径

- 主要来源目录：`{SOURCE_ROOT}`。
- 统一主表：`outputs/unified_smart_canteen_tender.csv`。
- 已知口径：全量记录约 5017 条；strong + medium 口径由关键词和原始相关性字段复算；详情证据按 A/B/C/D 分级。
- 根目录用户指定的 `final/`、`process/`、`trace/` 路径不存在，但在上述交付目录发现同名文件，因此本次采用交付目录作为真实数据源。

## 3. 证据边界与可信度说明

- A级：公开源站、本地公开正文或附件证据，可优先用于逐标判断。
- B级：授权导出正文，可用于需求和产品聚类，逐标报价前建议回源核验。
- C级：聚合页或候选线索，只能用于发现线索和排队。
- D级：当前无可验证详情，不能宣称已完整下载。
- 招投标金额只能作为市场和竞品信号，不能等同于我方成交或竞品真实收入。

## 4. 市场阶段结构

阶段分布见 `outputs/tables/market_stage_summary.csv`。当前数据覆盖中标通知、招标公告、采购意向、合同公告、候选人公示等阶段，因此既能做历史成交信号分析，也能筛近期销售线索。更稳妥的使用方式是：中标/合同用于竞品与价格回溯，采购意向/招标/意见征集/重新招标用于销售跟进。

## 5. 区域与需求方场景

重点区域建议优先看：{top_regions}。区域优先级不是只看数量，还叠加 A/B 级证据占比和近期机会数量，详见 `outputs/tables/region_priority.csv`。

## 6. 市场在买什么

高频产品模块包括：{top_products}。这说明“智慧食堂”采购通常是组合包：入口结算负责触达和效率，营养健康负责差异化，食安监管和进销存负责合规闭环，视频AI/硬件与数据大屏负责平台型项目交付。

## 7. 产品机会地图

- P0：前厅结算入口 + 营养健康差异化。适合先做基础结算包和营养增强包。
- P0：校园食安监管平台。适合学校/教育局与政府/机关事业场景。
- P1：硬件参数库与集成商生态。避免只报软件而漏掉设备、施工、验收。
- P1：金融/银行渠道共建。把支付和结算入口转化为行业方案。

## 8. 竞品格局

重点竞品/生态对象包括：{top_competitors}。南京小牛、雄伟科技、派客朴食、满客宝/正奇晟业、浙江云澎更接近直接竞争；正元智慧、新开普偏智慧校园/一卡通；阳光智园偏教育局监管型校园食安平台；银联商务偏支付/结算；海康威视、TP-LINK 等偏硬件与生态角色。

## 9. 重点案例

### 海淀区校园食安项目

海淀项目不是单一食堂系统，而是教委监管平台、学校端食安管理、视频AI、物联网设备、现场基础硬件、厨具/晨检等硬件、系统集成、评分与验收材料的组合项目。对我方的启发是：必须建立硬件参数库、评分响应材料、验收材料和多端监管闭环。

### 阳光智园教育局监管型项目

阳光智园项目更偏学校膳食经费管理、食材集采/采购、营养食谱、食品安全智慧管理云平台、明厨亮灶/AI巡检、日常台账，以及教育局、学校、供应商、家长多端协同。对我方学校/教育局方案的启发是：营养能力不能孤立表达，必须嵌入经费、食安、采购和多端协同。

## 10. 我方机会动作

1. 把基础结算包、营养增强包、食安进销存扩展包做成三档可报价产品包。
2. 对教育局监管平台包补齐多校监管、经费监管、供应商履约、家长透明和领导驾驶舱。
3. 建立硬件参数库：摄像机、交换机、NVR、智能秤、留样柜、农残检测、IoT 网关。
4. 建立竞品 battlecard：直接竞争、合作、渠道、硬件伙伴、生态集成商分开处理。
5. 对 P0 销售线索建立 48 小时回源核验机制。

## 11. 投标策略建议

投标材料要先补资质、软著、信息安全、食安能力证明、硬件检测报告、售后服务承诺、运维方案、培训方案、数据安全方案、接口对接说明、第三方硬件兼容说明。高频加分项包括结算效率、支付/一卡通兼容、AI识别、明厨亮灶、食安台账、采购溯源、营养食谱、多端协同、数据大屏、本地化服务和成功案例。

## 12. 销售线索与近期机会

近期机会清单输出到 `outputs/sales_opportunity_list.xlsx`。当前 P0 机会 {p0:,} 条。P0 判断条件包括 strong 相关、A/B 级证据、预算明确、处于采购意向/招标公告/意见征集/重新招标阶段，且场景为教育/学校、政府/机关事业或金融/银行。

## 13. 产品规划建议

- 近期 7 天：把三档产品包、教育局监管平台包、硬件参数库和 P0 机会回源清单做成销售可用版本。
- 近期 30 天：把案例库、竞品参数库、评分响应模板和报价拆分模板沉淀为投标资产。
- 后续：把每日招投标采集、证据等级、销售线索、回源状态和售前动作接到 CRM 或看板。

## 14. 风险与待补

- 异常金额项目 {len(price_outliers):,} 条已输出到 `outputs/tables/price_outliers.csv`，不能直接纳入真实智慧食堂市场规模。
- B/C/D 级证据需要回源，尤其是聚合页、候选线索、无正文或附件缺失记录。
- 缺少评分办法、技术参数和附件的记录不能用于逐标报价结论。

## 15. 7天行动清单

1. Day 1：核验 P0 销售机会源站和联系人。
2. Day 2：输出基础结算包、营养增强包、食安进销存扩展包报价结构。
3. Day 3：整理海淀案例硬件参数库和评分响应模板。
4. Day 4：整理阳光智园教育局监管型功能地图。
5. Day 5：完成竞品 battlecard 和差异化话术。
6. Day 6：用 3 个 P0 机会模拟投标响应。
7. Day 7：复盘线索转化和缺失证据，更新自动化规则。

## 16. 附录：字段口径、证据等级、数据表说明

- 字段口径见 `outputs/unified_smart_canteen_tender.csv`。
- 证据等级见 `config/evidence_rules.yml`。
- 产品标签见 `config/product_keywords.yml`。
- 场景标签见 `config/scene_keywords.yml`。
- 竞品别名见 `config/competitor_aliases.yml`。
"""
    path = OUTPUT_DIR / "智慧食堂招投标市场分析与产品机会报告.md"
    write_markdown(text, path)
    generate_docx(text, OUTPUT_DIR / "智慧食堂招投标市场分析与产品机会报告.docx")
    return path


def generate_docx(markdown_text: str, path: Path) -> None:
    doc = Document()
    for line in markdown_text.splitlines():
        if not line.strip():
            continue
        if line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("### "):
            doc.add_heading(line[4:], level=3)
        elif line.startswith("- "):
            doc.add_paragraph(line[2:], style="List Bullet")
        elif line[:3].strip(".").isdigit():
            doc.add_paragraph(line, style="List Number")
        else:
            doc.add_paragraph(line)
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)


def write_data_quality_report(df: pd.DataFrame, inventory: dict | None = None) -> Path:
    required = ["record_id", "project_name", "stage", "publish_date", "province", "buyer_name", "relevance_level", "evidence_level"]
    missing_counts = {c: int(df[c].isna().sum() + (df[c].astype(str).str.len() == 0).sum()) for c in required if c in df.columns}
    duplicate_records = int(df["record_id"].duplicated().sum()) if "record_id" in df else 0
    duplicate_projects = int(df["project_key"].duplicated().sum()) if "project_key" in df else 0
    outliers = int(df["amount_outlier_flag"].sum()) if "amount_outlier_flag" in df else 0
    low = int(df["amount_low_flag"].sum()) if "amount_low_flag" in df else 0
    sm = int(df["relevance_level"].isin(["strong", "medium"]).sum())
    text = f"""# 数据质量报告

## 自动校验结果

- 金额单位转换：已将 `金额_万元` 和 `amount_yuan` 统一到 `amount_normalized_yuan`，异常大额 {outliers:,} 条，异常低价 {low:,} 条。
- 日期解析：已生成 `year`、`quarter`、`month`；不可解析日期保留为空。
- 场景识别：按 `config/scene_keywords.yml` 和原始需求方类型识别。
- 产品模块标签：按 `config/product_keywords.yml` 支持多标签命中。
- 竞品别名归并：按 `config/competitor_aliases.yml` 归并。
- 证据等级：按 A/B/C/D 解释并生成 `confidence_score`、`needs_backtrace`、`needs_manual_check`。
- strong + medium 子集：{sm:,} 条，可通过 `relevance_level in ['strong','medium']` 复现。
- 重复值：`record_id` 重复 {duplicate_records:,} 条；同项目链路 `project_key` 重复 {duplicate_projects:,} 条，未粗暴删除。

## 关键字段缺失计数

{pd.DataFrame([missing_counts]).to_markdown(index=False)}

## 缺失路径与影响

用户指定的顶层 `final/`、`process/`、`trace/`、`智慧食堂招投标内容整理稿_for_chatgpt.md` 当前不存在；已在 `data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/` 找到同名交付包并作为本次来源。影响是：报告中的“顶层路径盘点”会标为缺失，但分析结果不受影响。

## 后续人工核验清单

1. P0 销售机会逐条回源，确认源站正文、附件、预算、评分办法和联系人。
2. 对 1000 万以上项目确认是否包含土建、宽泛信息化或餐饮服务承包。
3. 对 B/C/D 级证据补源站和附件，不用于逐标报价结论。
4. 对供应商为空但项目高相关的记录补候选人/中标人。
5. 对产品模块高频但缺参数的项目补硬件型号、软件功能和验收条款。
"""
    path = OUTPUT_DIR / "data_quality_report.md"
    write_markdown(text, path)
    return path
