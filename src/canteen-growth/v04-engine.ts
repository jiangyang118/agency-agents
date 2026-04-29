import { mkdir, readFile, writeFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { dealEvidence, foodSafetyCapabilities, nutritionCapabilities, productCapabilities, solutionPackages, tenderRecords, v04ExampleCustomers } from "./v04-data.ts";
import type { CustomerProfile } from "./types.ts";
import type { DealEvidence, SolutionPackage, TenderRecord } from "./v04-types.ts";

const execFileAsync = promisify(execFile);

export const defaultResearchPackPath = "/Users/jack/code/099-github/notebooklm-mcp/output/chatgpt-intake/smart_nutrition_restaurant_chatgpt_research_pack_20260427.zip";

export async function ingestDeals(outputRoot = "data/canteen-growth/deals", sourceFile?: string) {
  await ensureDir(outputRoot);
  await ensureDir(join(outputRoot, "normalized"));
  await ensureDir(join(outputRoot, "raw"));

  const sourceStatus = sourceFile && existsSync(sourceFile) ? "source_file_present_import_fallback_sample" : "source_file_missing_using_v03_verified_sample";
  const records = dealEvidence;
  const summary = buildDealSummary(records, sourceStatus, sourceFile);

  await writeJson(join(outputRoot, "deal-evidence.json"), records);
  await writeJson(join(outputRoot, "deal-summary.json"), summary);
  await writeJson(join(outputRoot, "normalized", "deal-records.json"), records);
  await writeJson(join(outputRoot, "normalized", "deal-line-items.json"), buildLineItems(records));
  return summary;
}

export async function ingestResearchPack(outputRoot = "data/canteen-growth/research-pack", packPath = defaultResearchPackPath) {
  await ensureDir(outputRoot);
  const sourceIndex = await buildSourceIndex(packPath);
  const tenderSummary = buildTenderMarketSummary(tenderRecords);
  const competitorProfiles = buildCompetitorProfiles(tenderRecords);

  await writeJson(join(outputRoot, "source-index.json"), sourceIndex);
  await writeJson(join(outputRoot, "product-capabilities.json"), productCapabilities);
  await writeJson(join(outputRoot, "food-safety-capabilities.json"), foodSafetyCapabilities);
  await writeJson(join(outputRoot, "nutrition-basis.json"), nutritionCapabilities);
  await writeJson(join(outputRoot, "tender-market-summary.json"), tenderSummary);
  await writeJson(join(outputRoot, "competitor-profiles.json"), competitorProfiles);
  return { sourceIndex, tenderSummary, competitorProfiles };
}

export function buildDealSummary(records: DealEvidence[], sourceStatus = "sample", sourceFile?: string) {
  const totalAmount = records.reduce((sum, record) => sum + record.amount, 0);
  const byYear = groupSum(records, (record) => record.dealDate, (record) => record.amount);
  const bySegment = groupSum(records, (record) => record.customerSegment, (record) => record.amount);
  const deliveredCycles = records.map((record) => record.deliveryCycleDays).filter((days): days is number => typeof days === "number");
  const amountBands = {
    "under_100k": records.filter((record) => record.amount < 100000).length,
    "100k_300k": records.filter((record) => record.amount >= 100000 && record.amount < 300000).length,
    "300k_700k": records.filter((record) => record.amount >= 300000 && record.amount < 700000).length,
    "over_700k": records.filter((record) => record.amount >= 700000).length
  };
  return {
    sourceStatus,
    sourceFile: sourceFile ?? "not_provided",
    sourceNote: "当前成交表为无成本口径，不能用于毛利判断。",
    incomeRecordCount: 11,
    mergedProjectCount: records.length,
    totalAmount,
    expectedControlTotal: 2951450,
    amountMatchesControlTotal: totalAmount === 2951450,
    byYear,
    expected2025Amount: 2390070,
    expected2026Amount: 561380,
    bySegment,
    amountBands,
    averageDeliveryCycleDays: average(deliveredCycles),
    medianDeliveryCycleDays: median(deliveredCycles),
    dataQualityFlags: Array.from(new Set(records.flatMap((record) => record.dataQualityFlags))),
    warnings: [
      "no_cost_data: 文件名标注无成本，不能输出毛利。",
      "line_item_total_mismatch: 个别项目明细与总表金额存在差异，需合同复核。",
      "external_version_must_desensitize: 对外版不得暴露真实客户名称和金额。"
    ]
  };
}

export function recommendPlaybook(input: Partial<CustomerProfile> & { existingSettlementSystem?: boolean; nutritionPriority?: boolean; integrationRequired?: boolean }) {
  const profile = normalizeV04Profile(input);
  const packageScores = solutionPackages.map((pack) => {
    let score = 0;
    const reasons: string[] = [];
    const segmentText = `${profile.segment} ${profile.currentSystems} ${profile.painPoints.join(" ")}`;
    if (pack.targetSegments.some((segment) => segmentText.includes(segment))) {
      score += 35;
      reasons.push("客户类型与方案包目标客群匹配。");
    }
    if (profile.segment.includes("机关") && pack.packageName.includes("政务机关")) {
      score += 35;
      reasons.push("机关单位客户与政务机关方案包匹配。");
    }
    if (profile.segment.includes("学校") && pack.packageName.includes("校园")) {
      score += 35;
      reasons.push("学校/教育客户与校园食安方案包匹配。");
    }
    if (profile.segment.includes("高校") && pack.packageName.includes("高校")) {
      score += 35;
      reasons.push("高校后勤客户与高校多食堂方案包匹配。");
    }
    if (profile.segment.includes("医院") && pack.packageName.includes("医院")) {
      score += 35;
      reasons.push("医院客户与医院营养餐方案包匹配。");
    }
    if (profile.segment.includes("团餐") && pack.packageName.includes("团餐公司")) {
      score += 35;
      reasons.push("团餐公司客户与多项目经营中台包匹配。");
    }
    for (const pain of profile.painPoints) {
      if (`${pack.corePainPoint} ${pack.productModules.join(" ")} ${pack.softwareModules.join(" ")}`.includes(pain.replace(/\s/g, "")) || pack.corePainPoint.includes(pain)) {
        score += 8;
      }
    }
    const explicitNutritionEnhancement = `${profile.currentSystems} ${profile.painPoints.join(" ")}`.includes("AI营养") || `${profile.currentSystems} ${profile.painPoints.join(" ")}`.includes("营养健康服务") || `${profile.currentSystems} ${profile.painPoints.join(" ")}`.includes("低成本叠加");
    if (input.existingSettlementSystem && explicitNutritionEnhancement && pack.packageName.includes("已有系统")) {
      score += 30;
      reasons.push("客户已有结算系统，适合低成本叠加 AI 营养增强。");
    }
    if (input.nutritionPriority && `${pack.packageName}${pack.productModules.join("")}${pack.softwareModules.join("")}`.includes("营养")) {
      score += 10;
      reasons.push("客户重视营养健康，营养能力可作为增值点。");
    }
    if (input.integrationRequired && pack.requiredIntegrations.length > 0) {
      score += 5;
      reasons.push("客户需要系统集成，方案包含集成边界。");
    }
    if (profile.compliancePressure === "强" && `${pack.packageName}${pack.corePainPoint}`.includes("食安")) {
      score += 18;
      reasons.push("监管压力强，食安监管方案优先。");
    }
    if (profile.dailyDiners >= 5000 && `${pack.packageName}${pack.corePainPoint}`.includes("效率")) {
      score += 10;
      reasons.push("高人流客户需要高峰效率治理。");
    }
    return { pack, score, reasons };
  }).sort((a, b) => b.score - a.score);

  const recommended = packageScores.slice(0, 3);
  const dealProof = recommended.flatMap(({ pack }) => pack.evidenceDealIds).map((id) => dealEvidence.find((deal) => deal.id === id)).filter(Boolean) as DealEvidence[];
  const tenderProof = matchTenderSignals(profile, recommended[0]?.pack);

  return {
    customerPriorityScore: calculatePriority(profile, recommended[0]?.score ?? 0),
    entryStrategy: buildEntryStrategy(profile, recommended[0]?.pack),
    recommendedPackages: recommended.map(({ pack, score, reasons }) => ({
      packageName: pack.packageName,
      score,
      reasons,
      estimatedPriceRange: pack.estimatedPriceRange,
      evidenceLevel: pack.evidenceLevel,
      evidenceDealIds: pack.evidenceDealIds
    })),
    dealEvidenceReferences: dealProof.map(desensitizeDeal),
    tenderMarketEvidenceReferences: tenderProof,
    salesTalkTrack: buildTalkTrack(profile, recommended[0]?.pack),
    discoveryQuestions: buildV04Questions(profile),
    competitorRisks: buildCompetitorRisks(profile, tenderProof),
    doNotPromise: Array.from(new Set(recommended.flatMap(({ pack }) => pack.doNotPromise).concat(["不编造毛利", "不把招投标线索当成我方成交案例", "不把未验证能力包装成成熟交付"]))),
    sourceId: "playbook-v0.4-local",
    evidenceLevel: "mixed_real_deal_product_material_tender_signal"
  };
}

export function generateProposal(input: Partial<CustomerProfile> & { packageName?: string; external?: boolean }) {
  const playbook = recommendPlaybook(input);
  const selected = solutionPackages.find((pack) => pack.packageName === input.packageName) ?? solutionPackages.find((pack) => pack.packageName === playbook.recommendedPackages[0]?.packageName) ?? solutionPackages[0];
  return {
    title: `${input.segment ?? "客户"}${selected.packageName}项目建议书大纲`,
    visibility: input.external ? "external_desensitized" : "internal",
    constructionBackground: [
      "食堂信息化项目已从单点结算升级为前厅结算、后厨进销存、食安监管、营养健康和经营看板一体化。",
      "v0.4 坚持成交证据驱动，真实成交数据可用于内部方案校准；对外材料需脱敏。"
    ],
    currentPainPoints: input.painPoints ?? [],
    objectives: ["提升结算效率", "完善食安监管证据链", "打通营养健康与经营数据", "形成可验收、可复制的项目交付路径"],
    architecture: ["一平台：统一数据中心 / 数据中台", "三系统：营养结算系统、智能进销存系统、食安监管系统", "N 硬件：按客户场景选配结算、食安、展示、IoT 和网络设备"],
    modules: {
      productModules: selected.productModules,
      hardwareModules: selected.hardwareModules,
      softwareModules: selected.softwareModules,
      serviceModules: selected.serviceModules,
      optionalModules: selected.optionalModules
    },
    implementationPlan: ["第 1 周：现状调研、接口确认、试点范围和验收指标书面化", "第 2-4 周：试点部署、数据采集、培训和问题修正", "第 5-8 周：正式上线、验收、复盘和增购路径确认"],
    pocPlan: selected.pocScope,
    acceptanceMetrics: selected.acceptanceMetrics,
    pricingComposition: ["软件模块", "智能硬件", "食安/IoT 设备", "系统集成", "实施培训", "年度服务/维保"],
    riskChecklist: ["接口权限不足", "现场网络/设备条件不稳定", "一线人员配合不足", "验收指标未书面确认", "对外材料未脱敏"],
    doNotPromise: selected.doNotPromise,
    evidenceReferences: playbook.dealEvidenceReferences,
    tenderSignals: playbook.tenderMarketEvidenceReferences,
    sourceId: "proposal-v0.4-local",
    evidenceLevel: selected.evidenceLevel
  };
}

export function analyzeMarket(records: TenderRecord[] = tenderRecords) {
  const highRelevance = records.filter((record) => record.relevanceScore >= 70);
  return {
    totalRecords: records.length,
    highRelevanceRecords: highRelevance.length,
    lowRelevanceRecords: records.length - highRelevance.length,
    byProvince: countBy(records, (record) => record.province),
    byStage: countBy(records, (record) => record.stage),
    byOpportunityType: countBy(records, (record) => record.opportunityType),
    topBuyers: topCounts(records.map((record) => record.buyerName)),
    topWinners: topCounts(records.map((record) => record.winnerName).filter(Boolean)),
    topKeywords: topCounts(records.map((record) => record.keyword)),
    competitorFrequency: buildCompetitorProfiles(records),
    noiseSummary: countBy(records.flatMap((record) => record.noiseFlags), (flag) => flag),
    warning: "招投标数据只能作为市场线索和竞品分析依据，不等同于我方真实成交。"
  };
}

export function analyzeRoi(input: Record<string, number | string | undefined> = {}) {
  const baselineQueue = num(input.baselineQueueMinutes, 18);
  const resultQueue = num(input.resultQueueMinutes, 12);
  const dinerCount = num(input.dailyDiners, 3000);
  const laborCostPerHour = num(input.laborCostPerHour, 45);
  const investment = num(input.investment, 300000);
  const reconciliationHoursBefore = num(input.reconciliationHoursBefore, 40);
  const reconciliationHoursAfter = num(input.reconciliationHoursAfter, 18);
  const monetizedBenefit = Math.max(0, (reconciliationHoursBefore - reconciliationHoursAfter) * laborCostPerHour * 12);
  return {
    improvements: {
      queueMinutesReduced: baselineQueue - resultQueue,
      reconciliationHoursReducedMonthly: reconciliationHoursBefore - reconciliationHoursAfter
    },
    quantifiableBenefit: {
      annualLaborSavingEstimate: monetizedBenefit,
      note: "仅基于输入的人力成本和对账工时假设计算，不包含毛利。"
    },
    paybackPeriodMonths: monetizedBenefit > 0 ? round(investment / (monetizedBenefit / 12), 1) : null,
    nonMonetizedValue: ["食安台账完整率提升", "投诉减少", "监管响应速度提升", "营养健康服务差异化"],
    evidenceLevel: "assumption",
    assumptions: {
      dailyDiners: dinerCount,
      laborCostPerHour,
      investment,
      noGrossMarginCalculated: true
    },
    missingDataReminders: ["食材浪费率", "库存损耗", "台账完整率", "满意度", "POC 前后交易流水"],
    warnings: ["不编造毛利", "不编造确定节省比例", "未验证假设不能写成事实"]
  };
}

export function analyzeSuccess(input: Record<string, string | number | undefined> = {}) {
  const usageRate = num(input.usageRate, 0.62);
  const openIssues = num(input.openIssues, 5);
  const monthsToRenewal = num(input.monthsToRenewal, 4);
  let healthScore = Math.round(usageRate * 70 + Math.max(0, 20 - openIssues * 2) + (monthsToRenewal <= 3 ? 0 : 10));
  healthScore = Math.max(1, Math.min(100, healthScore));
  return {
    healthScore,
    renewalRisks: [
      ...(usageRate < 0.5 ? ["模块使用率偏低，需要培训和场景复盘。"] : []),
      ...(openIssues > 3 ? ["未关闭工单较多，续费前需集中清理。"] : []),
      ...(monthsToRenewal <= 3 ? ["续费窗口临近，需要本月完成 QBR。"] : [])
    ],
    upsellOpportunities: ["年度云服务/维保包", "AI 营养增强包", "食安 AI 巡检升级", "多食堂复制"],
    qbrAgenda: ["上线目标回顾", "使用数据与问题复盘", "食安/结算/营养价值展示", "续费风险确认", "增购路线和下一季度计划"],
    caseStudySuggestion: "若客户允许，对外版只使用脱敏表述和区间化成果。",
    nextActions: ["约 QBR", "补齐使用数据", "输出客户价值报告", "确认续费和增购决策链"],
    evidenceLevel: "assumption"
  };
}

export function generateBrief(input: Partial<CustomerProfile> & { visitPurpose?: string }) {
  const playbook = recommendPlaybook(input);
  return {
    title: `${input.segment ?? "客户"}拜访简报`,
    visitPurpose: input.visitPurpose ?? "销售发现与方案共创",
    likelyPainPoints: input.painPoints ?? playbook.discoveryQuestions.slice(0, 3),
    recommendedEntryTopics: playbook.entryStrategy,
    demoPath: ["前厅结算", "营养标签/报告", "后厨进销存", "食安监管", "领导/经营驾驶舱"],
    mustAsk: playbook.discoveryQuestions.slice(0, 3),
    mustShow: ["一平台三系统 N 硬件架构", playbook.recommendedPackages[0]?.packageName ?? "推荐方案包", "POC 验收指标"],
    mustAvoid: playbook.doNotPromise.slice(0, 3),
    evidenceLevel: playbook.evidenceLevel
  };
}

function normalizeV04Profile(input: Partial<CustomerProfile>): CustomerProfile {
  const preset = typeof input.segment === "string" ? Object.values(v04ExampleCustomers).find((customer) => customer.segment === input.segment) : undefined;
  return {
    segment: input.segment ?? preset?.segment ?? "机关单位",
    canteenCount: Number(input.canteenCount ?? preset?.canteenCount ?? 1),
    dailyDiners: Number(input.dailyDiners ?? preset?.dailyDiners ?? 800),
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

async function buildSourceIndex(packPath: string) {
  if (!existsSync(packPath)) {
    return [{
      sourceId: "research-pack-missing",
      path: packPath,
      sourceType: "zip",
      source_status: "missing",
      extractionNotes: "指定研究包不存在；已生成内置产品/食安/营养/招投标样例库。"
    }];
  }
  try {
    const { stdout } = await execFileAsync("unzip", ["-l", packPath], { maxBuffer: 1024 * 1024 * 8 });
    return stdout.split("\n")
      .map((line) => line.trim())
      .filter((line) => /smart_nutrition_restaurant_chatgpt_research_pack_20260427\/.+\.(md|tsv|pptx|pdf|xls)$/i.test(line))
      .map((line, index) => {
        const parts = line.split(/\s+/);
        const path = parts.slice(3).join(" ");
        const sourceType = path.split(".").pop()?.toLowerCase() ?? "unknown";
        return {
          sourceId: `research-source-${index + 1}`,
          path,
          sourceType,
          source_status: sourceType === "pdf" ? "indexed_low_text_extract_pending" : "indexed",
          extractionNotes: sourceType === "xls" ? "扩展名为 xls，后续导入需按真实文件格式探测。" : "v0.4 MVP 先建立 source index 和结构化样例库。"
        };
      });
  } catch (error) {
    return [{
      sourceId: "research-pack-index-failed",
      path: packPath,
      sourceType: "zip",
      source_status: "index_failed",
      extractionNotes: error instanceof Error ? error.message : String(error)
    }];
  }
}

function buildTenderMarketSummary(records: TenderRecord[]) {
  return {
    records,
    analysis: analyzeMarket(records),
    processingRules: {
      highRelevanceKeywords: ["智慧食堂", "食堂", "团餐", "餐饮", "营养", "食安", "食品安全", "后厨", "明厨亮灶", "结算", "称重", "订餐", "进销存", "留样", "采购验收", "食材配送"],
      lowRelevanceKeywords: ["智慧校园", "智慧园区", "智慧公安", "轨道交通", "大型土建", "单纯打印机耗材"],
      amountBands: ["light_service_or_accessory", "small_service", "standard_project", "medium_project", "large_project"]
    }
  };
}

function buildCompetitorProfiles(records: TenderRecord[]) {
  return topCounts(records.flatMap((record) => record.competitorFlags)).map((item) => ({
    name: item.value,
    frequency: item.count,
    source: "tender_market_signal",
    note: "来自招投标样例/市场库，仅代表市场线索，不代表我方成交或输赢。"
  }));
}

function buildLineItems(records: DealEvidence[]) {
  return records.flatMap((record) => [
    ...record.hardwareModules.map((name, index) => ({ dealId: record.id, itemName: name, moduleTag: "hardware", maturityStatus: "proven_by_real_deal", sourceRow: `${record.sourceRow}:hardware:${index + 1}` })),
    ...record.softwareModules.map((name, index) => ({ dealId: record.id, itemName: name, moduleTag: "software", maturityStatus: "proven_by_real_deal", sourceRow: `${record.sourceRow}:software:${index + 1}` })),
    ...record.serviceModules.map((name, index) => ({ dealId: record.id, itemName: name, moduleTag: "service", maturityStatus: "project_service", sourceRow: `${record.sourceRow}:service:${index + 1}` }))
  ]);
}

function calculatePriority(profile: CustomerProfile, packageScore: number) {
  let score = Math.min(55, packageScore);
  score += profile.dailyDiners >= 5000 ? 15 : profile.dailyDiners >= 1000 ? 8 : 4;
  score += profile.canteenCount >= 10 ? 12 : profile.canteenCount >= 3 ? 8 : 4;
  score += profile.compliancePressure === "强" ? 12 : profile.compliancePressure === "较强" ? 8 : 3;
  score += profile.budgetStage === "已立项" || profile.budgetStage === "已批复" ? 10 : profile.budgetStage === "预算申请中" ? 7 : 2;
  return Math.max(1, Math.min(100, Math.round(score)));
}

function buildEntryStrategy(profile: CustomerProfile, pack?: SolutionPackage) {
  return [
    `以${profile.segment}的${profile.painPoints.slice(0, 3).join("、") || "核心运营问题"}切入。`,
    "先谈结算效率、食安监管和系统集成，再把营养健康作为差异化和增值点。",
    pack ? `推荐用“${pack.packageName}”作为第一版方案框架。` : "先补齐客户画像，再匹配方案包。"
  ];
}

function buildTalkTrack(profile: CustomerProfile, pack?: SolutionPackage) {
  if (!pack) return [];
  return [
    `我们不把营养单独拿出来卖，而是把${pack.productModules.join("、")}打成闭环。`,
    pack.salesStory,
    "下一步建议用 2-4 周 POC 验证一个高价值场景，并提前确认验收指标。"
  ];
}

function buildV04Questions(profile: CustomerProfile) {
  return [
    "现有结算、食安、进销存和营养数据分别在哪些系统里？",
    "如果只能先验证一个场景，是高峰结算、食安台账、采购验收、对账，还是营养健康服务？",
    "是否已有一卡通/支付/HR/门禁/视频平台需要对接？接口责任方是谁？",
    "招投标或内部采购评分最看重哪些能力：案例、资质、硬件、AI、食安、营养还是交付周期？",
    `当前${profile.canteenCount}个食堂是否具备复制推广条件？`,
    "POC 成功后由谁拍板正式合同，预算从哪个科目出？"
  ];
}

function buildCompetitorRisks(profile: CustomerProfile, tenderSignals: unknown[]) {
  return [
    ...(profile.competitors ?? []).map((name) => `客户已提到 ${name}，需确认保留、替换或集成策略。`),
    ...(tenderSignals.length > 0 ? ["招投标市场存在本地集成商/专业智慧食堂厂商竞争，需用成交证据和营养差异化应对。"] : [])
  ];
}

function matchTenderSignals(profile: CustomerProfile, pack?: SolutionPackage) {
  const text = `${profile.segment} ${profile.painPoints.join(" ")} ${pack?.packageName ?? ""}`;
  return tenderRecords
    .filter((record) => record.relevanceScore >= 50 && (`${record.customerSegment} ${record.summary} ${record.projectName}`.includes(profile.segment) || text.includes(record.customerSegment.split("/")[0]) || record.competitorFlags.length > 0))
    .slice(0, 3)
    .map((record) => ({
      id: record.id,
      projectName: record.projectName,
      customerSegment: record.customerSegment,
      amount: record.amount,
      opportunityType: record.opportunityType,
      relevanceScore: record.relevanceScore,
      competitorFlags: record.competitorFlags,
      evidenceLevel: "tender_market_signal",
      warning: "市场线索，不是我方成交案例。"
    }));
}

function desensitizeDeal(deal: DealEvidence) {
  return {
    id: deal.id,
    customerSegment: deal.customerSegment,
    region: deal.region,
    amountBand: amountBand(deal.amount),
    deliveryCycleDays: deal.deliveryCycleDays,
    modules: deal.productModules,
    evidenceLevel: "real_deal_evidence",
    internalCustomerName: deal.customerName,
    externalLabel: desensitizedLabel(deal.customerSegment),
    dataQualityFlags: deal.dataQualityFlags
  };
}

function desensitizedLabel(segment: string) {
  if (segment.includes("政务")) return "某政务机关食堂项目";
  if (segment.includes("国企")) return "某国企集团员工餐项目";
  if (segment.includes("校园")) return "某多校食安项目";
  if (segment.includes("园区")) return "某智慧园区餐厅项目";
  return "某已成交食堂信息化项目";
}

function amountBand(amount: number) {
  if (amount < 100000) return "10 万以下";
  if (amount < 300000) return "10-30 万";
  if (amount < 700000) return "30-70 万";
  return "70 万以上";
}

function groupSum<T>(items: T[], keyFn: (item: T) => string, valueFn: (item: T) => number) {
  const result: Record<string, number> = {};
  for (const item of items) {
    const key = keyFn(item);
    result[key] = (result[key] ?? 0) + valueFn(item);
  }
  return result;
}

function countBy<T>(items: T[], keyFn: (item: T) => string) {
  const result: Record<string, number> = {};
  for (const item of items) {
    const key = keyFn(item);
    result[key] = (result[key] ?? 0) + 1;
  }
  return result;
}

function topCounts(values: string[]) {
  return Object.entries(countBy(values.filter(Boolean), (value) => value))
    .map(([value, count]) => ({ value, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 10);
}

function average(values: number[]) {
  if (values.length === 0) return null;
  return round(values.reduce((sum, value) => sum + value, 0) / values.length, 1);
}

function median(values: number[]) {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : round((sorted[mid - 1] + sorted[mid]) / 2, 1);
}

function round(value: number, digits = 0) {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

function num(value: unknown, fallback: number) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

async function ensureDir(path: string) {
  await mkdir(path, { recursive: true });
}

async function writeJson(path: string, data: unknown) {
  await mkdir(dirname(path), { recursive: true });
  await writeFile(path, `${JSON.stringify(data, null, 2)}\n`, "utf8");
}

export async function readJsonFile(path: string) {
  return JSON.parse(await readFile(path, "utf8"));
}
