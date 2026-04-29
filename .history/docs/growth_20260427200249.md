你是一个资深 B2B SaaS 增长系统架构师、食堂信息化行业产品负责人、数据工程师、售前方案专家和全栈研发 Agent。

请基于当前仓库，实现 “Canteen Growth Agency v0.4：真实成交 + 智慧营养健康餐厅研究包融合版”。

这不是一个普通文档生成任务，也不是一个聊天机器人任务。目标是把我们历史真实成交数据、智慧营养健康餐厅产品资料、食安系统资料、营养健康依据、招投标市场数据、方案书模板、POC/ROI、客户成功增购逻辑，沉淀成一个可运行、可测试、可持续迭代的“食堂信息化行业增长操作系统”。

一、必须读取和使用的输入资料

请优先读取以下资料。如果文件名或路径不同，请在仓库和当前工作目录中搜索相近文件名。

1. 真实成交项目表
文件名可能为：
- 2025-2026年项目收入与支出情况汇总表-团餐 （无成本）(1).xlsx

用途：
- 建立真实成交证据库
- 复盘已成交客户类型、成交金额、模块组合、交付周期、销售机会来源
- 校准方案包、客户优先级、项目金额区间、销售打法

上一版 v0.3 已经沉淀的关键结论必须继承：
- 该表为“无成本”口径，不能用于毛利判断
- 约 11 条收入记录，合计约 295.14 万元
- 30 万元以上项目贡献占比较高，应优先复制 30-70 万元级方案包
- 增长主线应从“行业假设优先”调整为“成交证据驱动优先”
- 真实成交形态不是单纯 SaaS，而是软件、智能硬件、AI 视频、食安设备、展示大屏、网络施工、实施服务的组合型项目

2. 智慧营养健康餐厅研究包
文件名可能为：
- smart_nutrition_restaurant_chatgpt_research_pack_20260427.zip

该 zip 包内可能包含：
- 01_product_overview/01_product_manual_20260125.pptx
- 02_product_planning/02_product_plan_202507.pptx
- 03_food_safety/03_food_safety_system_intro_20250808.pptx
- 04_industry_report/04_china_catering_industry_report_2025.pdf
- 05_prepared_foods/05_prepared_food_industry_top100_2024.pdf
- 06_nutrition_basis/06_chinese_dietary_guidelines_2022_pages_1_94.pdf
- 07_tender_data/07_smart_canteen_tender_data_2023_2025.xls
- 00_README.md
- 00_manifest.tsv

用途：
- 提取当前产品能力边界
- 建立产品模块知识库
- 建立食安系统知识库
- 建立营养健康依据知识库
- 建立招投标市场机会库
- 建立竞品与客户需求知识库
- 生成更贴近康比特智慧营养健康餐厅定位的方案包

注意：
- 07_smart_canteen_tender_data_2023_2025.xls 可能是 Excel 2007+ 格式但扩展名为 .xls，不要只按扩展名判断格式。
- PDF 可能存在扫描件或文本抽取困难。如果无法完整抽取，请记录 source_status=scanned_or_low_text_extract，不要伪造内容。
- 对无法读取的资料，要记录失败原因，但不能因此中断全部任务。

3. 上一版 v0.3 文档或 Prompt
文件名可能为：
- 食堂信息化增长操作系统_v0.3_真实成交数据版_20260427.docx
- Canteen_Growth_Agency_v0.3_Real_Deals_Internal_20260427.docx

用途：
- 继承上一版的数据结构、CLI 思路、方案包、智能体编制、销售闭环
- 本次不是重新开始，而是在 v0.3 基础上升级到 v0.4

二、核心业务判断

请把以下判断作为系统设计的强约束：

1. 我们不是做普通智慧食堂，而是做“智慧营养健康餐厅 + 食安监管 + 智能结算 + 后厨进销存 + 系统集成”的复合型项目。

