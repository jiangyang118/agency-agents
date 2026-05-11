import { readFile } from "node:fs/promises";
import { createInterface } from "node:readline/promises";
import { stdin as input, stdout as output } from "node:process";
import { scenarioProfiles } from "./data.ts";
import { buildDealBattlecard, renderDealBattlecardMarkdown } from "./deal-agents.ts";
import { buildRecommendation } from "./engine.ts";
import type { BudgetStage, CompliancePressure, CustomerProfile, Timeline } from "./types.ts";
import { analyzeMarket, analyzeRoi, analyzeSuccess, defaultResearchPackPath, generateBrief, generateProposal, ingestDeals, ingestResearchPack, recommendPlaybook } from "./v04-engine.ts";
import { v04ExampleCustomers } from "./v04-data.ts";

type CliOptions = {
  scenario?: string;
  inputPath?: string;
  json: boolean;
  interactive: boolean;
  listScenarios: boolean;
  help: boolean;
};

export async function runCli(args: string[]): Promise<void> {
  if (isV04Command(args[0])) {
    await runV04Command(args);
    return;
  }
  const options = parseArgs(args);
  if (options.help) {
    printHelp();
    return;
  }
  if (options.listScenarios) {
    console.log(Object.keys(scenarioProfiles).join("\n"));
    return;
  }

  const profile = await resolveProfile(options);
  const recommendation = buildRecommendation(profile);
  if (options.json) {
    console.log(JSON.stringify({ profile, recommendation }, null, 2));
  } else {
    console.log(renderMarkdown(profile, recommendation));
  }
}

async function runV04Command(args: string[]): Promise<void> {
  const [command, ...rest] = args;
  const options = parseKeyValueArgs(rest);
  const json = options.json !== false;
  let payload: unknown;

  if (command === "ingest-deals") {
    payload = await ingestDeals(String(options.output ?? "data/canteen-growth/deals"), options.file ? String(options.file) : undefined);
  } else if (command === "ingest-research-pack") {
    payload = await ingestResearchPack(String(options.output ?? "data/canteen-growth/research-pack"), String(options.pack ?? defaultResearchPackPath));
  } else if (command === "market") {
    payload = analyzeMarket();
  } else if (command === "playbook") {
    payload = recommendPlaybook(resolveV04Profile(options));
  } else if (command === "proposal") {
    payload = generateProposal(resolveV04Profile(options));
  } else if (command === "roi") {
    payload = analyzeRoi(options);
  } else if (command === "success") {
    payload = analyzeSuccess(options);
  } else if (command === "brief") {
    payload = generateBrief(resolveV04Profile(options));
  } else if (command === "deal") {
    payload = buildDealBattlecard(resolveV04Profile(options));
  } else {
    throw new Error(`未知 v0.4 命令：${command}`);
  }

  if (json) {
    console.log(JSON.stringify(payload, null, 2));
  } else {
    console.log(renderV04Markdown(command, payload));
  }
}

function isV04Command(command?: string): boolean {
  return Boolean(command && ["ingest-deals", "ingest-research-pack", "market", "playbook", "proposal", "roi", "success", "brief", "deal"].includes(command));
}

function parseKeyValueArgs(args: string[]): Record<string, string | number | boolean | string[]> {
  const options: Record<string, string | number | boolean | string[]> = {};
  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index];
    if (arg === "--text") {
      options.json = false;
    } else if (arg === "--json") {
      options.json = true;
    } else if (arg.startsWith("--")) {
      const key = arg.slice(2);
      const next = args[index + 1];
      if (!next || next.startsWith("--")) {
        options[key] = true;
      } else {
        options[key] = next.includes(",") || next.includes("，")
          ? next.split(/[,，]/).map((item) => item.trim()).filter(Boolean)
          : coerceValue(next);
        index += 1;
      }
    }
  }
  return options;
}

function coerceValue(value: string): string | number {
  const numeric = Number(value);
  return value.trim() !== "" && Number.isFinite(numeric) ? numeric : value;
}

