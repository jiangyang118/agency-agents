# 招投标情报 Agent 编排

## 目标

把智慧食堂招投标分析固化为一组可持续更新的 agent 人格，而不是依赖临时提示词。每周自动化必须按这里的角色顺序执行，并把执行中发现的字段缺口、规则冲突、人格边界问题写入更新 backlog。

## Agent 队列

| 顺序 | Agent | 文件 | 责任 |
|---|---|---|---|
| 1 | Tender Intelligence Orchestrator | `agents/canteen-growth/24-tender-intelligence-orchestrator-agent.md` | 编排 L0-L7 流程和质量门禁 |
| 2 | Tender Source Discovery | `agents/canteen-growth/25-tender-source-discovery-agent.md` | 发现公开/授权来源 |
| 3 | Tender Document Intelligence | `agents/canteen-growth/26-tender-document-intelligence-agent.md` | 解析网页、PDF、Word、Excel、截图和导出表 |
| 4 | Tender Entity Extraction | `agents/canteen-growth/27-tender-entity-extraction-agent.md` | 抽取项目、企业、金额、日期、阶段并去重 |
| 5 | Tender Customer Need | `agents/canteen-growth/28-tender-customer-need-agent.md` | 拆客户需求、建设范围和业务意图 |
| 6 | Tender Product BOM | `agents/canteen-growth/29-tender-product-bom-agent.md` | 拆产品清单、BOM、价格、品牌型号 |
| 7 | Tender Software Requirement | `agents/canteen-growth/30-tender-software-requirement-agent.md` | 拆软件端详细功能、非功能、证明要求 |
| 8 | Tender Compliance Matrix | `agents/canteen-growth/31-tender-compliance-matrix-agent.md` | 拆评分标准、材料清单和扣分风险 |
| 9 | Tender Company Intelligence | `agents/canteen-growth/32-tender-company-intelligence-agent.md` | 做招标方、中标方、候选方、厂商企业画像 |
| 10 | Tender Price To Win | `agents/canteen-growth/33-tender-price-to-win-agent.md` | 做价格标杆和报价风险分析 |
| 11 | Tender Go No Go | `agents/canteen-growth/34-tender-go-no-go-agent.md` | 给 Go/Watch/Partner/No-Go/Needs Review 结论 |
| 12 | Tender Report CRM | `agents/canteen-growth/35-tender-report-crm-agent.md` | 生成周报、销售动作、机会卡和 agent 更新 backlog |

## 调用逻辑

```mermaid
flowchart TD
  A["24 Orchestrator"] --> B["25 Source Discovery"]
  B --> C["26 Document Intelligence"]
  C --> D["27 Entity Extraction"]
  D --> E["28 Customer Need"]
  D --> F["29 Product BOM"]
  E --> G["30 Software Requirement"]
  F --> H["31 Compliance Matrix"]
  G --> H
  D --> I["32 Company Intelligence"]
  F --> J["33 Price To Win"]
  I --> J
  E --> K["34 Go No-Go"]
  F --> K
  G --> K
  H --> K
  I --> K
  J --> K
  K --> L["35 Report CRM"]
  L --> M["Agent Update Backlog"]
```

## 每日模式

每日 09:00 的前一天招投标采集不跑完整 L0-L7 深拆，只跑轻量链路：

`24 -> 25 -> 26 -> 27 -> 32 -> 35`

- 24：确认日期窗口、采集门禁和验收。
- 25：只从 `config/sources.json` 读取来源。
- 26：保存公开网页、附件、导出表证据。
- 27：抽取项目、企业、金额、日期、阶段。
- 32：生成中标/候选企业联系人补联任务；授权源受阻时标记 `auth_required`。
- 35：输出每日 Excel、待复核清单、销售动作和周度深拆候选。

高价值或高相关项目再进入 28-34，生成 L2-L6 维度表。

## 分工边界

- `产品清单` 只由 29 号主责，30 号不得把软件功能塞回产品清单。
- `软件端详细参数表` 只由 30 号主责，29 号只保留软件采购标的一行摘要。
- `产品清单`、`软件端详细参数表`、`技术参数矩阵` 同属 L3，必须放入同一个表格文件 `03_procurement_technical_response.xlsx`。
- L1-L7 不同维度必须拆成不同表格文件，不得再输出一个所有维度混在一起的项目总表。
- `评分标准` 和 `证明材料清单` 只由 31 号主责，其他 agent 只能引用 score_rule_id。
- `我方产品差异性` 由 34 号决策输入和 35 号输出共同驱动，但不得改写原始需求。
- 所有 agent 产生的事实字段必须能引用 26 号生成的 `source_id`。

## 持续更新机制

每周执行后，35 号 Agent 必须输出 `agentUpdateBacklog`，格式如下：

| 字段 | 说明 |
|---|---|
| agent_file | 需要更新的人格文件 |
| issue_type | 字段缺口/规则冲突/职责重叠/质量问题/来源合规问题 |
| evidence | 触发该更新建议的项目或 source_id |
| proposed_change | 建议写入人格的规则 |
| priority | P0/P1/P2/P3 |
| owner | 默认 Codex，业务侧 owner 由 Jack 指定 |
| status | proposed/accepted/updated/rejected |

更新规则：

1. 只把真实执行中反复出现的问题写入 agent 人格。
2. 单次偶发问题先进入 backlog，不直接改人格。
3. 涉及合规、账号、付费、验证码、企业敏感信息的规则必须优先写入 Critical Rules。
4. 更新人格后，必须同步检查 `weekly_codex_prompt.md` 和 Excel 模板是否需要调整。

## 验收标准

- 新项目能被分配到明确 agent。
- 每个 sheet 有唯一主责 agent。
- 每周输出能回溯到 agent 和 source_id。
- 人格更新有 backlog，不靠口头记忆。
