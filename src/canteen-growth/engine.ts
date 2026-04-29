import { productModulesByPain } from "./data.ts";
import type { CustomerProfile, GrowthRecommendation, RoiAssumption } from "./types.ts";

const timelineScores: Record<string, number> = {
  "1个月内": 12,
  "1-3个月": 10,
  "3-6个月": 7,
  "6个月以上": 3,
  "未知": 0
};

const budgetScores: Record<string, number> = {
  "已批复": 14,
  "已立项": 12,
  "预算申请中": 8,
  "预算酝酿": 5,
  "无预算": -6,
  "未知": 0
};

const complianceScores: Record<string, number> = {
  "强": 14,
  "较强": 10,
  "一般": 4,
  "无": 0
};

export function buildRecommendation(profile: CustomerProfile): GrowthRecommendation {
  const scoreReasons: string[] = [];
  let score = 28;

  const scaleScore = profile.dailyDiners >= 30000 ? 18 : profile.dailyDiners >= 5000 ? 14 : profile.dailyDiners >= 1000 ? 8 : 4;
  score += scaleScore;
  scoreReasons.push(`日均就餐 ${profile.dailyDiners} 人，规模分贡献 ${scaleScore} 分。`);

  const canteenScore = profile.canteenCount >= 20 ? 12 : profile.canteenCount >= 5 ? 8 : profile.canteenCount >= 2 ? 5 : 2;
  score += canteenScore;
  scoreReasons.push(`食堂数量 ${profile.canteenCount} 个，复制/集团化潜力贡献 ${canteenScore} 分。`);

  const complianceScore = complianceScores[profile.compliancePressure] ?? 0;
  score += complianceScore;
  scoreReasons.push(`监管压力为${profile.compliancePressure}，合规紧迫性贡献 ${complianceScore} 分。`);

  const budgetScore = budgetScores[profile.budgetStage] ?? 0;
  score += budgetScore;
  scoreReasons.push(`预算阶段为${profile.budgetStage}，采购成熟度贡献 ${budgetScore} 分。`);

  const timelineScore = timelineScores[profile.timeline] ?? 0;
  score += timelineScore;
  scoreReasons.push(`预计上线周期为${profile.timeline}，时机贡献 ${timelineScore} 分。`);

  if (profile.hasTender) {
    score += 5;
    scoreReasons.push("涉及招投标，需要尽快形成方案书和评分项映射，额外贡献 5 分。");
  }

  if (profile.competitors.length > 0) {
    score -= 3;
    scoreReasons.push(`已有竞品/供应商：${profile.competitors.join("、")}，需做替换或集成策略，扣 3 分。`);
  }

  score += Math.min(profile.painPoints.length * 2, 10);
  scoreReasons.push(`已识别 ${profile.painPoints.length} 个痛点，问题密度贡献 ${Math.min(profile.painPoints.length * 2, 10)} 分。`);

  const priorityScore = Math.max(1, Math.min(100, score));
  const solutionModules = recommendModules(profile);
  const corePainJudgement = judgeCorePains(profile);

  return {
    priorityScore,
    scoreReasons,
    entryStrategy: buildEntryStrategy(profile, priorityScore),
    corePainJudgement,
    solutionModules,
    actionPlan30_60_90: buildActionPlan(profile),
    salesQuestions: buildSalesQuestions(profile),
    roiAssumptions: buildRoiAssumptions(profile),
    pocPlan: buildPocPlan(profile, solutionModules),
    proposalOutline: buildProposalOutline(profile, solutionModules),
    objectionHandling: buildObjectionHandling(profile),
    riskChecklist: buildRiskChecklist(profile),
    nextActions: buildNextActions(profile, priorityScore)
  };
}

function recommendModules(profile: CustomerProfile): string[] {
  const modules = new Set<string>();
  for (const pain of profile.painPoints) {
    for (const [keyword, candidates] of Object.entries(productModulesByPain)) {
      if (pain.includes(keyword)) {
        candidates.forEach((module) => modules.add(module));
      }
    }
  }

  if (profile.segment === "学校" || profile.segment === "高校后勤" || profile.segment === "监管单位") {
    ["食安监管驾驶舱", "索证索票", "留样管理", "风险预警与整改闭环"].forEach((module) => modules.add(module));
  }
  if (profile.segment === "企业园区") {
    ["线上订餐", "补贴规则引擎", "AI 视觉结算", "满意度反馈"].forEach((module) => modules.add(module));
  }
  if (profile.segment === "团餐公司" || profile.segment === "中央厨房") {
    ["多项目模板", "供应链协同", "中央厨房生产计划", "集团化运营看板"].forEach((module) => modules.add(module));
  }
  if (modules.size === 0) {
    ["线上订餐", "财务对账", "经营分析", "食安台账"].forEach((module) => modules.add(module));
  }
  return Array.from(modules);
}

