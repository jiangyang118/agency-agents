# 智慧食堂增长分析系统汇报包

生成日期：2026-05-13

## 新版定位

本汇报包已从旧版“两个系统功能阶段汇报”重构为：

```text
智慧食堂增长分析系统：市场、销售过程、产品研发三条主线
```

核心不是说明做了多少功能，而是用公式化方法推导增长结果：

```text
经营结果 = 市场机会 × 覆盖率 × 转化率 × 客单价 × 收入质量
```

月度有效收入口径：

```text
月度有效收入
= 目标账户数
× 建联覆盖率
× 有效对话率
× 需求确认率
× 方案/投标转化率
× 成交率
× 平均客单价
× 验收确认率
```

## 打开入口

- `index.html`：团队版 1/2，讲“为何干”，说明市场、建联、产品研发三条主线为什么必须放到一张经营账里。
- `how-ai-agent-execution.html`：团队版 2/2，讲“如何干”，说明数据怎么装、AI Agent 怎么分工、周度和月度怎么执行、输出如何验收。
- `index/weekly_product_report.md`：客户需求挖掘周报样例。

旧版入口 `../two-systems-growth-operating-report-20260512.html` 已改为跳转页，自动打开本目录的 `index.html`。

## 旧体系归档

旧版材料已归档到：

```text
/Users/jack/code/099-github/agency-agents/data/canteen-growth/reports/archive/20260513-legacy-two-systems-stage-report/
```

归档内容：

- `legacy-standalone-report.html`
- `legacy-package-index.html`
- `legacy-README.md`
- `ARCHIVE_NOTE.md`

## 新版逻辑

### 1. 总

回答一个问题：

```text
300 万月销目标下，市场机会够不够、账户覆盖够不够、转化率够不够、客单价够不够、收入质量够不够。
```

### 2. 分

外部数据线：

```text
招投标数据
→ 市场规模
→ 区域热度
→ 客户类型
→ 产品需求
→ 竞品格局
→ 目标账户池
```

内部数据线：

```text
建联/项目/会议/交付/回款文件
→ 触达
→ 有效建联
→ 需求确认
→ 方案/投标
→ 成交
→ 验收
→ 回款
```

产品研发线：

```text
产品/研发证据
→ 软件功能
→ 硬件参数
→ 标准方案
→ 投标证明材料
→ 交付/验收模板
→ 增收、降本、降风险
```

### 3. 合

把三条线合成经营闭环：

```text
增长缺口 = 目标收入 - 当前可预测收入
当前可预测收入 = 当前有效商机金额 × 预计成交率 × 验收确认率
目标商机金额 = 月度销售目标 / 预计成交率
```

本版已吸收线程 `019e2077-87eb-7163-9485-a82378ec388f` 的产品研发主线：产品和研发不再单独汇报“做了多少功能”，而是进入产品 ROI、模块渗透、硬件参数、标准方案和 30/60/90 天复盘。

## Excel 文件

### `excel/tender-dimension-workbooks/`

招投标情报系统的维度化 Excel 模板和海淀参考表：

- `00_weekly_portfolio.xlsx`：周度项目大表。
- `01_project_global.xlsx`：项目全局视角。
- `02_customer_demand.xlsx`：客户与需求视角。
- `03_procurement_technical_response.xlsx`：采购标的与技术响应，包含产品清单、软件端详细参数。
- `04_scoring_compliance.xlsx`：评分标准与证明材料。
- `05_company_competition.xlsx`：中标/投标公司与竞争生态。
- `06_our_strategy.xlsx`：我方差异性与应标策略。
- `07_evidence_governance.xlsx`：来源证据与人工复核。
- `smart-canteen-tender-analysis-template.xlsx`：旧版合并预览模板，仅作历史参考。
- `2025-haidian-campus-food-safety-reference.xlsx`：海淀区校园食安参考样表。

### `excel/tender-runs/`

招投标情报与目标客户的已生成结果：

- `smart_canteen_tender_daily_2026-05-12.xlsx`
- `smart_canteen_tender_daily_2026-05-12.csv`
- `smart-canteen-7day-validation-targets.csv`

### `excel/customer-demand/`

客户需求挖掘系统输出：

- `requirement_pool.xlsx`：需求池 Excel。
- `requirement_pool.csv`：需求池 CSV。
- `product_backlog.csv`：产品 backlog。
- `product_suggestions.csv`：产品建议。

### `excel/source-finance/`

收入与项目源表：

- `2025-2026年项目收入与支出情况汇总表-团餐（无成本）.xlsx`

## 原始系统目录

这个汇报包是便于查看的复制件。后续自动化仍然在原始系统目录运行：

- 招投标情报系统：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence`
- 客户需求挖掘系统：`/Users/jack/code/099-github/agency-agents/customer-demand-mining`
- 汇报包：`/Users/jack/code/099-github/agency-agents/data/canteen-growth/reports/two-systems-growth-operating-report-20260512`
