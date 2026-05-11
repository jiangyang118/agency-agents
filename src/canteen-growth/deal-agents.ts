import type { CustomerProfile } from "./types.ts";
import { v04ExampleCustomers } from "./v04-data.ts";
import { recommendPlaybook } from "./v04-engine.ts";

type PriceTier = {
  name: string;
  range: string;
  modules: string[];
  dealPurpose: string;
  exitCriteria: string[];
};

type Objection = {
  objection: string;
  response: string;
  advanceQuestion: string;
};

type DealAgentResult = {
  agent: string;
  output: Record<string, unknown>;
};

export type DealBattlecard = {
  title: string;
  customerSnapshot: {
    segment: string;
    region: string;
    canteenCount: number;
    dailyDiners: number;
    currentSystems: string;
    decisionMakers: string[];
    procurementMode: string;
    budgetStage: string;
    timeline: string;
  };
  dealPriorityScore: number;
  confidence: "低" | "中" | "高";
  agents: {
    opportunityDetection: DealAgentResult;
    battlecard: DealAgentResult;
    pricingPackage: DealAgentResult;
    pocConversion: DealAgentResult;
    objectionAdvance: DealAgentResult;
  };
  onePageSummary: {
    customerPressure: string[];
    whyNow: string[];
    entryPoint: string;
    primaryPackage: string;
    nextMeetingGoal: string;
    mustBringMaterials: string[];
    closePlan: string[];
  };
  warnings: string[];
};

export function buildDealBattlecard(input: Partial<CustomerProfile> & {
  example?: string;
  existingSettlementSystem?: boolean;
  nutritionPriority?: boolean;
  integrationRequired?: boolean;
} = {}): DealBattlecard {
  const profile = normalizeDealProfile(input);
  const playbook = recommendPlaybook(profile);
  const scenario = classifyDealScenario(profile);
  const triggerEvents = buildTriggerEvents(profile, scenario);
  const customerPressure = buildCustomerPressure(profile, scenario);
  const pricingTiers = buildPricingTiers(profile, scenario);
  const primaryTier = choosePrimaryTier(profile, pricingTiers);
  const opportunityScore = calculateDealScore(profile, triggerEvents, playbook.customerPriorityScore);
  const confidence = opportunityScore >= 78 ? "高" : opportunityScore >= 58 ? "中" : "低";
  const entryPoint = buildEntryPoint(profile, scenario, primaryTier);
  const poc = buildPocConversion(profile, scenario, primaryTier);
  const objections = buildObjections(profile, scenario);

  return {
    title: `${profile.segment}成交作战卡`,
    customerSnapshot: {
      segment: profile.segment,
      region: profile.region,
      canteenCount: profile.canteenCount,
      dailyDiners: profile.dailyDiners,
      currentSystems: profile.currentSystems,
      decisionMakers: profile.decisionMakers,
      procurementMode: profile.procurementMode,
      budgetStage: profile.budgetStage,
      timeline: profile.timeline
    },
    dealPriorityScore: opportunityScore,
    confidence,
    agents: {
      opportunityDetection: {
        agent: "商机识别 Agent",
        output: {
          triggerEvents,
          whyNow: buildWhyNow(profile, scenario),
          disqualifiers: buildDisqualifiers(profile),
          evidenceLevel: "mixed_profile_and_local_playbook"
        }
      },
      battlecard: {
        agent: "成交作战卡 Agent",
        output: {
          customerPressure,
          entryPoint,
          decisionChain: buildDecisionChain(profile),
          nextMeetingGoal: buildNextMeetingGoal(profile, primaryTier),
          discoveryQuestions: buildDealQuestions(profile, scenario),
          mustBringMaterials: buildMaterials(profile, scenario)
        }
      },
      pricingPackage: {
        agent: "报价包 Agent",
        output: {
          recommendedTier: primaryTier.name,
          tiers: pricingTiers,
          quoteGuardrails: buildQuoteGuardrails(profile, scenario),
          evidenceNote: "金额为成交推进区间，不代表成本、毛利或最终报价。"
        }
      },
      pocConversion: {
        agent: "POC 转合同 Agent",
        output: poc
      },
      objectionAdvance: {
        agent: "异议推进 Agent",
        output: {
          likelyObjections: objections,
          redLines: ["不承诺未验证接口", "不编造 ROI", "不承诺医疗诊断", "不把试点做成无限范围免费交付"],
          advanceRule: "每次异议处理都必须换回一个客户动作：给数据、约决策人、确认预算、确认 POC 或确认招采路径。"
        }
      }
    },
    onePageSummary: {
      customerPressure,
      whyNow: buildWhyNow(profile, scenario),
      entryPoint,
      primaryPackage: `${primaryTier.name}：${primaryTier.range}`,
      nextMeetingGoal: buildNextMeetingGoal(profile, primaryTier),
      mustBringMaterials: buildMaterials(profile, scenario),
      closePlan: buildClosePlan(profile, primaryTier, poc)
    },
    warnings: [
      "所有金额均为成交包装区间，必须结合客户范围、硬件清单、接口和实施工作量复核。",
      "ROI 只能输出假设框架，不能把未采集的排队、对账、损耗、满意度数据写成确定收益。",
      "涉及医疗、营养干预和体质健康时，只承诺膳食管理、营养标签、报告和运营建议，不承诺医疗诊断。"
    ]
  };
}

