# 智慧食堂客户需求挖掘系统 MVP

## 目标

从已授权导出的项目表、企业微信聊天、微信聊天片段、会议纪要、交付记录和售后问题中挖掘客户需求，输出：

- `outputs/requirement_pool/requirement_pool.xlsx`
- `outputs/weekly_reports/weekly_product_report.md`
- `outputs/backlog/product_backlog.csv`
- `outputs/product_suggestions/product_suggestions.csv`

核心链路：

```text
客户原话 -> 需求信号 -> 功能模块 -> 业务场景 -> 研发建议 -> 产品路线图
```

## 边界

这个项目不直接操作企业微信、微信或项目表 App。

- 不破解微信或企业微信本地数据库。
- 不绕过登录、权限、验证码、加密或付费限制。
- 只处理放入 `data/inbox/` 的已授权资料。
- 所有客户数据先做脱敏处理。
- 所有需求必须绑定原文证据。
- 无法判断的内容标记为需人工确认。

## 输入目录

```text
data/inbox/
  project_table/   # 项目表，CSV/XLSX/JSON
  wecom_chat/      # 企业微信聊天导出，TXT/MD/JSON
  wechat_chat/     # 微信聊天片段，TXT/MD/JSON
  meeting_notes/   # 会议纪要，TXT/MD/JSON
  after_sales/     # 售后/验收/交付问题，CSV/XLSX/TXT/MD/JSON
```

## 当前 MVP 能力

1. 读取项目表：项目名称、客户、客户类型、成交金额、阶段、采购模块、负责人、验收条件、竞品。
2. 读取聊天文本：解析时间、说话人、角色、内容，并尽量关联项目。
3. 抽取需求信号：能不能、希望、最好、验收、竞品、接口、报表、监管、交付问题等。
4. 需求分类：按智慧食堂模块和需求类型分类。
5. 需求聚类：按模块 + 需求类型合并同类需求。
6. 优先级评分：客户数量、项目金额、验收/成交影响、复用价值、战略匹配、竞品压力、研发复杂度。
7. 输出需求池、产品周报、研发 backlog、产品建议。

## 运行

使用 Codex bundled Python 或系统 Python 均可；若安装了 `openpyxl`，会额外输出 xlsx。

```bash
/Users/jack/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 \
  customer-demand-mining/src/run_pipeline.py \
  --root customer-demand-mining
```

## 输出

```text
data/processed/projects.csv
data/processed/messages.csv
data/processed/demand_signals.csv
outputs/requirement_pool/requirement_pool.csv
outputs/requirement_pool/requirement_pool.xlsx
outputs/weekly_reports/weekly_product_report.md
outputs/backlog/product_backlog.csv
outputs/product_suggestions/product_suggestions.csv
```

## 人工审核流程

```text
模型抽取需求
-> 产品经理初审
-> 销售 / 交付确认
-> 合并重复需求
-> 打优先级
-> 进入产品评审会
-> 决定是否进入版本规划
```

需求状态建议：

- 待确认
- 已确认
- 已合并
- 进入排期
- 转定制
- 暂缓
- 驳回

## Mock 数据说明

`data/inbox/` 里的 `mock_*` 文件只用于验证流程，不代表真实客户需求。
