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

## 周度输出契约

每次运行应至少生成：

1. `runs/YYYY-WW/master/smart-canteen-tender-master.xlsx`
2. `runs/YYYY-WW/projects/<project-id>.xlsx`
3. `runs/YYYY-WW/evidence/source-index.md`
4. `runs/YYYY-WW/companies/company-pool-delta.xlsx`
5. `runs/YYYY-WW/report/weekly-analysis.md`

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