export function renderDealBattlecardMarkdown(card: DealBattlecard): string {
  const opportunity = card.agents.opportunityDetection.output;
  const battlecard = card.agents.battlecard.output;
  const pricing = card.agents.pricingPackage.output as { tiers: PriceTier[]; recommendedTier: string; quoteGuardrails: string[]; evidenceNote: string };
  const poc = card.agents.pocConversion.output as { duration: string; scope: string[]; acceptanceMetrics: string[]; conversionPath: string[]; contractGate: string[] };
  const objection = card.agents.objectionAdvance.output as { likelyObjections: Objection[]; redLines: string[]; advanceRule: string };

  return [
    `# ${card.title}`,
    "",
    `成交优先级：${card.dealPriorityScore}/100（置信度：${card.confidence}）`,
    "",
    "## 客户快照",
    `- 客户类型：${card.customerSnapshot.segment}`,
    `- 地区：${card.customerSnapshot.region}`,
    `- 食堂数量：${card.customerSnapshot.canteenCount}`,
    `- 日均就餐人数：${card.customerSnapshot.dailyDiners}`,
    `- 当前系统：${card.customerSnapshot.currentSystems}`,
    `- 决策人：${card.customerSnapshot.decisionMakers.join("、") || "待确认"}`,
    `- 采购路径：${card.customerSnapshot.procurementMode}`,
    `- 预算阶段：${card.customerSnapshot.budgetStage}`,
    `- 上线周期：${card.customerSnapshot.timeline}`,
    "",
    "## 一页成交摘要",
    "### 客户当前压力",
    list(card.onePageSummary.customerPressure),
    "### 为什么现在推进",
    list(card.onePageSummary.whyNow),
    "### 推荐切入点",
    `- ${card.onePageSummary.entryPoint}`,
    "### 主推报价包",
    `- ${card.onePageSummary.primaryPackage}`,
    "### 下次会议目标",
    `- ${card.onePageSummary.nextMeetingGoal}`,
    "### 必带材料",
    list(card.onePageSummary.mustBringMaterials),
    "### 逼近成交动作",
    list(card.onePageSummary.closePlan),
    "",
    "## 1. 商机识别 Agent 输出",
    "### 成交触发点",
    list(opportunity.triggerEvents as string[]),
    "### 淘汰/降级信号",
    list(opportunity.disqualifiers as string[]),
    "",
    "## 2. 成交作战卡 Agent 输出",
    "### 决策链假设",
    list(battlecard.decisionChain as string[]),
    "### 必问问题",
    list(battlecard.discoveryQuestions as string[]),
    "",
    "## 3. 报价包 Agent 输出",
    `推荐档位：${pricing.recommendedTier}`,
    "",
    "| 档位 | 价格口径 | 模块 | 成交目的 | 出口条件 |",
    "| --- | --- | --- | --- | --- |",
    ...pricing.tiers.map((tier) => `| ${tier.name} | ${tier.range} | ${tier.modules.join("、")} | ${tier.dealPurpose} | ${tier.exitCriteria.join("；")} |`),
    "",
    "### 报价边界",
    list(pricing.quoteGuardrails),
    `- ${pricing.evidenceNote}`,
    "",
    "## 4. POC 转合同 Agent 输出",
    `周期：${poc.duration}`,
    "### 试点范围",
    list(poc.scope),
    "### 验收指标",
    list(poc.acceptanceMetrics),
    "### 转合同路径",
    list(poc.conversionPath),
    "### 合同闸口",
    list(poc.contractGate),
    "",
    "## 5. 异议推进 Agent 输出",
    "| 异议 | 回应 | 推进问题 |",
    "| --- | --- | --- |",
    ...objection.likelyObjections.map((item) => `| ${item.objection} | ${item.response} | ${item.advanceQuestion} |`),
    "",
    "### 红线",
    list(objection.redLines),
    `- 推进规则：${objection.advanceRule}`,
    "",
    "## 风险提醒",
    list(card.warnings)
  ].join("\n");
}