2. 营养健康不是孤立模块。
资料中已经明确：多数客户首先关心的是结算效率、食安监管、系统集成和稳定交付，营养模块如果不能连接前厅结算、后厨配餐、用户健康数据和经营看板，就容易变成“可有可无”的展示功能。
因此系统必须遵守：
- 营养为核
- 集成为体
- 结算和食安是切入点
- 营养健康是差异化和增值点
- 数据闭环才是长期壁垒

3. 产品结构必须围绕“一平台、三系统、N 硬件”组织：
- 一平台：统一数据中心 / 数据中台
- 三系统：
  - 营养结算系统
  - 智能进销存系统
  - 食安监管系统
- N 硬件：
  - 智能称重台
  - 绑盘机
  - AI 识别结算台
  - RFID 结算台
  - 智能 POS
  - 人脸闸机
  - 智能保温柜
  - 人员晨检机
  - 食品留样柜
  - 农残检测仪
  - AI 摄像头
  - 温湿度传感器
  - 有害气体检测仪
  - 餐具消毒柜
  - 电子菜牌
  - 前厅展示大屏
  - 后厨余量看板

4. 食安系统必须按“人、货、场”三维管控组织：
- 人：健康证、晨检、工装、门禁、考勤、人员违规行为
- 货：供应商资质、采购、验收、农残检测、入库、出库、库存、留样、溯源
- 场：明厨亮灶、AI 视频巡检、温湿度、烟雾、有害气体、消毒、环境风险

5. 商业路径必须区分两类：
- 已有结算软硬件基础的餐厅：主推 AI 营养模块对接、营养健康服务、数据看板、年度软件服务费 ARR
- 新建或改造餐厅：主推软硬件一体化整体解决方案，提升项目客单价

6. 项目复制的优先方向：
- 政府机关 / 政务后勤
- 国企集团 / 央企总部
- 企业园区 / 制造业园区
- 学校 / 高校 / 教育局
- 医院 / 养老 / 特殊膳食场景
- 团餐公司 / 中央厨房 / 多项目经营方
- 部队 / 监狱 / 封闭式管理场景

三、v0.4 总体目标

请实现一个本地可运行的增长系统，支持以下闭环：

真实成交数据
→ 成交证据库
→ 产品能力知识库
→ 招投标市场库
→ 客户画像识别
→ 方案包推荐
→ 项目建议书 / POC 方案生成
→ ROI 假设与校准
→ 客户成功增购建议
→ 销售内容和案例沉淀

系统必须服务真实增长，而不是生成漂亮但无用的咨询材料。

四、请创建或升级以下目录结构

请根据当前仓库情况创建，若已有相似目录，请合并而不是重复创建。

data/canteen-growth/
  deals/
    raw/
    normalized/
    deal-evidence.json
    deal-summary.json
  research-pack/
    source-index.json
    product-capabilities.json
    food-safety-capabilities.json
    nutrition-basis.json
    tender-market-summary.json
    competitor-profiles.json
  customers/
  opportunities/
  projects/
  poc/
  roi/
  success/
  examples/

agents/canteen-growth/
  00-chief-growth-orchestrator.md
  01-deal-evidence-agent.md
  02-product-capability-agent.md
  03-food-safety-agent.md
  04-nutrition-health-agent.md
  05-tender-market-agent.md
  06-competitor-intelligence-agent.md
  07-icp-segmentation-agent.md
  08-solution-package-agent.md
  09-proposal-agent.md
  10-poc-roi-agent.md
  11-sales-discovery-agent.md
  12-objection-handling-agent.md
  13-customer-success-agent.md
  14-content-growth-agent.md
  15-data-quality-agent.md
  16-integration-architecture-agent.md
  17-pricing-packaging-agent.md
  18-qbr-case-agent.md

templates/canteen-growth/
  proposals/
  poc/
  roi/
  qbr/
  sales-brief/
  opportunity-cards/
  content/
  case-studies/

docs/
  canteen-growth-v0.4.md
  research-pack-ingestion-guide.md
  deal-evidence-guide.md
  product-capability-map.md
  tender-market-analysis-guide.md
  sales-playbook-v0.4.md
  proposal-generation-guide.md
  poc-roi-guide.md
  customer-success-qbr-guide.md
  agent-operating-manual.md

