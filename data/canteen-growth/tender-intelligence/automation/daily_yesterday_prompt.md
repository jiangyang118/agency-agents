# 每日智慧食堂招投标采集自动化提示词

每天 09:00 执行，目标是抓取“前一天”发布或更新的智慧食堂 / 团餐数字化 / 食堂信息化 / 食安监管相关招投标、采购意向、中标成交、合同公告和更正信息，并把本次采集结果回写进固定总表，形成销售与方案团队持续使用的一张累计表。

**统一输出原则**：定时任务不是“跑一次生成一个日期文件夹”。每次运行必须把新采集结果追加/回写到 `runs/smart/tender_daily/` 下的固定每日采集账本，并同步更新 `runs/smart/cutting_daily/` 下的累计总表、历史归类表、年度表和源头回溯表。

## 工作区

`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence`

## 固定输入

- 信息源：`config/sources.json`
- 关键词：`config/keywords.json`
- 每日字段模板：`templates/daily-contact-columns.csv`
- 乙方宝兼容字段模板：`templates/yifangbao-export-columns.csv`
- Agent 编排：`agent-roster.md`
- 周度维度模型：`dimension-model.md`

## 执行链路

每日模式只跑轻量链路：

1. `24 Tender Intelligence Orchestrator Agent`：确认日期窗口、门禁、验收。
2. `25 Tender Source Discovery Agent`：只从 `config/sources.json` 读取来源，不临时硬编码。
3. `26 Tender Document Intelligence Agent`：保存公开网页/附件/导出表证据，生成 `source_id` 和 `evidence_path`。
4. `27 Tender Entity Extraction Agent`：抽取项目、阶段、采购人、中标人、金额、时间并去重。
5. `32 Tender Company Intelligence Agent`：对中标/候选企业生成补联任务；只用公开、授权或用户导出数据，不绕过登录、验证码或付费墙。
6. `35 Tender Report CRM Agent`：把本次记录、销售动作、待复核清单和下一步深拆建议回写到累计总表；每日文件仅作为审计底稿。

全量线索补充链路：

- 乙方宝、千里马等商业聚合平台用于“授权账号线索发现/用户导出”，不作为唯一事实源。
- 历史导出统一使用本项目内 `imports/historical_exports/` 的副本，不再依赖 NotebookLM/ChatGPT intake 外部目录。
- Jack 扫码登录后导出的 Excel/CSV 放入 `imports/authorized_exports/`；不保存 cookie、localStorage、密码、验证码或 token。
- 每次导入或重建后运行 `scripts/trace_tender_origins.py`，从授权导出和 raw HTML 中抽取源头域名、原始 URL、平台提示和回溯动作。
- 能回溯到源头平台的项目，优先用政府采购、公共资源交易、央企采购、运营商采购、军队采购等源头公告确认事实；不能回溯的保留为聚合线索并进入人工复核。

高价值项目再进入 28-34 的 L2-L6 深拆；每日采集本身不强制生成每项目 7 个维度表。

## 推荐命令

```bash
python3 data/canteen-growth/tender-intelligence/scripts/collect_daily_tenders.py
```

指定日期或做小范围验证：

```bash
python3 data/canteen-growth/tender-intelligence/scripts/collect_daily_tenders.py \
  --target-date YYYY-MM-DD \
  --max-sources 3 \
  --max-query-groups 2 \
  --max-results-per-query 2
```

## 输出路径与回写规则

主交付是固定累计总表，每次定时任务必须更新：

- `runs/smart/cutting_daily/smart_canteen_tender_master.xlsx`
- `runs/smart/cutting_daily/smart_canteen_tender_master.csv`
- `runs/smart/cutting_daily/smart_canteen_tender_master_yifangbao_fields.csv`
- `runs/smart/cutting_daily/smart_canteen_tender_daily_observations.csv`
- `runs/smart/cutting_daily/smart_canteen_tender_master_run_log.json`
- `runs/smart/cutting_daily/smart_canteen_tender_YYYY.xlsx`
- `runs/smart/cutting_daily/smart_canteen_tender_YYYY_yifangbao_fields.csv`
- `runs/smart/cutting_daily/smart_canteen_tender_historical_records.csv`
- `runs/smart/cutting_daily/smart_canteen_tender_historical_original.csv`

回写口径：

