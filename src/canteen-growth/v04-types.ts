export interface DealEvidence {
  id: string;
  projectName: string;
  customerName: string;
  customerSegment: string;
  region: string;
  dealDate: string;
  amount: number;
  amountSource: string;
  amountConfidence: "low" | "medium" | "high";
  productModules: string[];
  hardwareModules: string[];
  softwareModules: string[];
  serviceModules: string[];
  deliveryStatus: string;
  logisticsStatus: string;
  deliveryCycleDays: number | null;
  salesOwner: string;
  implementationOwner: string;
  sourceFile: string;
  sourceRow: string;
  evidenceLevel: "uploaded_real_deal";
  notes: string;
  dataQualityFlags: string[];
}

export interface ProductCapability {
  id: string;
  capabilityName: string;
  capabilityCategory:
    | "精准营养管理"
    | "数字化运营"
    | "智能结算"
    | "多账户支付与补贴"
    | "线上订餐"
    | "团体餐 / 会议餐 / 客餐"
    | "食安监管"
    | "明厨亮灶"
    | "AI 视频巡检"
    | "后厨进销存"
    | "供应商与采购验收"
    | "留样 / 晨检 / 消毒 / 农残"
    | "经营报表与驾驶舱"
    | "系统集成"
    | "IoT 与硬件设备";
  description: string;
  supportedScenarios: string[];
  relatedHardware: string[];
  relatedSoftware: string[];
  maturityLevel:
    | "proven_by_real_deal"
    | "supported_by_product_material"
    | "deliverable_need_presales_confirm"
    | "integration_required"
    | "planning_only"
    | "unknown";
}

export interface FoodSafetyCapability {
  id: string;
  dimension: "people" | "goods" | "place";
  riskPoint: string;
  digitalControlMethod: string;
  dataEvidence: string;
  relatedDevice: string;
  relatedReport: string;
  regulatoryValue: string;
  customerValue: string;
  implementationComplexity: "low" | "medium" | "high";
}

export interface NutritionCapability {
  id: string;
  capabilityName: string;
  nutritionLogic: string;
  dataRequired: string[];
  userScenario: string;
  businessScenario: string;
  outputReport: string;
  sourceBasis: string;
  confidenceLevel: "low" | "medium" | "high";
}

export interface TenderRecord {
  id: string;
  keyword: string;
  projectName: string;
  publishDate: string;
  province: string;
  city: string;
  stage: string;
  amount: number;
  buyerName: string;
  winnerName: string;
  url: string;
  summary: string;
  customerSegment: string;
  opportunityType: string;
  relevanceScore: number;
  noiseFlags: string[];
  competitorFlags: string[];
}

export interface CustomerSegmentPlaybook {
  segment: string;
  typicalPainPoints: string[];
  decisionMakers: string[];
  budgetPath: string;
  procurementMode: string;
  entryStrategy: string[];
  recommendedPackages: string[];
  proofFromDeals: string[];
  proofFromTenderMarket: string[];
  keyRisks: string[];
  discoveryQuestions: string[];
  objectionHandling: string[];
  successMetrics: string[];
}

export interface SolutionPackage {
  packageName: string;
  targetSegments: string[];
  corePainPoint: string;
  productModules: string[];
  hardwareModules: string[];
  softwareModules: string[];
  serviceModules: string[];
  optionalModules: string[];
  estimatedPriceRange: string;
  evidenceLevel: "real_deal_evidence" | "product_material_evidence" | "tender_market_signal" | "assumption" | "unknown";
  deliveryComplexity: "low" | "medium" | "high";
  requiredIntegrations: string[];
  pocScope: string[];
  acceptanceMetrics: string[];
  salesStory: string;
  doNotPromise: string[];
  evidenceDealIds: string[];
}
