import type { CustomerProfile } from "./types.ts";

export const scenarioProfiles: Record<string, CustomerProfile> = {
  "county-schools": {
    segment: "学校",
    canteenCount: 28,
    dailyDiners: 18000,
    currentSystems: "部分学校使用手工台账，少数学校有订餐或食安留样系统，县级监管侧缺少统一看板。",
    painPoints: ["监管压力强", "大宗食材采购验收", "陪餐", "留样", "索证索票", "追溯"],
    region: "县域",
    decisionMakers: ["教育局后勤负责人", "市场监管协同负责人", "校长", "食堂承包方"],
    procurementMode: "政府采购或教育局统筹招投标",
    compliancePressure: "强",
    budgetStage: "预算申请中",
    competitors: ["本地集成商", "食安监管平台供应商"],
    timeline: "3-6个月",
    hasTender: true
  },
  "manufacturing-park": {
    segment: "企业园区",
    canteenCount: 5,
    dailyDiners: 5000,
    currentSystems: "已有一卡通和基础消费系统，排队、补贴、满意度和档口经营数据割裂。",
    painPoints: ["排队效率", "补贴", "结算", "满意度", "经营分析"],
    region: "制造业园区",
    decisionMakers: ["行政总监", "后勤经理", "财务经理", "工会代表"],
    procurementMode: "企业采购",
    compliancePressure: "一般",
    budgetStage: "已立项",
    competitors: ["一卡通厂商", "支付服务商"],
    timeline: "1-3个月",
    hasTender: false
  },
  "hospital-canteen": {
    segment: "医院",
    canteenCount: 3,
    dailyDiners: 4200,
    currentSystems: "职工餐和患者餐业务分开，营养餐、订餐配送、对账和食安台账需要整合。",
    painPoints: ["营养餐", "分区就餐", "对账", "食品安全", "患者订餐"],
    region: "三甲医院",
    decisionMakers: ["总务科", "营养科", "财务科", "信息科"],
    procurementMode: "院内采购或公开招采",
    compliancePressure: "较强",
    budgetStage: "预算酝酿",
    competitors: ["医院后勤平台", "订餐系统供应商"],
    timeline: "3-6个月",
    hasTender: true
  },
  "government-canteen": {
    segment: "机关单位",
    canteenCount: 2,
    dailyDiners: 1200,
    currentSystems: "采购、出入库和成本核算以 Excel 为主，领导看板依赖人工汇总。",
    painPoints: ["合规采购", "成本核算", "领导驾驶舱", "库存", "对账"],
    region: "市级机关",
    decisionMakers: ["机关事务管理局", "办公室主任", "财务负责人"],
    procurementMode: "政府采购",
    compliancePressure: "较强",
    budgetStage: "已批复",
    competitors: ["政务信息化集成商"],
    timeline: "1-3个月",
    hasTender: true
  },
  "group-caterer": {
    segment: "团餐公司",
    canteenCount: 60,
    dailyDiners: 65000,
    currentSystems: "不同项目使用不同收银、库存和报表工具，总部缺少标准化复制和经营分析。",
    painPoints: ["标准化复制", "供应链", "中央厨房", "经营分析", "多项目管理"],
    region: "跨区域",
    decisionMakers: ["团餐公司总经理", "运营总监", "供应链负责人", "财务负责人"],
    procurementMode: "总部采购",
    compliancePressure: "一般",
    budgetStage: "已立项",
    competitors: ["团餐 ERP", "收银系统", "供应链系统"],
    timeline: "1-3个月",
    hasTender: false
  },
  "university-logistics": {
    segment: "高校后勤",
    canteenCount: 12,
    dailyDiners: 32000,
    currentSystems: "多食堂、多档口、多承包商并存，学生反馈、档口结算、营养与招投标材料分散。",
    painPoints: ["多食堂运营", "学生反馈", "档口结算", "菜品营养", "招投标"],
    region: "高校园区",
    decisionMakers: ["后勤集团", "信息化办公室", "财务处", "学生代表"],
    procurementMode: "高校招投标",
    compliancePressure: "较强",
    budgetStage: "预算申请中",
    competitors: ["校园一卡通厂商", "智慧后勤平台"],
    timeline: "3-6个月",
    hasTender: true
  }
};

export const productModulesByPain: Record<string, string[]> = {
  监管: ["食安监管驾驶舱", "AI 视频巡检", "风险预警与整改闭环"],
  食安: ["明厨亮灶", "人员晨检", "留样管理", "消毒管理", "索证索票"],
  采购: ["食材采购管理", "供应商管理", "验收入库", "索证索票", "出入库追溯"],
  库存: ["库存管理", "成本核算", "损耗分析"],
  排队: ["线上订餐", "AI 视觉结算", "智能称重", "自助取餐柜", "排队效率看板"],
  补贴: ["补贴规则引擎", "充值支付", "餐费监管", "财务结算"],
  结算: ["档口结算", "支付对账", "财务对账", "经营分析"],
  营养: ["营养食谱", "周菜单", "健康餐标签", "满意度反馈"],
  满意度: ["满意度反馈", "菜品评价", "投诉闭环", "经营分析"],
  中央厨房: ["中央厨房生产计划", "团餐配送", "供应链协同", "批次追溯"],
  标准化: ["多项目模板", "集团化运营看板", "项目复制工具包"]
};
