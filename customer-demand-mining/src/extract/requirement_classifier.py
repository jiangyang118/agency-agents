from __future__ import annotations


MODULE_KEYWORDS = {
    "报表中心": ["报表", "导出", "月报", "周报", "监管报表"],
    "监管端": ["教育局", "监管局", "监管", "驾驶舱", "看板"],
    "食安监管": ["食安", "食品安全", "风险", "整改", "后厨违规"],
    "明厨亮灶": ["明厨亮灶", "视频", "摄像", "后厨"],
    "留样管理": ["留样", "销样"],
    "食材溯源": ["追溯", "批次", "农残"],
    "供应商管理": ["供应商", "资质"],
    "库存采购": ["库存", "采购", "入库", "出库"],
    "智能结算": ["结算", "排队", "高峰", "识别"],
    "刷脸支付": ["刷脸", "人脸"],
    "一卡通支付": ["一卡通"],
    "运营分析": ["销量", "经营", "档口", "统计"],
    "反浪费": ["剩菜", "浪费", "光盘", "餐厨垃圾"],
    "接口对接": ["接口", "对接"],
    "硬件运维": ["离线", "硬件", "设备"],
    "权限管理": ["权限", "账号", "角色"],
}

TYPE_KEYWORDS = {
    "报表需求": ["报表", "导出"],
    "接口对接": ["接口", "对接", "一卡通"],
    "验收条件": ["验收", "合同"],
    "竞品对比": ["竞品", "别家", "之前供应商"],
    "交付问题": ["交付", "上线", "配置"],
    "售后问题": ["售后", "慢", "不符合", "故障"],
    "监管合规需求": ["监管", "教育局", "监管局"],
    "功能增强": ["最好", "希望", "能不能", "支持"],
}


def classify_module(text: str) -> str:
    for module, keywords in MODULE_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            return module
    return "未分类"


def classify_requirement_type(text: str) -> str:
    for requirement_type, keywords in TYPE_KEYWORDS.items():
        if any(keyword in text for keyword in keywords):
            return requirement_type
    return "新功能需求"
