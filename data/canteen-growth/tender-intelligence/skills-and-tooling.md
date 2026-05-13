# Skill 与工具清单

## 本地已可用能力

| 能力 | 位置/名称 | 用途 | 结论 |
|---|---|---|---|
| 招投标市场分析规则 | `docs/tender-market-analysis-guide.md` | 过滤智慧食堂相关公告、金额分层、竞品频次 | 直接复用 |
| Tender Market Agent | `agents/canteen-growth/05-tender-market-agent.md` | 去重、噪声识别、机会分类 | 直接复用 |
| Competitor Intelligence Agent | `agents/canteen-growth/06-competitor-intelligence-agent.md` | 中标公司/竞品/伙伴分析 | 直接复用 |
| Browser / Playwright | 已安装技能 `browser-use:browser`、`playwright` | 登录态页面、动态页面、截图证据 | 可用，需遵守网站规则 |
| Weekly Report | 已安装技能 `weekly-report` | 周度报告表达层 | 可用 |
| Company Research | 已安装技能 `company-research` | 公司画像与竞品研究 | 可用 |
| Excel 处理 | Codex bundled Python + `openpyxl` | 生成/读取 xlsx 模板、大表、项目单表 | 可用 |

## 联网发现的外部候选

| Skill/工具 | 来源 | 适配点 | 风险结论 |
|---|---|---|---|
| `web-search-skill` | https://clawhub.ai/skills/web-search-skill | 适合中国网络环境的百度/必应搜索，可发现招标公告 | 低到中；会抓搜索页，安装前仍需审代码 |
| `web-scraper` | https://clawhub.ai/guifav/web-scraper | 多策略网页抽取、结构化元数据、Playwright fallback | 中；依赖较多，适合做采集底座 |
| `crawl4ai` | https://clawhub.ai/skills/crawl4ai | AI 辅助网页结构化抽取，适合复杂 HTML | 中；需确认本地依赖和目标网站合规 |
| `pharmaceutical-bidding` | https://clawhub.ai/skills/pharmaceutical-bidding | 招投标采集、筛选、评估流程非常接近 | 不建议直接安装；含企业微信/配置读取风险，可借鉴流程 |
| `tianyancha-cn` | https://clawhub.ai/skills/tianyancha-cn | 天眼查/企查查/爱企查企业信息查询流程 | 可候选；需要合法 API token 或授权访问 |
| `qichacha` | https://clawhub.ai/skills/qichacha | 企业基本信息、知识产权查询 | 谨慎/暂不安装；公开扫描提示硬编码第三方 API key 与 HTTP 依赖源 |
| `excel-xlsx` | https://clawhub.ai/ivangdavila/excel-xlsx | 高质量 Excel 读取、编辑、格式保留 | 可候选；与当前内置 openpyxl 能力重叠 |
| `xlsx-cn` | https://clawhub.ai/skills/xlsx-cn | 中文 Excel 创建、读取、公式和图表 | 可候选；安装前需看完整文件 |
| `excel-batch-processor` | https://clawhub.ai/skills/excel-batch-processor | 批量合并/拆分/清洗 Excel | 可候选；适合后续批量项目单表整理 |
| `tender-writer` | https://clawhub.ai/shendingyi/tender-writer | 标书技术方案生成 | 谨慎；偏投标方案生成，不是采集分析主链路 |
| `weekly-report-generator` | https://clawhub.ai/1kalin/weekly-report-generator | 结构化周报模板 | 可候选；本地已有周报技能，可不装 |

## 成熟平台能力基准

本次按大公司/成熟招投标情报平台的能力拆分重新校准，不把“爬数据”当作完整方案。

