# 数据质量报告

## 自动校验结果

- 金额单位转换：已将 `金额_万元` 和 `amount_yuan` 统一到 `amount_normalized_yuan`，异常大额 108 条，异常低价 1,277 条。
- 日期解析：已生成 `year`、`quarter`、`month`；不可解析日期保留为空。
- 场景识别：按 `config/scene_keywords.yml` 和原始需求方类型识别。
- 产品模块标签：按 `config/product_keywords.yml` 支持多标签命中。
- 竞品别名归并：按 `config/competitor_aliases.yml` 归并。
- 证据等级：按 A/B/C/D 解释并生成 `confidence_score`、`needs_backtrace`、`needs_manual_check`。
- strong + medium 子集：1,908 条，可通过 `relevance_level in ['strong','medium']` 复现。
- 重复值：`record_id` 重复 0 条；同项目链路 `project_key` 重复 249 条，未粗暴删除。

## 关键字段缺失计数

|   record_id |   project_name |   stage |   publish_date |   province |   buyer_name |   relevance_level |   evidence_level |
|------------:|---------------:|--------:|---------------:|-----------:|-------------:|------------------:|-----------------:|
|           0 |              0 |       0 |              0 |          0 |          299 |                 0 |                0 |

## 缺失路径与影响

用户指定的顶层 `final/`、`process/`、`trace/`、`智慧食堂招投标内容整理稿_for_chatgpt.md` 当前不存在；已在 `data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market/` 找到同名交付包并作为本次来源。影响是：报告中的“顶层路径盘点”会标为缺失，但分析结果不受影响。

## 后续人工核验清单

1. P0 销售机会逐条回源，确认源站正文、附件、预算、评分办法和联系人。
2. 对 1000 万以上项目确认是否包含土建、宽泛信息化或餐饮服务承包。
3. 对 B/C/D 级证据补源站和附件，不用于逐标报价结论。
4. 对供应商为空但项目高相关的记录补候选人/中标人。
5. 对产品模块高频但缺参数的项目补硬件型号、软件功能和验收条款。
