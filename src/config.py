from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "outputs"
TABLE_DIR = OUTPUT_DIR / "tables"
CHART_DIR = OUTPUT_DIR / "charts"
CONFIG_DIR = PROJECT_ROOT / "config"

SOURCE_ROOT = (
    PROJECT_ROOT
    / "data/canteen-growth/tender-intelligence/deliverables/2026-05-22-smart-canteen-market"
)

PRIORITY_PATHS = [
    Path("final/智慧营养健康餐厅_招投标竞品产品统一分析总表.xlsx"),
    Path("final/只看这个.md"),
    Path("process/market_project_dashboard.csv"),
    Path("process/buyer_demand_summary.csv"),
    Path("process/competitor_signal_summary.csv"),
    Path("process/product_signal_summary.csv"),
    Path("process/unified_analysis"),
    Path("trace"),
    Path("智慧食堂招投标内容整理稿_for_chatgpt.md"),
]

SOURCE_FILES = {
    "market_dashboard": SOURCE_ROOT / "process/market_project_dashboard.csv",
    "buyer_summary": SOURCE_ROOT / "process/buyer_demand_summary.csv",
    "competitor_summary": SOURCE_ROOT / "process/competitor_signal_summary.csv",
    "product_summary": SOURCE_ROOT / "process/product_signal_summary.csv",
    "unified_raw": SOURCE_ROOT / "process/unified_analysis/unified_tender_raw.csv",
    "detail_items": SOURCE_ROOT / "process/bottom_up_deep_dive/product_item_signal_full.csv",
    "detail_full": SOURCE_ROOT / "process/bottom_up_deep_dive/bottom_up_tender_detail_full.csv",
    "local_public_details": SOURCE_ROOT / "process/deep_detail/local_public_smart_canteen_details.csv",
    "local_public_items": SOURCE_ROOT / "process/deep_detail/local_public_smart_canteen_items.csv",
    "haidian_items": SOURCE_ROOT / "process/school_food_safety_cases/haidian_items.csv",
    "haidian_software": SOURCE_ROOT / "process/school_food_safety_cases/haidian_software_requirements.csv",
    "haidian_bid_key_points": SOURCE_ROOT / "process/school_food_safety_cases/haidian_bid_key_points.csv",
    "yangguang_projects": SOURCE_ROOT / "process/school_food_safety_cases/yangguang_projects.csv",
    "yangguang_functions": SOURCE_ROOT / "process/school_food_safety_cases/yangguang_function_pool.csv",
    "case_clusters": SOURCE_ROOT / "process/school_food_safety_cases/product_clusters.csv",
    "quality_coverage": SOURCE_ROOT / "trace/quality_and_coverage.csv",
    "source_manifest": SOURCE_ROOT / "trace/authorized_export_file_manifest.csv",
    "master_yifangbao": PROJECT_ROOT
    / "data/canteen-growth/tender-intelligence/runs/master/smart_canteen_tender_master_yifangbao_fields.csv",
}

UNIFIED_FIELDS = [
    "record_id",
    "project_key",
    "project_name",
    "tender_no",
    "stage",
    "publish_date",
    "open_date",
    "year",
    "quarter",
    "month",
    "province",
    "city",
    "district",
    "inferred_region",
    "buyer_name",
    "buyer_type",
    "agency_name",
    "supplier_name",
    "supplier_group",
    "project_budget",
    "winning_amount",
    "amount_unit",
    "amount_normalized_yuan",
    "amount_outlier_flag",
    "amount_low_flag",
    "discount_rate",
    "source_name",
    "source_url",
    "source_file",
    "evidence_level",
    "has_detail",
    "detail_extracted",
    "relevance_level",
    "relevance_reason",
    "scene_type",
    "product_category",
    "product_modules",
    "hardware_items",
    "software_functions",
    "ai_functions",
    "nutrition_functions",
    "food_safety_functions",
    "supply_chain_functions",
    "payment_functions",
    "supervision_functions",
    "operation_service_functions",
    "scoring_items",
    "qualification_requirements",
    "certificate_requirements",
    "performance_requirements",
    "acceptance_requirements",
    "bid_risk_points",
    "invalid_bid_reasons",
    "price_score_rule",
    "technical_score_rule",
    "business_score_rule",
    "service_score_rule",
    "competitor_name",
    "competitor_group",
    "competitor_type",
    "competitor_role",
    "evidence_summary",
    "evidence_files",
    "confidence_score",
    "needs_backtrace",
    "needs_manual_check",
    "comment",
]

ACTIVE_STAGES = ["采购意向", "招标公告", "意见征集", "重新招标", "招标预告", "招标"]

STAGE_ORDER = [
    "中标通知",
    "招标公告",
    "候选人公示",
    "采购意向",
    "合同公告",
    "验收合同",
    "重新招标",
    "废标公告",
    "流标公告",
    "意见征集",
]

TARGET_REGIONS = ["浙江", "四川", "北京", "福建", "江苏", "山东", "广东", "湖北", "辽宁", "江西"]
