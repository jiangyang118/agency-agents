# 源站优先全量深挖追溯层

本目录保存本轮全量深挖的可追溯证据。

## 文件说明

- `manifest.json`：运行时间、输入规模、输出文件、覆盖率核心数字。
- `source_pages/`：公开源站页面落地文件。每条记录在 `process/bottom_up_deep_dive/source_fetch_log.csv` 中有 `deliverable_local_path` 和 SHA256。
- `attachments/`：公开附件或附件候选落地文件。每条记录在 `process/bottom_up_deep_dive/attachment_index.csv` 中有 `deliverable_local_path` 和 SHA256。

## 追溯方式

1. 在 `final/智慧食堂源站优先全量深挖_最终工作簿.xlsx` 的 `逐标深挖全量` sheet 找到项目。
2. 看 `best_evidence_tier`、`source_urls`、`origin_urls`、`attachment_paths`。
3. 如果需要验证原文，按 `source_fetch_log.csv` 或 `attachment_index.csv` 中的 `deliverable_local_path` 和 `sha256` 回到本目录。

本目录只保存可公开访问或用户授权导出的证据，不保存绕过登录、验证码、付费页、WAF 的内容。
