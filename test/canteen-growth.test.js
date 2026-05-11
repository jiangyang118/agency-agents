import test from "node:test";
import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { scenarioProfiles } from "../src/canteen-growth/data.ts";
import { buildDealBattlecard } from "../src/canteen-growth/deal-agents.ts";
import { buildRecommendation } from "../src/canteen-growth/engine.ts";
import { analyzeMarket, analyzeRoi, analyzeSuccess, generateProposal, ingestDeals, ingestResearchPack, recommendPlaybook } from "../src/canteen-growth/v04-engine.ts";
import { v04ExampleCustomers } from "../src/canteen-growth/v04-data.ts";

const execFileAsync = promisify(execFile);

test("buildRecommendation returns a bounded score and required sections", () => {
  const recommendation = buildRecommendation(scenarioProfiles["county-schools"]);
  assert.ok(recommendation.priorityScore >= 1);
  assert.ok(recommendation.priorityScore <= 100);
  assert.ok(recommendation.solutionModules.includes("食安监管驾驶舱"));
  assert.ok(recommendation.roiAssumptions.every((item) => item.currentMetric.includes("待业务确认")));
  assert.ok(recommendation.pocPlan.acceptanceMetrics.length >= 5);
});

test("all six demo scenarios produce recommendations", () => {
  assert.equal(Object.keys(scenarioProfiles).length, 6);
  for (const profile of Object.values(scenarioProfiles)) {
    const recommendation = buildRecommendation(profile);
    assert.ok(recommendation.entryStrategy.length > 0);
    assert.ok(recommendation.salesQuestions.length >= 5);
    assert.ok(recommendation.proposalOutline.length >= 8);
  }
});

test("CLI emits JSON for a scenario", async () => {
  const { stdout } = await execFileAsync(process.execPath, ["./bin/canteen-growth.js", "--scenario", "manufacturing-park", "--json"], {
    cwd: new URL("..", import.meta.url)
  });
  const payload = JSON.parse(stdout);
  assert.equal(payload.profile.segment, "企业园区");
  assert.ok(payload.recommendation.priorityScore >= 1);
  assert.ok(payload.recommendation.solutionModules.includes("补贴规则引擎"));
});

test("v0.4 ingest-deals matches v0.3 control totals", async () => {
  const summary = await ingestDeals("/tmp/canteen-growth-test-deals");
  assert.equal(summary.totalAmount, 2951450);
  assert.equal(summary.incomeRecordCount, 11);
  assert.equal(summary.byYear["2025"], 2390070);
  assert.equal(summary.byYear["2026"], 561380);
  assert.ok(summary.dataQualityFlags.includes("no_cost_data"));
});

test("v0.4 ingest-research-pack generates source index and knowledge files", async () => {
  const result = await ingestResearchPack("/tmp/canteen-growth-test-research");
  assert.ok(result.sourceIndex.length >= 1);
  assert.ok(result.tenderSummary.analysis.totalRecords >= 4);
});

test("v0.4 playbook recommends packages for eight demo customers", () => {
  assert.equal(Object.keys(v04ExampleCustomers).length, 8);
  for (const profile of Object.values(v04ExampleCustomers)) {
    const result = recommendPlaybook(profile);
    assert.ok(result.recommendedPackages.length >= 1);
    assert.ok(result.doNotPromise.includes("不编造毛利"));
  }
  assert.equal(recommendPlaybook(v04ExampleCustomers.government).recommendedPackages[0].packageName, "政务机关智慧营养餐厅基础包");
  assert.equal(recommendPlaybook(v04ExampleCustomers.countySchools).recommendedPackages[0].packageName, "校园食安监管与营养成长包");
});

test("v0.4 proposal references evidence without forcing external disclosure", () => {
  const proposal = generateProposal({ ...v04ExampleCustomers.countySchools, external: true });
  assert.ok(proposal.title.includes("项目建议书"));
  assert.ok(proposal.evidenceReferences.length >= 1);
  assert.equal(proposal.visibility, "external_desensitized");
  assert.ok(proposal.evidenceReferences[0].externalLabel.includes("某"));
});

test("v0.4 roi, success, and market flows run without forbidden claims", () => {
  const roi = analyzeRoi({ baselineQueueMinutes: 18, resultQueueMinutes: 12, investment: 300000 });
  assert.equal(roi.assumptions.noGrossMarginCalculated, true);
  assert.ok(roi.warnings.includes("不编造毛利"));

  const success = analyzeSuccess({ usageRate: 0.62, openIssues: 5, monthsToRenewal: 2 });
  assert.ok(success.healthScore >= 1);
  assert.ok(success.upsellOpportunities.includes("AI 营养增强包"));

  const market = analyzeMarket();
  assert.ok(market.totalRecords >= 4);
  assert.ok(market.warning.includes("不等同于我方真实成交"));
});

test("deal agents generate a direct battlecard for county schools", () => {
  const card = buildDealBattlecard(v04ExampleCustomers.countySchools);
  assert.equal(card.title, "学校成交作战卡");
  assert.ok(card.dealPriorityScore >= 1);
  assert.ok(card.onePageSummary.primaryPackage.includes("万"));
  assert.ok(card.onePageSummary.entryPoint.includes("监管闭环"));
  assert.ok(card.agents.opportunityDetection.output.triggerEvents.length >= 1);
  assert.ok(card.agents.pocConversion.output.conversionPath.includes("进入招采/合同/二期复制路径"));
  assert.ok(card.agents.objectionAdvance.output.redLines.includes("不编造 ROI"));
});

test("deal CLI emits markdown battlecard", async () => {
  const { stdout } = await execFileAsync(process.execPath, ["./bin/canteen-growth.js", "deal", "--example", "manufacturingPark", "--text"], {
    cwd: new URL("..", import.meta.url)
  });
  assert.ok(stdout.includes("# 企业园区成交作战卡"));
  assert.ok(stdout.includes("## 3. 报价包 Agent 输出"));
  assert.ok(stdout.includes("效率试点包"));
  assert.ok(stdout.includes("POC 转合同 Agent 输出"));
});