function judgeCorePains(profile: CustomerProfile): string[] {
  const pains: string[] = [];
  if (profile.compliancePressure === "强" || profile.compliancePressure === "较强") {
    pains.push("合规与监管闭环是首要切入点，需要把政策要求转成检查表、台账和整改证据。");
  }
  if (profile.dailyDiners >= 5000) {
    pains.push("高峰就餐效率和结算体验会直接影响满意度，适合用排队时长、取餐吞吐和投诉率做 POC 指标。");
  }
  if (profile.canteenCount >= 5) {
    pains.push("多食堂/多项目带来标准化、成本核算和总部看板需求，单点功能应包装成集团化运营方案。");
  }
  if (profile.hasTender) {
    pains.push("采购路径依赖招投标材料，需要提前锁定评分项、验收指标和实施计划。");
  }
  if (pains.length === 0) {
    pains.push("当前机会更适合从单一高频痛点切入，先证明一个可量化改进，再扩展模块。");
  }
  return pains;
}

function buildEntryStrategy(profile: CustomerProfile, score: number): string[] {
  const strategy = [
    `以${profile.segment}场景为主线，把“${profile.painPoints.slice(0, 3).join("、") || "运营效率"}”包装成第一轮拜访主题。`,
    `拜访前准备当前系统清单、关键岗位流程图、采购路径和竞品替换/集成假设。`
  ];
  if (score >= 75) {
    strategy.push("按高优先级机会推进：7 天内完成高层价值沟通、POC 范围确认和方案书初稿。");
  } else if (score >= 55) {
    strategy.push("按培育型机会推进：先用诊断报告和 ROI 假设促成联合调研，再争取预算或试点。");
  } else {
    strategy.push("按低成本线索培育：用行业内容和问题清单持续触达，等待政策、预算或领导关注触发。");
  }
  return strategy;
}

function buildActionPlan(profile: CustomerProfile) {
  return {
    day30: [
      "完成客户现状访谈、食堂流程走查、数据字段清单和决策链地图。",
      "输出一页式痛点诊断、模块匹配表和 ROI 假设版本 0.1。",
      profile.hasTender ? "收集历史标书、评分办法和采购时间表，形成投标响应矩阵。" : "确认企业内部采购流程、预算负责人和试点审批路径。"
    ],
    day60: [
      "完成 POC 范围、设备/系统对接清单、验收指标和风险项确认。",
      "用真实样本数据校准排队、浪费、库存、对账或监管整改指标。",
      "组织业务、信息、财务和一线食堂人员共创会，减少上线阻力。"
    ],
    day90: [
      "交付 POC 复盘报告，明确达标项、未达标项和正式合同范围。",
      "输出正式方案书、实施里程碑、培训计划和验收标准。",
      "设计增购路线：从核心模块扩展到供应链、驾驶舱、集团化复制或客户成功运营。"
    ]
  };
}

function buildSalesQuestions(profile: CustomerProfile): string[] {
  return [
    `目前${profile.canteenCount} 个食堂分别由谁运营，数据是否能汇总到同一口径？`,
    "高峰时段最长排队多久，投诉主要集中在哪些窗口、菜品或支付环节？",
    "采购、验收、索证索票、留样和整改证据现在如何留痕，谁负责复核？",
    "财务对账、补贴核销、档口结算目前需要多少人天，出错后如何追溯？",
    "如果未来 3 个月只能解决一个问题，哪一个问题最影响领导、师生/员工或监管评价？",
    `采购路径是${profile.procurementMode}，预算、技术、业务和最终拍板人分别是谁？`,
    profile.competitors.length > 0 ? `现有 ${profile.competitors.join("、")} 哪些地方能用，哪些地方已经成为阻力？` : "是否已有潜在供应商进入，客户最在意的比较维度是什么？"
  ];
}

function buildRoiAssumptions(profile: CustomerProfile): RoiAssumption[] {
  const assumptions: RoiAssumption[] = [
    {
      dimension: "排队与取餐效率",
      currentMetric: "待业务确认：高峰排队时长、每分钟结算人数、投诉量。",
      improvementHypothesis: "通过线上订餐、AI 视觉结算或智能称重减少高峰拥堵。",
      valuePath: "节省员工/学生等待时间，降低投诉，提高翻台与窗口吞吐。",
      evidenceNeeded: "连续 5 个工作日高峰时段排队采样和交易流水。",
      confidence: profile.dailyDiners >= 5000 ? "中" : "低"
    },
    {
      dimension: "采购与库存损耗",
      currentMetric: "待业务确认：验收差异、库存周转、报损金额、临期食材比例。",
      improvementHypothesis: "通过采购验收、库存追溯和成本核算减少损耗与错漏。",
      valuePath: "降低食材浪费、减少人工核对、形成供应商绩效管理。",
      evidenceNeeded: "近 3 个月采购单、验收单、出入库和报损记录。",
      confidence: profile.painPoints.some((pain) => pain.includes("采购") || pain.includes("库存")) ? "中" : "低"
    },
    {
      dimension: "监管与食安风险",
      currentMetric: "待业务确认：检查频次、整改次数、台账缺失项、留样合规率。",
      improvementHypothesis: "通过明厨亮灶、台账电子化和整改闭环减少检查缺陷。",
      valuePath: "降低合规风险，提升监管响应速度，减少突发事件处置成本。",
      evidenceNeeded: "最近一次检查记录、整改通知、台账模板和现场流程。",
      confidence: profile.compliancePressure === "强" || profile.compliancePressure === "较强" ? "高" : "中"
    },
    {
      dimension: "财务对账效率",
      currentMetric: "待业务确认：对账周期、参与人数、差错率、补贴核销周期。",
      improvementHypothesis: "统一支付、补贴、档口结算和财务报表口径。",
      valuePath: "减少人工汇总和争议处理，提升月结准确性。",
      evidenceNeeded: "上月支付流水、档口结算表、补贴规则和财务核销表。",
      confidence: "中"
    }
  ];
  return assumptions;
}

