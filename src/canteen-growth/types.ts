export type CustomerSegment =
  | "学校"
  | "企业园区"
  | "医院"
  | "机关单位"
  | "团餐公司"
  | "中央厨房"
  | "监管单位"
  | "高校后勤"
  | "连锁餐饮";

export type BudgetStage = "未知" | "无预算" | "预算酝酿" | "预算申请中" | "已立项" | "已批复";

export type Timeline = "未知" | "1个月内" | "1-3个月" | "3-6个月" | "6个月以上";

export type CompliancePressure = "无" | "一般" | "较强" | "强";

export interface CustomerProfile {
  segment: CustomerSegment;
  canteenCount: number;
  dailyDiners: number;
  currentSystems: string;
  painPoints: string[];
  region: string;
  decisionMakers: string[];
  procurementMode: string;
  compliancePressure: CompliancePressure;
  budgetStage: BudgetStage;
  competitors: string[];
  timeline: Timeline;
  hasTender: boolean;
}

export interface RoiAssumption {
  dimension: string;
  currentMetric: string;
  improvementHypothesis: string;
  valuePath: string;
  evidenceNeeded: string;
  confidence: "低" | "中" | "高";
}

export interface PocPlan {
  duration: string;
  scope: string[];
  requiredAssets: string[];
  dataToCollect: string[];
  acceptanceMetrics: string[];
  conversionPath: string[];
  risks: string[];
}

export interface GrowthRecommendation {
  priorityScore: number;
  scoreReasons: string[];
  entryStrategy: string[];
  corePainJudgement: string[];
  solutionModules: string[];
  actionPlan30_60_90: {
    day30: string[];
    day60: string[];
    day90: string[];
  };
  salesQuestions: string[];
  roiAssumptions: RoiAssumption[];
  pocPlan: PocPlan;
  proposalOutline: string[];
  objectionHandling: string[];
  riskChecklist: string[];
  nextActions: string[];
}

export interface AgentDefinition {
  name: string;
  role: string;
  mission: string;
  inputs: string[];
  outputs: string[];
  qualityBar: string[];
  examplePrompts: string[];
}
