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

## 当前落地组合

第一版不安装第三方 skill，先使用：

1. 本仓库 Tender Market Agent + Competitor Intelligence Agent。
2. Codex Browser/Playwright 做授权范围内网页采集和截图。
3. Bundled Python + openpyxl 生成大表和项目单表。
4. `tianyancha-cn` 作为后续企业画像候选，但只有在确认天眼查 API/账号授权后再启用。

如要安装第三方 skill，必须先按 `skill-vetter` 完整复核文件与依赖，不把密钥写入仓库。
