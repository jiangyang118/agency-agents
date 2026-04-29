# Agent Operating Manual

## 调用顺序

1. 00 Chief Growth Orchestrator 判断任务。
2. 01 Deal Evidence 查真实成交。
3. 02-04 校验产品、食安、营养能力。
4. 05-06 补充招投标和竞品信号。
5. 07-08 做 ICP 和方案包推荐。
6. 09-10 生成方案书、POC 和 ROI。
7. 11-12 支持销售发现和异议处理。
8. 13-18 做客户成功、内容、数据质量、集成、定价和 QBR 案例。

## 质量门

- 必须有 evidenceLevel。
- 关键事实必须有 sourceId 或 sourceRow。
- 对外输出必须脱敏。
- 未验证能力必须标记为需要售前确认或规划中。