function normalizeDealProfile(input: Partial<CustomerProfile> & { example?: string }): CustomerProfile {
  const preset = input.example ? v04ExampleCustomers[input.example] : undefined;
  return {
    segment: input.segment ?? preset?.segment ?? "学校",
    canteenCount: Number(input.canteenCount ?? preset?.canteenCount ?? 1),
    dailyDiners: Number(input.dailyDiners ?? preset?.dailyDiners ?? 1000),
    currentSystems: input.currentSystems ?? preset?.currentSystems ?? "待确认",
    painPoints: input.painPoints ?? preset?.painPoints ?? [],
    region: input.region ?? preset?.region ?? "待确认",
    decisionMakers: input.decisionMakers ?? preset?.decisionMakers ?? [],
    procurementMode: input.procurementMode ?? preset?.procurementMode ?? "待确认",
    compliancePressure: input.compliancePressure ?? preset?.compliancePressure ?? "一般",
    budgetStage: input.budgetStage ?? preset?.budgetStage ?? "未知",
    competitors: input.competitors ?? preset?.competitors ?? [],
    timeline: input.timeline ?? preset?.timeline ?? "未知",
    hasTender: Boolean(input.hasTender ?? preset?.hasTender ?? false)
  };
}

function classifyDealScenario(profile: CustomerProfile): "school" | "enterprise" | "hospital" | "government" | "caterer" | "generic" {
  if (profile.segment.includes("学校") || profile.segment.includes("高校")) return "school";
  if (profile.segment.includes("医院")) return "hospital";
  if (profile.segment.includes("机关") || profile.segment.includes("监管")) return "government";
  if (profile.segment.includes("团餐") || profile.segment.includes("中央厨房")) return "caterer";
  if (profile.segment.includes("企业")) return "enterprise";
  return "generic";
}

function calculateDealScore(profile: CustomerProfile, triggerEvents: string[], playbookScore: number): number {
  const budgetScore = profile.budgetStage === "已批复" ? 18 : profile.budgetStage === "已立项" ? 15 : profile.budgetStage === "预算申请中" ? 10 : profile.budgetStage === "预算酝酿" ? 5 : profile.budgetStage === "无预算" ? -10 : 0;
  const timelineScore = profile.timeline === "1个月内" ? 14 : profile.timeline === "1-3个月" ? 12 : profile.timeline === "3-6个月" ? 7 : 0;
  const scaleScore = profile.dailyDiners >= 10000 || profile.canteenCount >= 10 ? 14 : profile.dailyDiners >= 3000 || profile.canteenCount >= 3 ? 9 : 4;
  const triggerScore = Math.min(triggerEvents.length * 5, 20);
  const tenderScore = profile.hasTender ? 8 : 0;
  const competitorPenalty = profile.competitors.length > 0 ? -4 : 0;
  return Math.max(1, Math.min(100, Math.round(playbookScore * 0.25 + 24 + budgetScore + timelineScore + scaleScore + triggerScore + tenderScore + competitorPenalty)));
}