五、数据模型要求

请创建清晰的数据结构。可以使用 TypeScript interface、JSON Schema 或项目当前技术栈中最合适的方式。

1. DealEvidence

字段至少包括：
- id
- projectName
- customerName
- customerSegment
- region
- dealDate
- amount
- amountSource
- amountConfidence
- productModules
- hardwareModules
- softwareModules
- serviceModules
- deliveryStatus
- logisticsStatus
- deliveryCycleDays
- salesOwner
- implementationOwner
- sourceFile
- sourceRow
- evidenceLevel
- notes
- dataQualityFlags

规则：
- 成交数据必须标记来源行
- 表中缺失字段不能臆造
- 如果存在金额合计与明细不一致，要生成 dataQualityFlags
- 当前表无成本，不能输出毛利

2. ProductCapability

字段至少包括：
- id
- capabilityName
- capabilityCategory
- description
- supportedScenarios
- relatedHardware
- relatedSoftware
- maturityLevel

maturityLevel 只能使用：
- proven_by_real_deal
- supported_by_product_material
- deliverable_need_presales_confirm
- integration_required
- planning_only
- unknown

必须把产品能力分为：
- 精准营养管理
- 数字化运营
- 智能结算
- 多账户支付与补贴
- 线上订餐
- 团体餐 / 会议餐 / 客餐
- 食安监管
- 明厨亮灶
- AI 视频巡检
- 后厨进销存
- 供应商与采购验收
- 留样 / 晨检 / 消毒 / 农残
- 经营报表与驾驶舱
- 系统集成
- IoT 与硬件设备

3. FoodSafetyCapability

字段至少包括：
- id
- dimension: people | goods | place
- riskPoint
- digitalControlMethod
- dataEvidence
- relatedDevice
- relatedReport
- regulatoryValue
- customerValue
- implementationComplexity

4. NutritionCapability

字段至少包括：
- id
- capabilityName
- nutritionLogic
- dataRequired
- userScenario
- businessScenario
- outputReport
- sourceBasis
- confidenceLevel

必须覆盖：
- 个人健康档案
- 体重目标管理
- 体脂秤 / 手环 / 体成分仪数据接入
- 单餐营养分析
- 日报 / 周报 / 阶段报告
- 吃动平衡模型
- AI 营养建议
- 智能排菜
- 菜品营养标签
- 营养看板
- 慢病 / 控油盐 / 控糖 / 减脂 / 增肌场景

5. TenderRecord

字段至少包括：
- id
- keyword
- projectName
- publishDate
- province
- city
- stage
- amount
- buyerName
- winnerName
- url
- summary
- customerSegment
- opportunityType
- relevanceScore
- noiseFlags
- competitorFlags

招投标数据处理规则：
- 需要去重
- 需要过滤明显不相关项目
- 金额异常项目必须标记 outlier
- 对标题中包含“智慧校园”“轨道交通”“智慧公安”等但与食堂无关的项目要标记 low_relevance
- 对金额低于 1 万元的云服务费、耗材类项目要单独归类为 light_service_or_accessory
- 不要把招投标数据等同于真实成交，只能作为市场线索和竞品分析依据

6. CustomerSegmentPlaybook

字段至少包括：
- segment
- typicalPainPoints
- decisionMakers
- budgetPath
- procurementMode
- entryStrategy
- recommendedPackages
- proofFromDeals
- proofFromTenderMarket
- keyRisks
- discoveryQuestions
- objectionHandling
- successMetrics

7. SolutionPackage

字段至少包括：
- packageName
- targetSegments
- corePainPoint
- productModules
- hardwareModules
- softwareModules
- serviceModules
- optionalModules
- estimatedPriceRange
- evidenceLevel
- deliveryComplexity
- requiredIntegrations
- pocScope
- acceptanceMetrics
- salesStory
- doNotPromise

六、必须内置的方案包

