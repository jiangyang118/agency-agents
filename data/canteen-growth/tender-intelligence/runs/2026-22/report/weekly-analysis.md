# 2026-22 智慧食堂招投标周度分析

- 时间窗口：2026-05-25 至 2026-05-29 17:04 Asia/Shanghai
- 责任链路：24 编排；25 来源；26 证据；27 实体；28 需求；29 BOM；30 软件参数；31 评分合规；32 企业；33 价格；34 Go/No-Go；35 报告/CRM
- 项目数：3；深拆项目数：0；可见金额合计：0.00 元；待人工复核：0

## 机会信号
- P-202622-001 石柱土家族自治县马武中学校食堂 明厨亮灶 监控系统维修维护 招标 公告(原...：light_service_or_accessory，采购意向，金额 8500.00元，下一步：7天内确认官方原文、采购联系人、是否允许软件/硬件/运营伙伴联合切入
- P-202622-002 [审合同] 明厨亮灶 服务-乙方宝官网：light_service_or_accessory，采购意向，金额 未披露，下一步：7天内确认官方原文、采购联系人、是否允许软件/硬件/运营伙伴联合切入
- P-202622-003 公开 招标 公告_中国政府采购网：light_service_or_accessory，招标，金额 未披露，下一步：7天内确认官方原文、采购联系人、是否允许软件/硬件/运营伙伴联合切入

## 客户需求变化
- 本周强信号集中在银行/运营商渠道的智慧食堂、学校/医院智慧食堂软硬件、食安智慧化全域服务。
- 纯餐饮外包与食材配送仍有金额，但不能直接等同为信息化管道，应作为客户入口或运营伙伴线索。

## 高频技术参数
- 支付/一卡通/刷脸消费、订餐打餐、后台管理、数据报表、接口对接。
- 食安监管场景关注食材采购、出入库、财务资金、消费行为、明厨亮灶视频、AI预警和工单闭环。

## 合规与我方缺口
- 多数授权导出缺官方标书附件，评分细则、BOM、软件参数需人工下载复核。
- 我方材料优先补支付/一卡通接口、AI食安监管、明厨亮灶、智慧餐厅设备联调案例。

## 下周销售动作
- A-202622-01 补齐浦江教育、南京鼓楼医院、金华电信等项目官方采购文件和联系人；验收：每个项目至少1条官方原文或采购联系人
- A-202622-02 整理食安监管AI、明厨亮灶、支付/一卡通、订餐打餐四类标准参数响应模板；验收：形成可复用参数矩阵
- A-202622-03 核查银行/运营商项目是否需要本地集成商或硬件伙伴联合投标；验收：输出伙伴池候选名单

## 关键输出与责任 Agent
- `00_weekly_portfolio.xlsx`：24/35。
- `01_project_global.xlsx`：24/27/34。
- `02_customer_demand.xlsx`：28。
- `03_procurement_technical_response.xlsx`：29 产品清单，30 软件端详细参数表。
- `04_scoring_compliance.xlsx`：31。
- `05_company_competition.xlsx`：32。
- `06_our_strategy.xlsx`：34/35。
- `07_evidence_governance.xlsx`：26/35。

## agentUpdateBacklog
| agent_file | issue_type | evidence | proposed_change | priority | owner | status |
|---|---|---|---|---|---|---|
| agents/canteen-growth/25-tender-source-discovery-agent.md | 来源合规问题 | 本周多条乙方宝/千里马授权导出缺官方原文 | 增加官方原文补链优先级和无法补链时的needs_manual_check规则 | P1 | Codex | proposed |
| agents/canteen-growth/30-tender-software-requirement-agent.md | 字段缺口 | 银行/运营商项目频繁出现支付、一卡通、接口、对账要求 | 补充支付结算/一卡通/银行渠道接口字段 | P1 | Codex | proposed |
| agents/canteen-growth/35-tender-report-crm-agent.md | 质量问题 | 外包餐饮服务和智慧食堂软件项目容易混入同池 | 报告中强制分开信息化机会与纯餐饮运营机会 | P2 | Codex | proposed |

## 来源合规说明
- 仅使用公开页面、已存在本地公开 HTML、用户授权导出文件和浏览器可访问搜索结果。
- 未绕过登录、验证码、付费墙或反爬控制；聚合/账号细节统一标记 `needs_manual_check`。