function buildTriggerEvents(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>): string[] {
  const triggers = new Set<string>();
  if (profile.hasTender) triggers.add("已进入招采或准招采路径，需要尽快锁定评分项、验收指标和样板证据。");
  if (profile.budgetStage === "已立项" || profile.budgetStage === "已批复" || profile.budgetStage === "预算申请中") triggers.add(`预算阶段为${profile.budgetStage}，可以从方案确认推进到报价或 POC。`);
  if (profile.timeline === "1个月内" || profile.timeline === "1-3个月") triggers.add(`预计上线周期为${profile.timeline}，存在近期推进窗口。`);
  if (profile.compliancePressure === "强" || profile.compliancePressure === "较强") triggers.add("监管压力较高，食安、台账、留样、整改闭环可作为刚性切入点。");
  if (profile.dailyDiners >= 5000) triggers.add("日均就餐人数高，高峰排队、结算吞吐和满意度具备可量化试点价值。");
  if (profile.canteenCount >= 5) triggers.add("多食堂/多项目管理复杂，适合推统一看板、标准化复制和集团化管理。");
  if (scenario === "caterer") triggers.add("团餐多项目经营天然关注收入、成本、毛利、投诉、续约和客户报表。");
  return Array.from(triggers);
}

function buildWhyNow(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>): string[] {
  const reasons = buildTriggerEvents(profile, scenario).slice(0, 3);
  if (reasons.length === 0) {
    reasons.push("当前缺少强触发事件，建议先用诊断报告和案例内容培育，不急于报价。");
  }
  return reasons;
}

function buildCustomerPressure(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>): string[] {
  const painText = profile.painPoints.join("、") || "运营效率待确认";
  const common = [`已暴露痛点：${painText}。`];
  if (scenario === "school") return common.concat(["监管、陪餐、留样、采购验收、索证索票需要统一留痕。", "教育主管部门需要能看见多校风险和整改闭环。"]);
  if (scenario === "enterprise") return common.concat(["行政和财务同时承压：员工体验、补贴核销、对账效率和投诉闭环。", "已有系统不一定要替换，但需要补齐运营看板和效率改进。"]);
  if (scenario === "hospital") return common.concat(["医院食堂压力不只是点餐，而是患者餐、职工餐、营养标签、分区对账和食安责任。", "必须处理医疗边界和院内接口边界。"]);
  if (scenario === "government") return common.concat(["机关食堂更关注合规采购、数据安全、领导看板和审计留痕。", "成交材料必须能支撑政府采购或内部评审。"]);
  if (scenario === "caterer") return common.concat(["老板最关心哪些项目赚钱、哪些项目亏、哪些客户可能流失。", "总部需要统一供应链、库存、成本和项目履约状态。"]);
  return common.concat(["需要先找出一个能量化、能验收、能推动预算的最小切口。"]);
}

