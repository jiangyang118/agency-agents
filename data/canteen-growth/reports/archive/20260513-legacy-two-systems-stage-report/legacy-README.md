# 智慧食堂增长操作系统汇报包

生成日期：2026-05-13

## 为什么之前不在一个文件夹

之前按系统归属存放：

- HTML 汇报：`data/canteen-growth/reports/`
- 招投标情报 Excel 模板与日跑结果：`data/canteen-growth/tender-intelligence/`
- 客户需求挖掘 Excel/CSV 输出：`customer-demand-mining/outputs/`
- 收入与项目源表：`data/canteen-growth/source-files/`

这种结构适合自动化长期运行，但不适合你直接打开汇报材料。因此现在整理成一个统一交付文件夹，本目录就是汇报包入口。

## 打开入口

- `index.html`：主 HTML 汇报。
- `index/weekly_product_report.md`：客户需求挖掘周报。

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
- `smart-canteen-tender-analysis-template.xlsx`：旧版合并预览模板。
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