- `master_records` / `smart_canteen_tender_master.csv` 是去重后的累计项目总表，适合业务查看和销售线索池维护。
- `daily_observations` / `smart_canteen_tender_daily_observations.csv` 是每次定时任务的观测流水，保留同一项目在不同日期/来源中的重复出现，适合审计和趋势判断。
- `daily_summary` 汇总每次定时任务的记录数、待复核数、丢弃命中数、来源数、查询组数和日志路径。
- 定时任务最终报告必须先报告总表路径和累计计数，再报告统一每日账本路径。

每日采集数据统一回写到 `runs/smart/tender_daily/` 下的固定文件，不再生成 `runs/daily/YYYY-MM-DD/`：

- `smart_canteen_tender_daily.xlsx`
- `smart_canteen_tender_daily_records.csv`
- `smart_canteen_tender_daily_yifangbao_fields.csv`
- `smart_canteen_tender_daily_run_log.json`

同时必须维护源头回溯产物：

- `runs/smart/cutting_daily/tender_origin_trace.xlsx`
- `runs/smart/cutting_daily/tender_origin_candidates.csv`
- `runs/smart/cutting_daily/tender_origin_domain_rollup.csv`
- `runs/smart/cutting_daily/tender_origin_trace_run_log.json`

业务查看默认只使用 `runs/smart/cutting_daily/smart_canteen_tender_master.xlsx`；按年度查看使用 `runs/smart/cutting_daily/smart_canteen_tender_YYYY.xlsx`。每日采集账本只作为可追溯审计底稿，不作为主查看入口。

Excel 至少包含：

- `乙方宝字段`：按历史 Excel 原始 23 个中文字段输出的兼容视图。
- `daily_records`：累计每日采集线索账本。
- `current_run_records`：本次运行线索明细。
- `winner_contacts`：中标/候选企业联系人补联任务表。
- `source_evidence`：来源证据表。
- `company_pool_delta`：企业池增量。
- `manual_review`：待人工复核项。
- `source_coverage`：来源覆盖和采集状态。
- `keyword_coverage`：关键词覆盖和命中情况。
- `agent_handoff`：每日 agent 分工。

## 合规边界

- 只采集公开页面、授权账号可见页面、合法 API 或用户导出的文件。
- 不绕过登录、验证码、付费墙、WAF 或反爬限制。
- 乙方宝作为线索发现源，关键事实应尽量回链到政府采购、公共资源交易或原始公告。
- 乙方宝/千里马授权账号只允许人工扫码登录和用户导出；定时任务不读取、不保存、不复用登录态。
- 天眼查、爱企查、企查查只走授权账号/API/人工导出，不写密钥，不读取浏览器 cookie、localStorage、密码或验证码。
- 采购人/代理机构电话不能冒充中标公司电话。
- 过滤明显占位电话和平台客服号，例如 `0818-0000000`、`18012345678`。

## 验收标准

- 本次采集必须已经回写到 `runs/smart/cutting_daily/smart_canteen_tender_master.xlsx` 和 `runs/smart/cutting_daily/smart_canteen_tender_daily_observations.csv`；最终报告不得只给每日账本路径。
- 每日统一 Excel 能打开，且包含上述 sheet。
- 每日、总表、年度表必须保留 `乙方宝字段` sheet；对应 CSV 字段必须和 `templates/yifangbao-export-columns.csv` 一致。
- 总表 Excel 能打开，且至少包含 `master_records`、`daily_observations`、`manual_review`、`duplicate_or_repeat`、`daily_summary`、`source_coverage_history`、`keyword_coverage_history`、`discarded_history`。
- 按年 Excel 必须随总表同步更新；已有历史导入位于 `runs/smart/cutting_daily/smart_canteen_tender_historical_records.csv` 时，重建总表必须自动纳入历史记录。
- 源头回溯表必须能打开，并给出候选源头域名、源头 URL、匹配到的 source_id、置信度和下一步动作。
- 每条记录至少有 `source_platform`、`source_url`、`project_name`、`stage`、`relevance_score`、`review_status`。
- 无法确认前一天日期、来源为授权账号、页面阻断、相关性低或金额高于 1000 万的记录必须进入 `manual_review`。
- 最终报告明确：数据日期、本次记录数、总表去重记录数、总表观测数、历史导入记录数、来源数、命中关键词、总表 Excel 路径、总表 CSV 路径、总表观测流水 CSV 路径、总表乙方宝字段 CSV 路径、按年 Excel 路径、每日审计 Excel/CSV/run log 路径、阻断来源、需要授权的来源。