function buildPricingTiers(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>): PriceTier[] {
  if (scenario === "school") {
    return [
      tier("样板校试点包", "10-20 万", ["1 所样板校", "食安台账", "留样", "陪餐", "采购验收"], "用 30 天做出可参观、可验收样板。", ["样板校验收", "教委看板需求确认"]),
      tier("县域监管基础包", "50-100 万", ["多校接入", "教委监管看板", "食安预警", "整改闭环"], "把单校样板放大为县域统一监管。", ["学校清单确认", "招采路径确认", "预算归口确认"]),
      tier("四中心平台包", "100 万以上", ["食安监管中心", "经费监管中心", "营养健康中心", "数据接入中心"], "进入平台型项目和大集成。", ["评分项确认", "接口边界确认", "实施里程碑确认"])
    ];
  }
  if (scenario === "enterprise") {
    return [
      tier("效率试点包", "15-30 万", ["智慧结算", "排队数据", "菜品评价"], "先证明排队和满意度改进。", ["试点窗口确认", "高峰基线数据确认"]),
      tier("园区运营包", "50-80 万", ["补贴账户", "订餐", "结算", "财务对账", "运营看板"], "解决行政、财务和员工体验的共同问题。", ["补贴规则确认", "财务报表确认"]),
      tier("多食堂集团包", "100 万以上", ["多食堂看板", "成本分析", "满意度月报", "集团权限"], "面向多园区复制和集团管理。", ["集团组织权限确认", "二期复制范围确认"])
    ];
  }
  if (scenario === "hospital") {
    return [
      tier("医院对账包", "30-50 万", ["职工餐", "患者餐", "陪护餐", "分区结算", "报表"], "先解决院内食堂账清楚的问题。", ["分区规则确认", "对账样表确认"]),
      tier("营养餐增强包", "50-100 万", ["营养标签", "特殊膳食模板", "菜单管理", "食安台账"], "强化医院场景差异化，但不承诺医疗诊断。", ["营养科规则确认", "医学边界确认"]),
      tier("医院综合包", "100 万以上", ["食安", "结算", "营养", "对账", "驾驶舱"], "推动总务、营养、财务、信息协同立项。", ["院内接口确认", "联合验收指标确认"])
    ];
  }
  if (scenario === "caterer") {
    return [
      tier("项目经营看板包", "20-50 万", ["项目收入", "成本", "毛利口径待导入", "投诉", "履约状态"], "先让老板看清项目经营状态。", ["项目台账确认", "收入成本字段确认"]),
      tier("供应链协同包", "60-120 万", ["统一采购", "验收入库", "库存", "损耗", "供应商绩效"], "降低多项目供应链失控风险。", ["采购流程确认", "供应商字段确认"]),
      tier("中央厨房协同包", "120 万以上", ["中央菜单", "生产计划", "配送追踪", "门店反馈"], "支撑规模化复制和中央厨房调度。", ["中央厨房流程确认", "门店复制计划确认"])
    ];
  }
  return [
    tier("轻量试点包", "10-30 万", ["核心痛点模块", "基础报表", "试点实施"], "用最小范围证明价值。", ["试点范围确认"]),
    tier("标准运营包", "50-80 万", ["结算", "食安", "对账", "看板"], "形成可验收标准项目。", ["验收指标确认"]),
    tier("平台扩展包", "100 万以上", ["多食堂", "供应链", "驾驶舱", "集成"], "进入平台型建设。", ["预算和集成边界确认"])
  ];
}

function choosePrimaryTier(profile: CustomerProfile, tiers: PriceTier[]): PriceTier {
  if (profile.budgetStage === "已批复" || profile.budgetStage === "已立项") return tiers[1] ?? tiers[0];
  if (profile.canteenCount >= 10 || profile.dailyDiners >= 20000) return tiers[1] ?? tiers[0];
  return tiers[0];
}

function buildEntryPoint(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>, tier: PriceTier): string {
  if (scenario === "school") return `不要先讲全套智慧食堂，先讲“${tier.name}”：用留样、陪餐、采购验收和教委看板解决监管闭环。`;
  if (scenario === "enterprise") return `不要先替换旧系统，先讲“${tier.name}”：用排队效率、补贴对账和满意度证明价值。`;
  if (scenario === "hospital") return `不要泛讲营养健康，先讲“${tier.name}”：职工餐、患者餐、陪护餐分区结算和营养标签。`;
  if (scenario === "government") return `不要讲炫技功能，先讲“${tier.name}”：合规采购、数据安全、领导看板和审计留痕。`;
  if (scenario === "caterer") return `不要讲数字化口号，先讲“${tier.name}”：让老板看清项目经营、供应链和续约风险。`;
  return `先讲“${tier.name}”，把一个最痛问题做成可验收试点。`;
}