请基于真实成交数据和资料包，至少创建以下 10 个方案包：

1. 政务机关智慧营养餐厅基础包
适用：
- 政府机关
- 人大 / 政协 / 机关事务管理局
- 政务后勤
核心：
- 刷脸 / 刷卡结算
- 就餐权限
- 补贴
- 展示大屏
- 领导驾驶舱
- 食安台账
- 数据安全

2. 国企集团员工餐数字化升级包
适用：
- 央企
- 国企
- 大型集团
- 银行 / 电信 / 能源企业
核心：
- 员工餐补
- 多账户支付
- 线上订餐
- 对账报表
- 员工健康管理
- 营养看板
- 系统集成

3. 企业园区智慧餐厅效率提升包
适用：
- 制造业园区
- 科技园区
- 产业园区
核心：
- 高峰排队治理
- AI 识别 / RFID / 称重结算
- 多档口对账
- 菜品热度分析
- 满意度反馈
- 余量看板

4. 校园食安监管与营养成长包
适用：
- 中小学
- 幼儿园
- 高校
- 教育局
核心：
- 大宗食材采购验收
- 供应商资质
- 留样
- 晨检
- 陪餐
- 消毒
- 明厨亮灶
- 营养菜谱
- 学生反馈
- 监管报表

5. 高校多食堂运营包
适用：
- 高校后勤
- 多食堂 / 多档口场景
核心：
- 档口结算
- 校园一卡通集成
- 菜品评价
- 线上订餐
- 营养标签
- 供应商对账
- 学生互动平台

6. 医院营养餐与食安监管包
适用：
- 医院
- 养老机构
- 康养中心
核心：
- 患者餐
- 职工餐
- 营养标签
- 特殊膳食
- 食安台账
- 分区就餐
- 对账报表
- 明厨亮灶

7. 团餐公司多项目经营中台包
适用：
- 团餐公司
- 承包商
- 多项目运营方
核心：
- 多项目档案
- 总部经营看板
- 供应链协同
- 采购验收
- 库存成本
- 客户服务报告
- 标准化复制

8. 中央厨房 / 集配中心追溯包
适用：
- 中央厨房
- 集体配餐
- 配送中心
核心：
- 生产计划
- 食材批次
- 分拣配送
- 温控
- 留样
- 客户项目对账
- 追溯报表

9. 已有系统 AI 营养增强包
适用：
- 已有结算系统或一卡通系统的客户
核心：
- AI 运动营养师
- 菜品营养标签
- 单餐营养分析
- 周报 / 阶段报告
- 体重目标管理
- 可穿戴设备 / 体脂秤接入
- 年度软件服务费

10. 食安 AI 巡检与明厨亮灶升级包
适用：
- 已有摄像头或传统明厨亮灶客户
核心：
- 摄像头利旧
- AI 行为识别
- 未戴帽 / 未戴口罩 / 吸烟 / 玩手机 / 鼠患识别
- 风险预警
- 整改闭环
- 食安公示大屏
- 监管留痕

七、智能体定义要求

每个 Agent 文件必须是 Markdown，并包含：

- Agent 名称
- 身份定位
- 核心使命
- 适用场景
- 输入字段
- 输出字段
- 决策规则
- 质量标准
- 禁止事项
- 示例任务
- 与其他 Agent 的协作关系

必须注意：
- 这些 Agent 不是泛泛的角色介绍，而是系统中的可调用工作单元
- 每个 Agent 的输出都要能被后续 Agent 复用
- 所有 Agent 必须围绕成交、方案、POC、复购闭环，而不是单纯内容生产

八、CLI 或轻量 Web 功能要求

根据当前仓库技术栈选择最小可行实现。

如果已有前端框架，优先做轻量页面。
如果没有前端框架，优先实现 TypeScript / Node CLI。
不要引入重型依赖。
不要一开始接数据库，先用本地 JSON / Markdown。

请至少实现以下命令：

1. ingest-deals
作用：
- 读取真实成交项目表
- 生成 deal-evidence.json
- 生成 deal-summary.json
- 输出数据质量问题

