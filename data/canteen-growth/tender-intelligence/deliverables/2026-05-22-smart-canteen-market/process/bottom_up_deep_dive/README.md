# 源站优先全量深挖过程层

本目录保存本轮“源站公告和附件优先、授权导出正文其次、聚合页线索最后”的过程数据。

## 文件说明

- `bottom_up_tender_detail_full.csv`：5017 条市场记录的逐标深挖结果。关键字段包括 `smart_relevance_level`、`deep_dive_status`、`best_evidence_tier`、需求摘要、参数摘要、前厅/后厨/平台能力、证据片段和源站路径。
- `source_fetch_log.csv`：313 个源站 URL 的抓取日志，包含状态码、内容类型、原始运行目录路径、交付包追溯路径和 SHA256。
- `attachment_index.csv`：58 个附件候选的抓取日志，包含附件 URL、原始运行目录路径、交付包追溯路径和 SHA256。
- `product_item_signal_full.csv`：429 条产品/设备/模块信号，用于后续按前厅、后厨、平台、AI 数据能力聚类。
- `coverage_summary.csv`：本轮覆盖率、失败原因、相关性分层、产品信号聚类的汇总表。

## 状态口径

- `detail_extracted`：已从公开源站、本地公开正文、授权导出正文或附件证据中抽出可用详情。
- `evidence_found_needs_manual_review`：有证据来源，但当前自动抽取不能确认完整参数，需要人工复核原文。
- `no_detail_evidence`：当前批次未找到可验证详情，不能当作“已下载完整公告”。

本轮没有绕过登录、验证码、付费页或站点防护。被拦截、超时、404、附件过大等情况全部保留在日志中。