function buildPocConversion(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>, tier: PriceTier) {
  const duration = profile.timeline === "1个月内" ? "2 周快试点" : "2-4 周标准试点";
  return {
    duration,
    scope: tier.modules.map((module) => `围绕${module}验证一项可验收结果。`).slice(0, 5),
    acceptanceMetrics: buildAcceptanceMetrics(scenario),
    conversionPath: ["POC 启动会确认基线和试点范围", "第 1 周采集现状数据并跑通最小流程", "第 2-4 周输出试点复盘报告", "复盘会确认正式合同模块、金额区间和实施里程碑", "进入招采/合同/二期复制路径"],
    contractGate: ["客户提供基线数据", "客户确认决策人参加复盘会", "客户确认正式合同采购路径", "试点范围不得无限扩大"]
  };
}

function buildAcceptanceMetrics(scenario: ReturnType<typeof classifyDealScenario>): string[] {
  if (scenario === "school") return ["台账完整率", "留样记录完整率", "陪餐记录完整率", "采购验收留痕率", "整改闭环状态"];
  if (scenario === "enterprise") return ["高峰排队采样", "补贴对账准确率", "员工评价回收量", "交易稳定性", "财务报表可核对"];
  if (scenario === "hospital") return ["分区结算准确率", "营养标签覆盖率", "特殊膳食模板可用性", "对账报表可核对", "食安台账完整率"];
  if (scenario === "caterer") return ["项目台账覆盖率", "收入成本字段完整率", "库存/采购记录完整率", "客户报表生成", "风险项目识别"];
  return ["流程跑通率", "关键数据完整率", "用户可用性反馈", "验收材料完整率", "正式合同范围确认"];
}

function buildObjections(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>): Objection[] {
  const objections: Objection[] = [
    {
      objection: "我们已有系统",
      response: "不建议先替换系统，先盘点哪些能用，再补齐监管、经营看板、对账或营养能力缺口。",
      advanceQuestion: "能否提供现有系统的导出样表和最痛的 3 个未解决问题？"
    },
    {
      objection: "预算不足",
      response: "先拆成试点包、基础包、平台包，不用一次性上全套。",
      advanceQuestion: "如果只做一个 2-4 周试点，哪个指标改善最能推动预算？"
    },
    {
      objection: "担心食堂人员不会用",
      response: "试点只保留扫码、拍照、确认、异常上报等低学习成本动作，把复杂配置留给管理端。",
      advanceQuestion: "能否安排班组长参加试点共创，提前确认操作流程？"
    },
    {
      objection: "竞品更便宜",
      response: "先按验收指标比较，不只比较软件功能项；便宜但不能验收和复用，后续交付成本会更高。",
      advanceQuestion: "客户评审时最看重价格、验收、案例、接口还是交付周期？"
    }
  ];
  if (scenario === "hospital") {
    objections.push({
      objection: "营养能力会不会涉及医疗责任",
      response: "我们只做膳食管理、营养标签、供餐记录和运营建议，不承诺医疗诊断。",
      advanceQuestion: "院内希望营养科确认哪些膳食规则和边界声明？"
    });
  }
  if (profile.hasTender) {
    objections.push({
      objection: "还没到招标，不方便深入",
      response: "招标前更应该先确认评分项、验收指标和样板材料，避免后期被动响应。",
      advanceQuestion: "能否先做一次评分项和方案目录共创，不涉及正式报价？"
    });
  }
  return objections;
}

function buildDecisionChain(profile: CustomerProfile): string[] {
  return [
    `拍板者假设：${profile.decisionMakers[0] ?? "待确认"}。`,
    `业务负责人：${profile.decisionMakers.slice(1, 2).join("、") || "后勤/运营负责人待确认"}。`,
    `财务/预算负责人：${profile.decisionMakers.find((item) => item.includes("财务")) ?? "待确认"}。`,
    `信息/接口负责人：${profile.decisionMakers.find((item) => item.includes("信息")) ?? "待确认"}。`,
    `采购路径：${profile.procurementMode}，下一步必须确认预算归口和招采时间表。`
  ];
}

