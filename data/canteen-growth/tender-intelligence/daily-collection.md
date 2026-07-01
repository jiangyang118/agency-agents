# 每日招投标采集说明

## 业务门禁

- 支持月销 300 万目标的环节：商机、渠道、成交、客单价。
- 7 天内最小交付物：可复跑每日采集脚本、独立信息源/关键词文件、统一每日 Excel 账本、证据日志。
- Owner：24-35 号招投标情报 Agent；业务复核 Owner 由 Jack 指定。
- 验收：每天 09:00 把前一天数据回写到同一个 Excel 账本，能看到线索、企业补联任务、来源证据、待复核项。
- 不做的影响：会降低招投标商机发现、竞品监控和中标企业跟进效率，直接影响商机与成交。

## 文件

- `config/sources.json`：信息源清单，后续新增网站只改这里。
- `config/keywords.json`：关键词、阶段词、正负向相关词，后续扩词只改这里。
- `config/competitor-companies.json`：从 Mac 本地竞品资料提取的竞品/生态公司观察清单。
- `config/seed-urls.json`：区间实验用候选 URL，默认不参与每日自动化。
- `scripts/collect_daily_tenders.py`：每日采集、清洗、去重、Excel/CSV/日志输出。
- `templates/daily-contact-columns.csv`：中标企业联系人补联字段口径。
- `automation/daily_yesterday_prompt.md`：每日 09:00 自动化执行契约。

## Agent 协同

每日轻量链路：

`24 编排 -> 25 来源 -> 26 证据 -> 27 实体 -> 32 企业补联 -> 35 Excel/销售动作`

周度深拆链路仍沿用 `agent-roster.md` 的 24-35 完整链路；每日 Excel 是周度 L0/L5 的输入，不替代项目深拆表。

## 输出目录

每日自动化不再生成 `runs/daily/YYYY-MM-DD/`。固定输出为：

- `runs/smart/tender_daily/smart_canteen_tender_daily.xlsx`
- `runs/smart/tender_daily/smart_canteen_tender_daily_records.csv`
- `runs/smart/tender_daily/smart_canteen_tender_daily_yifangbao_fields.csv`
- `runs/smart/tender_daily/smart_canteen_tender_daily_run_log.json`

累计、历史归类和年度表统一放在：

- `runs/smart/cutting_daily/smart_canteen_tender_master.xlsx`
- `runs/smart/cutting_daily/smart_canteen_tender_master.csv`
- `runs/smart/cutting_daily/smart_canteen_tender_daily_observations.csv`
- `runs/smart/cutting_daily/smart_canteen_tender_historical_records.csv`
- `runs/smart/cutting_daily/smart_canteen_tender_YYYY.xlsx`

## 本地运行

默认采集前一天：

```bash
python3 data/canteen-growth/tender-intelligence/scripts/collect_daily_tenders.py
```

验证配置和 Excel 结构，不联网：

```bash
python3 data/canteen-growth/tender-intelligence/scripts/collect_daily_tenders.py --dry-run
```

小范围联网验证：

```bash
python3 data/canteen-growth/tender-intelligence/scripts/collect_daily_tenders.py \
  --target-date 2026-05-12 \
  --max-sources 3 \
  --max-query-groups 2 \
  --max-results-per-query 2
```

区间实验：

```bash
python3 data/canteen-growth/tender-intelligence/scripts/collect_daily_tenders.py \
  --start-date 2026-04-01 \
  --end-date 2026-05-13 \
  --include-broad-search \
  --seed-urls data/canteen-growth/tender-intelligence/config/seed-urls.json
```
