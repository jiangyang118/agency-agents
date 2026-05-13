# 每日智慧食堂招投标采集自动化提示词

每天 09:00 执行，目标是抓取“前一天”发布或更新的智慧食堂 / 团餐数字化 / 食堂信息化 / 食安监管相关招投标、采购意向、中标成交、合同公告和更正信息，生成可给销售与方案团队使用的 Excel。

## 工作区

`/Users/jack/code/099-github/agency-agents/data/canteen-growth/tender-intelligence`

## 固定输入

- 信息源：`config/sources.json`
- 关键词：`config/keywords.json`
- 每日字段模板：`templates/daily-contact-columns.csv`
- Agent 编排：`agent-roster.md`
- 周度维度模型：`dimension-model.md`

## 执行链路

每日模式只跑轻量链路：

1. `24 Tender Intelligence Orchestrator Agent`：确认日期窗口、门禁、验收。
2. `25 Tender Source Discovery Agent`：只从 `config/sources.json` 读取来源，不临时硬编码。
3. `26 Tender Document Intelligence Agent`：保存公开网页/附件/导出表证据，生成 `source_id` 和 `evidence_path`。
4. `27 Tender Entity Extraction Agent`：抽取项目、阶段、采购人、中标人、金额、时间并去重。
5. `32 Tender Company Intelligence Agent`：对中标/候选企业生成补联任务；只用公开、授权或用户导出数据，不绕过登录、验证码或付费墙。
6. `35 Tender Report CRM Agent`：输出每日 Excel、销售动作、待复核清单和下一步深拆建议。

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

## 输出路径

在 `runs/daily/YYYY-MM-DD/` 下生成：

- `smart_canteen_tender_daily_YYYY-MM-DD.xlsx`
- `smart_canteen_tender_daily_YYYY-MM-DD.csv`
- `smart_canteen_tender_daily_YYYY-MM-DD_run_log.json`

Excel 至少包含：

- `daily_records`：每日线索主表。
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
- 天眼查、爱企查、企查查只走授权账号/API/人工导出，不写密钥，不读取浏览器 cookie、localStorage、密码或验证码。
- 采购人/代理机构电话不能冒充中标公司电话。
- 过滤明显占位电话和平台客服号，例如 `0818-0000000`、`18012345678`。

## 验收标准

- 输出 Excel 能打开，且包含上述 sheet。
- 每条记录至少有 `source_platform`、`source_url`、`project_name`、`stage`、`relevance_score`、`review_status`。
- 无法确认前一天日期、来源为授权账号、页面阻断、相关性低或金额高于 1000 万的记录必须进入 `manual_review`。
- 最终报告明确：数据日期、记录数、来源数、命中关键词、Excel 路径、阻断来源、需要授权的来源。