function buildDealQuestions(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>): string[] {
  const questions = [
    "如果未来 30 天只能解决一个问题，哪个问题最能推动领导点头？",
    "是否已有预算归口、采购路径和预计上会/招采时间？",
    "现有系统哪些必须保留，哪些已经成为阻力？",
    "能否提供一份最近的交易、对账、台账或采购验收样表？",
    "谁必须参加 POC 复盘会，才能推动正式合同？"
  ];
  if (scenario === "school") questions.unshift("当前陪餐、留样、索证索票、采购验收是谁检查，缺失项如何整改？");
  if (scenario === "enterprise") questions.unshift("午餐高峰最长排队多久，补贴对账每月需要几个人天？");
  if (scenario === "hospital") questions.unshift("职工餐、患者餐、陪护餐如何分区结算，营养科参与到什么程度？");
  if (scenario === "caterer") questions.unshift("哪些项目赚钱、哪些项目亏、哪些项目有续约风险，现在总部能否实时看到？");
  return questions;
}

function buildMaterials(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>): string[] {
  const materials = ["一页成交作战卡", "三档报价包", "2-4 周 POC 方案", "验收指标清单", "不可承诺边界清单"];
  if (scenario === "school") materials.push("县域学校食安监管样板材料", "四中心平台方案目录");
  if (scenario === "enterprise") materials.push("排队效率和补贴对账 ROI 假设表");
  if (scenario === "hospital") materials.push("营养标签和特殊膳食模板", "医疗边界声明");
  if (scenario === "caterer") materials.push("项目经营看板样例", "供应链协同路线图");
  if (profile.hasTender) materials.push("投标评分项映射表");
  return materials;
}

function buildNextMeetingGoal(profile: CustomerProfile, tier: PriceTier): string {
  return `让客户确认“${tier.name}”是否作为第一阶段范围，并换回 3 个承诺：基线数据、决策人复盘会、采购/预算路径。`;
}

function buildClosePlan(profile: CustomerProfile, tier: PriceTier, poc: ReturnType<typeof buildPocConversion>): string[] {
  return [
    `本周：确认${tier.name}范围和客户侧负责人。`,
    "3 个工作日内：拿到交易/台账/对账/采购任一类基线样表。",
    `${poc.duration}：跑通试点并形成复盘报告。`,
    "复盘会：锁定正式合同模块、报价区间、实施里程碑和招采/合同路径。"
  ];
}

function buildQuoteGuardrails(profile: CustomerProfile, scenario: ReturnType<typeof classifyDealScenario>): string[] {
  const guardrails = ["报价必须拆分软件、硬件、实施、接口、维保/服务。", "旧设备利旧必须现场确认，不默认承诺。", "接口对接必须明确责任方、字段、联调周期和失败替代方案。"];
  if (scenario === "hospital") guardrails.push("营养能力不按医疗诊断报价，只按膳食管理和营养运营能力报价。");
  if (profile.hasTender) guardrails.push("涉及招投标时，报价包需映射评分项和验收条款。");
  return guardrails;
}

function buildDisqualifiers(profile: CustomerProfile): string[] {
  const disqualifiers = ["没有预算归口且没有强触发事件：降级为内容培育。", "客户拒绝提供任何基线数据：不进入 ROI 承诺。", "客户要求无限接口或旧设备利旧但不接受现场确认：不进入固定报价。"];
  if (profile.budgetStage === "无预算") disqualifiers.unshift("当前明确无预算：只做低成本诊断和样板培育，不投入重售前。");
  return disqualifiers;
}

function tier(name: string, range: string, modules: string[], dealPurpose: string, exitCriteria: string[]): PriceTier {
  return { name, range, modules, dealPurpose, exitCriteria };
}

function list(items: string[]): string {
  return items.map((item) => `- ${item}`).join("\n");
}