示例输出：
- 成交项目数
- 收入记录数
- 合计金额
- 金额分布
- 客户分布
- 模块分布
- 数据缺失项
- 金额异常项
- 无成本口径提醒

2. ingest-research-pack
作用：
- 解压并读取智慧营养健康餐厅研究包
- 提取 PPTX 文本
- 尝试提取 PDF 文本
- 读取招投标 Excel
- 生成 source-index.json
- 生成 product-capabilities.json
- 生成 food-safety-capabilities.json
- 生成 nutrition-basis.json
- 生成 tender-market-summary.json
- 生成 competitor-profiles.json

要求：
- 对每个来源文件记录 source_status
- 对无法抽取文本的 PDF 标记 low_text_extract
- 不允许伪造 PDF 内容
- 招投标 Excel 必须去重、过滤噪声、打相关性分

3. market
作用：
- 基于招投标数据输出市场洞察
- 输出客户类型分布、地区分布、金额分布、竞品频次、项目关键词趋势
- 区分真实市场线索和低相关噪声

4. playbook
输入：
- 客户类型
- 食堂数量
- 日均就餐人数
- 当前系统情况
- 核心痛点
- 是否已有结算系统
- 是否有食安监管压力
- 是否重视营养健康
- 是否需要系统集成
- 预算阶段
- 招投标阶段

输出：
- 客户优先级评分
- 推荐切入点
- 推荐方案包
- 成交证据引用
- 招投标市场证据引用
- 推荐销售话术
- 拜访问题清单
- 竞品风险
- 不应承诺事项

5. proposal
输入：
- 客户档案
- 推荐方案包
- 产品能力
- 成交证据
- 招投标市场证据

输出：
- 项目建议书大纲
- 建设背景
- 现状痛点
- 建设目标
- 方案架构
- 模块清单
- 硬件清单
- 实施计划
- POC 计划
- 验收指标
- 风险清单
- 报价组成建议
- 不可承诺事项

6. roi
输入：
- POC 基线数据
- POC 结果数据
- 项目投入
- 人力成本假设
- 食材浪费假设
- 库存损耗假设
- 对账工时假设
- 排队时长数据
- 台账完整率数据

输出：
- 指标改善情况
- 可量化收益
- 投资回收期
- 不可货币化价值
- 证据等级
- 假设条件
- 数据缺失提醒

严禁：
- 编造毛利
- 编造确定节省比例
- 把未验证假设写成事实

7. success
输入：
- 已上线客户数据
- 模块使用情况
- 工单
- 投诉
- 续费时间
- 食堂扩展情况
- 组织关系变化

输出：
- 客户健康度评分
- 续费风险
- 增购机会
- 推荐 QBR 议程
- 案例沉淀建议
- 下一步行动

8. brief
输入：
- 客户名称或客户类型
- 拜访目的

输出：
- 销售拜访简报
- 客户可能痛点
- 推荐切入话题
- 推荐演示路径
- 3 个必须问的问题
- 3 个必须展示的能力
- 3 个必须规避的承诺

九、招投标数据处理要求

请基于 07_smart_canteen_tender_data_2023_2025.xls 建立市场库。

该表字段可能包括：
- 关键词
- 项目名称
- 信息发布时间
- 项目编号
- 发布省份
- 发布市级
- 发布区级
- 中标阶段
- 中标金额
- 招标单位名称
- 招标单位联系人
- 招标单位联系人电话
- 中标单位名称
- 官网查看地址
- 正文摘要

处理规则：

1. 先做基础统计：
- 总记录数
- 年份分布
- 省份分布
- 中标阶段分布
- 金额分布
- TOP 招标单位
- TOP 中标单位
- TOP 关键词

2. 再做相关性过滤：
高相关关键词：
- 智慧食堂
- 食堂
- 团餐
- 餐饮
- 营养
- 食安
- 食品安全
- 后厨
- 明厨亮灶
- 结算
- 称重
- 订餐
- 进销存
- 留样
- 采购验收
- 食材配送