function resolveV04Profile(options: Record<string, unknown>) {
  const exampleKey = typeof options.example === "string" ? options.example : undefined;
  const preset = exampleKey ? v04ExampleCustomers[exampleKey] : undefined;
  return {
    ...(preset ?? {}),
    segment: options.segment ?? preset?.segment,
    canteenCount: options.canteenCount ?? preset?.canteenCount,
    dailyDiners: options.dailyDiners ?? preset?.dailyDiners,
    currentSystems: options.currentSystems ?? preset?.currentSystems,
    painPoints: Array.isArray(options.painPoints) ? options.painPoints : typeof options.painPoints === "string" ? [options.painPoints] : preset?.painPoints,
    region: options.region ?? preset?.region,
    decisionMakers: Array.isArray(options.decisionMakers) ? options.decisionMakers : preset?.decisionMakers,
    procurementMode: options.procurementMode ?? preset?.procurementMode,
    compliancePressure: options.compliancePressure ?? preset?.compliancePressure,
    budgetStage: options.budgetStage ?? preset?.budgetStage,
    competitors: Array.isArray(options.competitors) ? options.competitors : preset?.competitors,
    timeline: options.timeline ?? preset?.timeline,
    hasTender: options.hasTender ?? preset?.hasTender,
    existingSettlementSystem: options.existingSettlementSystem ?? preset?.existingSettlementSystem,
    nutritionPriority: options.nutritionPriority ?? preset?.nutritionPriority,
    integrationRequired: options.integrationRequired ?? preset?.integrationRequired,
    packageName: options.packageName,
    external: options.external,
    visitPurpose: options.visitPurpose
  };
}

function renderV04Markdown(command: string, payload: unknown): string {
  if (command === "deal") {
    return renderDealBattlecardMarkdown(payload as ReturnType<typeof buildDealBattlecard>);
  }
  return [`# Canteen Growth Agency v0.4`, "", `命令：${command}`, "", "```json", JSON.stringify(payload, null, 2), "```"].join("\n");
}

function parseArgs(args: string[]): CliOptions {
  const options: CliOptions = { json: false, interactive: false, listScenarios: false, help: false };
  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index];
    if (arg === "--scenario" || arg === "-s") {
      options.scenario = args[++index];
    } else if (arg === "--input" || arg === "-i") {
      options.inputPath = args[++index];
    } else if (arg === "--json") {
      options.json = true;
    } else if (arg === "--interactive") {
      options.interactive = true;
    } else if (arg === "--list-scenarios") {
      options.listScenarios = true;
    } else if (arg === "--help" || arg === "-h") {
      options.help = true;
    } else {
      throw new Error(`未知参数：${arg}`);
    }
  }
  return options;
}

async function resolveProfile(options: CliOptions): Promise<CustomerProfile> {
  if (options.inputPath) {
    const raw = await readFile(options.inputPath, "utf8");
    return normalizeProfile(JSON.parse(raw));
  }
  if (options.interactive) {
    return promptProfile();
  }
  const scenarioKey = options.scenario ?? "county-schools";
  const scenario = scenarioProfiles[scenarioKey];
  if (!scenario) {
    throw new Error(`未知场景：${scenarioKey}。可用场景：${Object.keys(scenarioProfiles).join(", ")}`);
  }
  return scenario;
}

async function promptProfile(): Promise<CustomerProfile> {
  const rl = createInterface({ input, output });
  try {
    const segment = await rl.question("客户类型：");
    const canteenCount = Number(await rl.question("食堂数量："));
    const dailyDiners = Number(await rl.question("日均就餐人数："));
    const currentSystems = await rl.question("当前系统情况：");
    const painPoints = (await rl.question("主要痛点（逗号分隔）：")).split(/[,，]/).map((item) => item.trim()).filter(Boolean);
    const region = await rl.question("所在地区：");
    const decisionMakers = (await rl.question("决策人角色（逗号分隔）：")).split(/[,，]/).map((item) => item.trim()).filter(Boolean);
    const hasTender = /^y|是|true$/i.test(await rl.question("是否涉及招投标（yes/no）："));
    const compliancePressure = await rl.question("监管压力（无/一般/较强/强）：");
    const timeline = await rl.question("预计上线周期（1个月内/1-3个月/3-6个月/6个月以上/未知）：");
    const budgetStage = await rl.question("预算成熟度（未知/无预算/预算酝酿/预算申请中/已立项/已批复）：");
    const competitors = (await rl.question("已有竞品或供应商（逗号分隔）：")).split(/[,，]/).map((item) => item.trim()).filter(Boolean);
    return normalizeProfile({
      segment,
      canteenCount,
      dailyDiners,
      currentSystems,
      painPoints,
      region,
      decisionMakers,
      procurementMode: hasTender ? "招投标" : "待确认",
      compliancePressure,
      budgetStage,
      competitors,
      timeline,
      hasTender
    });
  } finally {
    rl.close();
  }
}