| 平台/公司 | 典型能力 | 对我们的启发 | 来源 |
|---|---|---|---|
| Deltek GovWin IQ | 早期机会识别、分析师洞察、竞品/伙伴、价格情报、CRM/API 集成、合规矩阵和 bid outline | 需要补齐 `早期机会发现`、`合规矩阵`、`价格-to-win`、`CRM/管道动作` 四类 skill | https://www.deltek.com/en/products/business-development/govwin |
| Deltek GovWin IQ BD Automation | Smart fit scores、smart tags、AI + analyst、RFP 要求抽取、bid outlines、compliance matrix | 我们的自动化要有 `fit score`、`参数/要求逐条抽取`、`签核/复核状态`，不是只做摘要 | https://www.deltek.com/en/government-contracting/govwin/business-automation |
| GovTribe | 聚合政府机会、award、spending 数据，做 opportunity identification、market intelligence、AI research、capture 协作 | 需要把 `公告采集`、`中标/历史花费`、`企业/合同实体统一` 放成一个数据层 | https://docs.govtribe.com/user-guide/getting-started-understanding-the-basics/what-is-govtribe |
| HigherGov | Opportunities、Awards、Agencies、Vehicles、Programs、Awardee analysis、labor pricing、partner finder、alerts、downloads | 需要增加 `中标历史/竞品频次`、`伙伴发现`、`价格标杆`、`保存搜索/提醒` | https://www.highergov.com/market-intelligence/ |
| HigherGov Market Analysis | 趋势、份额、类别、地图、vehicle ranking、awardee ranking | 周报不只列项目，还要输出区域/客户类型/竞品/金额趋势 | https://docs.highergov.com/market-intelligence/market-analysis-tool |
| 乙方宝 | 招标/中标/采购意向/拟在建聚合、AI 匹配、微信/App 推送、招标方背景、上下游图谱、竞争对手预判、阶段标记、截止提醒 | 国内第一层信息源应包括 `智能匹配`、`阶段提醒`、`招标方背景`、`竞争对手预判` | https://apps.apple.com/cn/app/id1453141728 |
| 千里马招标网 | 全国招标预告、招标公告、中标、变更、拟建项目，定制和推送 | 用作交叉来源和补漏，不替代原始公告 | https://apps.apple.com/cn/app/id6448519607 |
| 企查查 | 企业查询、风险监控、关系图谱、API、批量查询、招投标、行业分析、企业画像 | 企业画像 skill 必须包含工商、风险、知识产权、历史招投标、批量补全 | https://www.qichacha.dev/bidding/ |
| 天眼查/企业尽调类平台 | 企业信息、关系挖掘、风险动态监控、OpenAPI、准入尽调、风险监控 | 适合做供应商/竞品尽调，但必须走授权/API，不做登录绕过 | https://www.jd-credit.com/ |

## 应采用的 Skill 架构

按 MECE 逻辑，后续不是找一个万能 skill，而是组合这些角色：

| Skill 名称 | 输入 | 输出 | 对应表 |
|---|---|---|---|
| Source Discovery Skill | 关键词、地区、时间范围、平台 | 候选公告 URL/导出文件/来源清单 | 来源证据、周度项目大表 |
| Web/PDF Ingestion Skill | URL、PDF、Word、HTML、截图 | 原文、附件、本地证据、source_id | 来源证据 |
| Tender Entity Extraction Skill | 原文和附件 | 项目、采购方、代理、金额、时间、阶段 | 项目概览、阶段历史 |
| Customer Need Structuring Skill | 原文需求段落 | requirement_id、需求域、业务意图、验收方式 | 客户需求清单、建设范围 |
| Product BOM Extraction Skill | 清单/报价/技术规格 | item_id、标的类型、品牌型号、数量、价格 | 产品清单 |
| Software Requirement Extraction Skill | 软件功能/技术参数章节 | software_req_id、功能域、功能模块、证明要求、重要标识 | 软件端详细参数表 |
| Compliance Matrix Skill | 评分标准、参数、资质要求 | score_rule_id、evidence_req_id、扣分风险、签核状态 | 评分标准、证明材料清单 |
| Company Intelligence Skill | 公司名、统一信用代码、项目关系 | company_id、资质、历史中标、风险、伙伴/竞品判断 | 投标公司分析、企业画像 |
| Price-to-Win Skill | 历史中标、报价、产品清单 | 价格区间、竞品报价、毛利风险、报价建议 | 周度报告、应标策略与动作 |
| Go/No-Go Scoring Skill | 项目概览、需求、评分、竞品、我方能力 | 相关性评分、胜率、风险、跟进优先级 | 项目概览、应标策略与动作 |
| Report & CRM Skill | 全部结构化表 | 周报、销售动作、提醒、管道更新 | weekly-analysis.md、应标策略与动作 |

其中 `产品清单` 和 `软件端详细参数表` 分别由 `Product BOM Extraction Skill` 与 `Software Requirement Extraction Skill` 处理，不能合并，也不能承担客户需求或竞品分析职责。

## 当前落地组合

当前不安装第三方 skill，先使用：

1. 本仓库 Tender Market Agent + Competitor Intelligence Agent。
2. Codex Browser/Playwright 做授权范围内网页采集和截图。
3. Bundled Python + openpyxl 生成大表和项目单表。
4. `tianyancha-cn` 作为后续企业画像候选，但只有在确认天眼查 API/账号授权后再启用。
5. 自建 `Product BOM Extraction`、`Software Requirement Extraction`、`Compliance Matrix`、`Go/No-Go Scoring` 四个本地流程，优先服务智慧食堂场景。

如要安装第三方 skill，必须先按 `skill-vetter` 完整复核文件与依赖，不把密钥写入仓库。