低相关或需审查关键词：
- 智慧校园
- 智慧园区
- 智慧公安
- 轨道交通
- 大型土建
- 单纯打印机耗材
- 与食堂无关的智能化工程

3. 金额处理：
- 低于 1 万元：归为 light_service_or_accessory
- 1-10 万元：归为 small_service
- 10-50 万元：归为 standard_project
- 50-200 万元：归为 medium_project
- 200 万元以上：归为 large_project
- 1000 万元以上：必须检查是否与食堂真实相关，不可直接纳入智慧食堂机会池

4. 竞品识别：
从中标单位中识别竞品和生态伙伴，包括但不限于：
- 优信无限
- 雄伟科技
- 浩顺
- 满客宝
- 乐牛
- 戈子科技
- 蚁窝智能
- 浙江云澎
- 浙江校联
- 朴食科技
- 平安云厨
- 正元智慧
- 美团
- 移动 / 电信 / 联通系统集成方
- 区域硬件集成商

十、产品资料处理要求

请从产品手册和产品规划 PPT 中抽取能力，但必须标记证据来源。

重点抽取：

1. 产品定位
- 全场景数字孪生与价值重构
- 营养可量化
- 运营可透视
- 健康可管理
- 新一代团餐标杆

2. 业务闭环
- 餐前：智慧食谱 / 菜谱中心 / 健康目标
- 餐中：智能称重 / AI 识别 / RFID / 刷脸结算 / 个性化选餐建议
- 餐后：营养分析 / 日报 / 周报 / 阶段报告 / 满意度反馈
- 后厨：采购 / 验收 / 库存 / 留样 / 消毒 / 食安巡检
- 经营：成本 / 对账 / 菜品热度 / 余量 / 报表
- 监管：明厨亮灶 / AI 巡检 / 台账 / 风险预警 / 整改闭环

3. 核心差异化
- 运动营养专业背景
- AI 运动营养师
- 菜品营养标签
- 吃动平衡模型
- 可穿戴设备接入
- 食堂业务闭环与营养健康闭环融合
- 前厅 + 后厨 + 营养 + 食安 + 经营数据一体化

4. 当前风险
- 营养系统还不够主流
- 客户更关注结算效率、食安监管和系统集成
- 如果没有完整演示链路，营养能力容易被低估
- 必须提升系统集成能力
- 必须形成“刷卡/点餐/营养/食安/经营看板”的连贯演示路径

十一、必须输出的文档

1. docs/canteen-growth-v0.4.md

内容至少包括：
- v0.4 总体目标
- 与 v0.3 的差异
- 数据源说明
- 成交证据驱动逻辑
- 产品研究包抽取逻辑
- 招投标市场库处理逻辑
- 智能体组织架构
- CLI 使用方法
- 数据结构
- 方案包
- 验收标准
- 后续 v0.5 路线图

2. docs/product-capability-map.md

内容至少包括：
- 一平台三系统 N 硬件
- 产品能力矩阵
- 能力成熟度
- 成交验证情况
- 售前确认事项
- 不可承诺事项

3. docs/sales-playbook-v0.4.md

内容至少包括：
- 客户分层
- 各客群痛点
- 推荐切入话题
- 推荐方案包
- 推荐演示路径
- 拜访问题
- 异议处理
- 竞品应对

4. docs/proposal-generation-guide.md

内容至少包括：
- 项目建议书结构
- 方案书模板
- POC 方案模板
- 验收指标
- 报价组成建议
- 风险清单

5. docs/poc-roi-guide.md

内容至少包括：
- POC 数据采集口径
- 排队效率
- 结算效率
- 对账工时
- 食材浪费
- 库存损耗
- 台账完整率
- 食安风险闭环
- 营养健康使用率
- 满意度
- ROI 计算规则
- 假设与证据等级

十二、必须内置的样例

请至少内置 8 个样例客户，用于测试和演示：

1. 政府机关领导餐厅
- 关注结算效率、刷脸、展示大屏、数据安全、食安台账