function normalizeProfile(raw: Partial<CustomerProfile>): CustomerProfile {
  return {
    segment: (raw.segment ?? "学校") as CustomerProfile["segment"],
    canteenCount: Number(raw.canteenCount ?? 1),
    dailyDiners: Number(raw.dailyDiners ?? 0),
    currentSystems: raw.currentSystems ?? "待确认",
    painPoints: Array.isArray(raw.painPoints) ? raw.painPoints : [],
    region: raw.region ?? "待确认",
    decisionMakers: Array.isArray(raw.decisionMakers) ? raw.decisionMakers : [],
    procurementMode: raw.procurementMode ?? (raw.hasTender ? "招投标" : "待确认"),
    compliancePressure: (raw.compliancePressure ?? "一般") as CompliancePressure,
    budgetStage: (raw.budgetStage ?? "未知") as BudgetStage,
    competitors: Array.isArray(raw.competitors) ? raw.competitors : [],
    timeline: (raw.timeline ?? "未知") as Timeline,
    hasTender: Boolean(raw.hasTender)
  };
}

function renderMarkdown(profile: CustomerProfile, recommendation: ReturnType<typeof buildRecommendation>): string {
  return [
    `# Canteen Growth Agency 推荐报告`,
    "",
    `客户类型：${profile.segment}`,
    `优先级评分：${recommendation.priorityScore}/100`,
    "",
    "## 推荐切入点",
    list(recommendation.entryStrategy),
    "",
    "## 核心痛点判断",
    list(recommendation.corePainJudgement),
    "",
    "## 推荐产品模块组合",
    list(recommendation.solutionModules),
    "",
    "## 30/60/90 天增长行动计划",
    "### 30 天",
    list(recommendation.actionPlan30_60_90.day30),
    "### 60 天",
    list(recommendation.actionPlan30_60_90.day60),
    "### 90 天",
    list(recommendation.actionPlan30_60_90.day90),
    "",
    "## 销售访谈问题",
    list(recommendation.salesQuestions),
    "",
    "## 初步 ROI 测算框架",
    recommendation.roiAssumptions.map((item) => `- ${item.dimension}：${item.improvementHypothesis}；当前指标：${item.currentMetric}；证据：${item.evidenceNeeded}；置信度：${item.confidence}`).join("\n"),
    "",
    "## POC 试点方案",
    `周期：${recommendation.pocPlan.duration}`,
    "范围：",
    list(recommendation.pocPlan.scope),
    "验收指标：",
    list(recommendation.pocPlan.acceptanceMetrics),
    "",
    "## 项目建议书大纲",
    list(recommendation.proposalOutline),
    "",
    "## 异议处理话术",
    list(recommendation.objectionHandling),
    "",
    "## 下一步行动建议",
    list(recommendation.nextActions),
    "",
    "## 评分原因",
    list(recommendation.scoreReasons)
  ].join("\n");
}

function list(items: string[]): string {
  return items.map((item) => `- ${item}`).join("\n");
}

function printHelp(): void {
  console.log(`Canteen Growth Agency CLI

用法：
  node ./bin/canteen-growth.js ingest-deals
  node ./bin/canteen-growth.js ingest-research-pack
  node ./bin/canteen-growth.js market
  node ./bin/canteen-growth.js playbook --example government
  node ./bin/canteen-growth.js proposal --example countySchools --external
  node ./bin/canteen-growth.js roi --baselineQueueMinutes 18 --resultQueueMinutes 11
  node ./bin/canteen-growth.js success --usageRate 0.62 --openIssues 5
  node ./bin/canteen-growth.js brief --example stateOwnedGroup
  node ./bin/canteen-growth.js deal --example countySchools --text

旧版用法：
  node ./bin/canteen-growth.js --scenario county-schools
  node ./bin/canteen-growth.js --scenario manufacturing-park --json
  node ./bin/canteen-growth.js --input ./data/my-profile.json
  node ./bin/canteen-growth.js --interactive

参数：
  --list-scenarios        列出 6 个内置样例场景
  --scenario, -s <key>    使用内置样例场景，默认 county-schools
  --input, -i <path>      读取 CustomerProfile JSON
  --interactive           逐项输入客户信息
  --json                  输出机器可读 JSON
  --help, -h              显示帮助
`);
}