function buildPocPlan(profile: CustomerProfile, modules: string[]) {
  return {
    duration: profile.timeline === "1个月内" ? "2 周快试点" : "2-4 周标准试点",
    scope: [
      `选择 1-${Math.min(profile.canteenCount, 3)} 个代表性食堂/项目作为试点。`,
      `优先验证 ${modules.slice(0, 4).join("、")}。`,
      "限定接口、设备、人员和数据范围，避免一次性覆盖全部系统。"
    ],
    requiredAssets: ["试点食堂基础资料", "现有系统接口或导出样表", "关键岗位联系人", "现场设备/网络条件清单"],
    dataToCollect: ["交易流水", "排队/取餐采样", "采购验收记录", "留样/晨检/消毒台账", "满意度反馈", "对账工时"],
    acceptanceMetrics: ["试点流程跑通率", "关键数据完整率", "高峰效率改善趋势", "台账缺失项减少", "一线人员可用性反馈", "正式合同范围确认"],
    conversionPath: ["POC 启动会确认基线", "第 1 周校准流程与数据", "第 2-4 周形成验收报告", "复盘会锁定正式合同模块、价格和实施里程碑"],
    risks: ["接口权限不足", "现场网络/设备条件不稳定", "一线人员配合不足", "验收指标未提前书面确认", "试点范围被临时扩大导致失焦"]
  };
}

function buildProposalOutline(profile: CustomerProfile, modules: string[]): string[] {
  return [
    "项目背景与建设必要性",
    `${profile.segment}食堂现状与核心问题诊断`,
    "建设目标：效率、食安、合规、成本、体验和经营分析",
    `总体方案架构：${modules.slice(0, 8).join("、")}`,
    "业务流程设计：订餐/结算/采购/食安/对账/驾驶舱",
    "数据模型、权限体系与安全边界",
    "实施计划、培训计划与运维机制",
    "POC 或试运行范围与验收指标",
    "风险控制、应急预案和持续优化机制",
    "项目报价范围、可选模块和后续扩展路线"
  ];
}

function buildObjectionHandling(profile: CustomerProfile): string[] {
  return [
    "已有系统：先做系统资产盘点，保留可用系统，通过接口或数据导入补齐监管、经营和跨食堂看板缺口。",
    "预算不足：把方案拆成合规底座、效率提升和经营分析三档，先用 POC 验证一个高价值指标再扩展。",
    "食堂人员不会用：把一线操作压缩到扫码、拍照、确认、异常上报等低学习成本动作，并安排班组长培训。",
    "监管不要求：不把监管当唯一理由，转向台账减负、投诉减少、成本核算和领导可视化。",
    "担心数据安全：明确数据范围、权限、日志、脱敏、部署方式和第三方接口边界。",
    "供应商不好对接：先用导出样表或轻接口跑 POC，正式项目再定义接口责任、字段字典和联调计划。"
  ];
}

function buildRiskChecklist(profile: CustomerProfile): string[] {
  return [
    "是否明确真实采购主体、预算归口和最终拍板人。",
    "是否存在必须兼容的旧系统、卡务系统、支付渠道或监管平台。",
    "是否拿到可验证的基线数据，避免 ROI 只停留在口头估算。",
    profile.hasTender ? "是否提前映射招标评分项、资质要求、案例要求和验收条款。" : "是否明确企业内部试点转采购的审批节点。",
    "是否识别一线食堂人员阻力，并把培训、简化流程和责任边界写入计划。"
  ];
}

function buildNextActions(profile: CustomerProfile, score: number): string[] {
  const actions = [
    "安排一次 45 分钟销售发现访谈，覆盖业务、信息化、财务和一线运营视角。",
    "收集 3 类样本数据：交易/就餐、采购库存、食安台账或整改记录。",
    "生成一页式客户诊断和模块匹配表，用于下次拜访对齐。"
  ];
  if (score >= 70) {
    actions.push("在 7 天内提交 POC 范围和项目建议书大纲，推动客户确认试点窗口。");
  } else {
    actions.push("先投放一篇行业痛点内容或案例模板，配合销售进行低成本培育。");
  }
  if (profile.hasTender) {
    actions.push("建立投标响应清单：评分项、证明材料、实施计划、验收指标、差异化亮点。");
  }
  return actions;
}