2. 国企集团员工餐厅
- 关注员工补贴、线上订餐、多账户、健康福利、对账

3. 大型制造业园区
- 关注高峰排队、AI 识别、RFID、小碗菜、余量看板

4. 县域中小学食堂
- 关注大宗食材采购验收、留样、陪餐、晨检、明厨亮灶

5. 高校后勤多食堂
- 关注档口结算、学生反馈、校园一卡通、营养标签、供应商对账

6. 医院职工与患者食堂
- 关注营养餐、特殊膳食、分区管理、食安监管、财务对账

7. 团餐公司多项目运营
- 关注总部看板、供应链、库存、成本、客户报表、标准化复制

8. 已有结算系统客户
- 关注如何低成本叠加 AI 营养师和营养健康服务，形成年度服务收入

十三、测试要求

必须写基础测试，保证以下流程能跑通：

1. ingest-deals 能解析真实成交表或样例成交表
2. ingest-research-pack 能生成 source-index
3. playbook 能为 8 类样例客户生成推荐方案包
4. proposal 能生成项目建议书大纲
5. roi 能基于样例 POC 数据生成 ROI 分析
6. success 能基于样例上线客户生成健康度和增购建议
7. market 能基于招投标样例输出市场洞察
8. 所有输出不得出现“虚构真实客户”“虚构毛利”“未验证即承诺”的内容

十四、工程约束

1. 先读取仓库结构，再决定实现方式。
2. 如果已有 TypeScript / Node 项目，优先复用。
3. 如果没有项目结构，创建最小 Node CLI。
4. 不要引入重型依赖。
5. 不要一开始接数据库。
6. 不要一开始做全网爬虫。
7. 不要大改无关代码。
8. 本地 JSON / Markdown 优先。
9. 输出内容必须带 sourceId 或 evidenceLevel。
10. 真实成交数据、研究资料、招投标数据必须分层：
    - real_deal_evidence
    - product_material_evidence
    - tender_market_signal
    - assumption
    - unknown

十五、禁止事项

严禁：
- 把招投标线索当成我方成交案例
- 编造客户真实姓名或成交事实
- 编造成本、毛利、利润
- 把产品规划中的能力包装成已成熟交付
- 把营养模块单独作为万能卖点
- 只输出概念文档，不实现可运行命令
- 为了好看而忽略数据质量问题
- 推荐交付不了的能力
- 对 PDF 无法抽取的内容进行脑补
- 忽略金额异常、重复项目、低相关招投标噪声

十六、最终交付

完成后请输出：

1. 新增和修改了哪些文件
2. 如何运行 ingest-deals
3. 如何运行 ingest-research-pack
4. 如何运行 market
5. 如何运行 playbook
6. 如何运行 proposal
7. 如何运行 roi
8. 如何运行 success
9. 如何运行测试
10. 当前已完成能力
11. 当前未完成能力
12. 需要人工补充的数据
13. v0.5 建议

十七、v0.5 路线建议

请在文档中给出 v0.5 路线，但不要在 v0.4 中过度实现。

v0.5 可规划：
- 接入 CRM
- 接入企业微信 / 飞书
- 接入 BI 看板
- 接入 MySQL / PostgreSQL
- 接入 OSS 文件存储
- 接入自动招投标监控
- 接入方案书 Word / PPT 自动生成
- 接入客户成功续费提醒
- 接入多 Agent 协作编排
- 接入真实 POC 数据自动校准 ROI

十八、最终目标

这个系统最终要帮助公司实现：

- 缩短销售准备时间
- 提高拜访质量
- 提高方案书和标书响应效率
- 提高 POC 转正式合同概率
- 提高 30-70 万元级项目复制率
- 把营养健康能力从“展示卖点”变成“可成交、可续费、可增购”的产品能力
- 把食安监管、智能结算、后厨进销存、营养健康、系统集成打成一个完整方案
- 把历史成交经验沉淀成可复用的增长资产
- 最终形成“智慧营养健康餐厅行业增长操作系统”