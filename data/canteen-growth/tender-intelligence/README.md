# 智慧食堂招投标周度分析工作区

## 目标

每周采集智慧食堂、校园食安、团餐、明厨亮灶、食材采购验收、营养健康、智慧后厨、食堂结算等相关招标、投标和中标信息，沉淀为销售增长可用的市场线索、竞品信号和投标拆解资料。

## 新想法门禁

- 支持月销 300 万目标的环节：商机、成交、渠道、客单价。
- 7 天内最小交付物：一份周度大表、一批项目单表、企业池更新和来源证据清单。
- Owner：Codex 周度自动化；业务复核 Owner 由 Jack 指定。
- 验收方法：能打开最新周度目录，看到 `master` 大表、每项目独立表、来源证据、企业池增量和下周建议。
- 不做的影响：会降低招投标线索发现、竞品监控和投标参数复用效率，影响商机与成交。

## 目录

- `references/`：参考 Excel 与历史标书样表。
- `templates/`：周度大表、项目单表、企业池字段模板。
- `raw/`：每周原始网页、公告、PDF、截图、导出表。
- `runs/`：每周正式输出目录，格式建议为 `YYYY-WW/`。
- `companies/`：乙方宝、天眼查、企查查、爱企查等企业池与竞品画像。
- `automation/`：周度 Codex 自动化提示词与执行说明。
- `config/`：每日采集的信息源与关键词清单，后续扩充来源和关键词先改这里。
- `scripts/`：每日采集、清洗、去重和 Excel 输出脚本。

## 每日采集

每日 09:00 运行 `automation/daily_yesterday_prompt.md`，默认采集前一天数据，输出到 `runs/daily/YYYY-MM-DD/`：

- `smart_canteen_tender_daily_YYYY-MM-DD.xlsx`
- `smart_canteen_tender_daily_YYYY-MM-DD.csv`
- `smart_canteen_tender_daily_YYYY-MM-DD_run_log.json`

每日模式只跑轻量 Agent 链路：24 编排、25 来源、26 证据、27 实体、32 企业补联、35 Excel/销售动作。高价值项目再进入 28-34 深拆，并汇入周度 L0-L7 输出。

## 周度输出契约

每次运行应至少生成：

1. `runs/YYYY-WW/00_weekly_portfolio.xlsx`
2. `runs/YYYY-WW/projects/<project-id>/01_project_global.xlsx`
3. `runs/YYYY-WW/projects/<project-id>/02_customer_demand.xlsx`
4. `runs/YYYY-WW/projects/<project-id>/03_procurement_technical_response.xlsx`
5. `runs/YYYY-WW/projects/<project-id>/04_scoring_compliance.xlsx`
6. `runs/YYYY-WW/projects/<project-id>/05_company_competition.xlsx`
7. `runs/YYYY-WW/projects/<project-id>/06_our_strategy.xlsx`
8. `runs/YYYY-WW/projects/<project-id>/07_evidence_governance.xlsx`
9. `runs/YYYY-WW/companies/company-pool-delta.xlsx`
10. `runs/YYYY-WW/report/weekly-analysis.md`

## 分析逻辑

所有项目表格必须遵守 `dimension-model.md`：同一维度放在一个 Excel，不同维度拆成不同 Excel。

- `项目概览`、`阶段历史` 是项目全局视角。
- `客户画像`、`客户需求清单`、`建设范围` 是客户与需求视角。
- `产品清单`、`软件端详细参数表`、`技术参数矩阵` 是采购标的与技术响应视角。
- `评分标准`、`证明材料清单` 是评标与合规视角。
- `投标公司分析`、`企业画像` 是竞争与生态视角。
- `我方产品差异性`、`应标策略与动作` 是我方策略视角。
- `来源证据`、`待复核项` 是证据与治理视角。

`产品清单` 和 `软件端详细参数表` 不是与客户需求、评分标准、企业画像并列的同层级概念，而是“采购标的与技术响应视角”的两个 sheet，统一放在 `03_procurement_technical_response.xlsx`。产品清单回答“买什么”，软件端详细参数回答“软件怎么满足”，客户需求回答“为什么买”，评分标准回答“怎么得分”，我方差异回答“我们怎么赢”。

模板索引：

- `templates/dimension-workbooks.csv`：维度到表格文件的映射。
- `templates/dimension-workbooks/`：按 L0-L7 拆好的正式 Excel 模板。
- `templates/smart-canteen-tender-analysis-template.xlsx`：旧版合并视图，仅用于快速预览，不作为正式输出契约。

## Agent 编排

招投标情报任务固定调用 `agent-roster.md` 中的 24-35 号 Agent：

- 24 号负责整体编排。
- 25-27 号负责来源、文档、实体主数据。
- 28-31 号负责客户需求、产品清单、软件参数、评分合规。
- 32-34 号负责企业画像、价格-to-win、Go/No-Go。
- 35 号负责周报、销售动作和 agentUpdateBacklog。

后续每周运行后，如发现字段缺口、职责重叠、合规风险或质量规则不足，由 35 号写入 `agentUpdateBacklog`，再决定是否更新对应 agent 人格文件。

## 参考样表

已复制参考文件：

- `references/2025-haidian-campus-food-safety-reference.xlsx`

该文件的关键工作表包括：

- `产品清单-1800万元`
- `软件端详细技术参数表-1800万元`
- `我方产品差异性`
- `评分标准-1800万元`
- `3包-2000万元`
- `3个包的评分表`
- `3个包的建设范围`
- `3家中标厨具商分析`

后续项目单表必须保留这些维度，允许按项目实际情况增删字段，但不能删除来源 URL、采集日期、人工复核状态和差异性结论。
