# Canteen Growth Agency v0.4

v0.4 的目标是把“真实成交 + 智慧营养健康餐厅研究包”融合成一个本地可运行、可测试、可持续补数的增长操作系统。

## 与 v0.3 的差异

- v0.3：真实成交数据驱动，重点是 Deal Ledger、方案包推荐和方案生成。
- v0.4：在 v0.3 基础上融合智慧营养健康餐厅产品资料、食安系统资料、营养健康依据和招投标市场信号。
- 业务定位从“智慧食堂”升级为“智慧营养健康餐厅 + 食安监管 + 智能结算 + 后厨进销存 + 系统集成”的复合型项目。

## 数据源说明

- 真实成交：当前仓库未找到指定 Excel，系统内置 v0.3 已确认的 11 条收入记录 / 10 个合并项目样例，并标记 `source_file_missing_using_v03_verified_sample`。
- 研究包：已定位 zip：`/Users/jack/code/099-github/notebooklm-mcp/output/chatgpt-intake/smart_nutrition_restaurant_chatgpt_research_pack_20260427.zip`。
- 招投标：v0.4 MVP 内置样例市场库；真实 Excel 已在研究包 source index 中记录，后续可扩展为完整解析。

## 成交证据驱动逻辑

系统先查真实成交证据，再查产品资料和招投标市场信号。证据等级包括：

- `real_deal_evidence`
- `product_material_evidence`
- `tender_market_signal`
- `assumption`
- `unknown`

成交表为无成本口径，系统禁止输出毛利、利润或确定节省比例。

## 产品研究包抽取逻辑

`ingest-research-pack` 先建立 source index，并生成结构化知识库：

- `product-capabilities.json`
- `food-safety-capabilities.json`
- `nutrition-basis.json`
- `tender-market-summary.json`
- `competitor-profiles.json`

PDF 如果未做完整文本抽取，应标记低文本抽取状态，不脑补内容。

## 招投标市场库处理逻辑

招投标记录只作为市场线索和竞品分析依据，不等同于我方真实成交。系统按相关性、金额带、低相关噪声和竞品频次处理。

## 智能体组织架构

v0.4 使用 19 个编号 Agent：00 总指挥，01 成交证据，02 产品能力，03 食安，04 营养健康，05 招投标市场，06 竞品，07 ICP，08 方案包，09 方案书，10 POC ROI，11 销售发现，12 异议处理，13 客户成功，14 内容增长，15 数据质量，16 集成架构，17 定价包装，18 QBR 案例。

## CLI 使用方法

```bash
node ./bin/canteen-growth.js ingest-deals
node ./bin/canteen-growth.js ingest-research-pack
node ./bin/canteen-growth.js market
node ./bin/canteen-growth.js playbook --example government
node ./bin/canteen-growth.js proposal --example countySchools --external
node ./bin/canteen-growth.js roi --baselineQueueMinutes 18 --resultQueueMinutes 12
node ./bin/canteen-growth.js success --usageRate 0.62 --openIssues 5
node ./bin/canteen-growth.js brief --example stateOwnedGroup
```

## 方案包

v0.4 内置 10 个方案包：政务机关智慧营养餐厅基础包、国企集团员工餐数字化升级包、企业园区智慧餐厅效率提升包、校园食安监管与营养成长包、高校多食堂运营包、医院营养餐与食安监管包、团餐公司多项目经营中台包、中央厨房/集配中心追溯包、已有系统 AI 营养增强包、食安 AI 巡检与明厨亮灶升级包。

## 验收标准

- `npm test` 通过。
- `ingest-deals` 输出总金额 2951450，收入记录数 11，2025 年金额 2390070，2026 年金额 561380。
- `playbook` 能为 8 类样例客户生成方案包。
- `proposal` 能引用成交证据并支持外部脱敏。
- 所有 ROI 输出都带假设和禁止事项。

## v0.5 路线图

接入 CRM、企业微信/飞书、BI 看板、MySQL/PostgreSQL、OSS 文件存储、自动招投标监控、Word/PPT 自动生成、客户成功续费提醒、多 Agent 编排和真实 POC 数据自动校准 ROI。
