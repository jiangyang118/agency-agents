from __future__ import annotations

from collections import defaultdict


def make_requirement_id(module: str, requirement_type: str) -> str:
    key = f"{module}-{requirement_type}"
    cleaned = "".join(ch if ch.isalnum() else "-" for ch in key.lower())
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return f"req-{cleaned.strip('-')}"


def summarize_quote(quotes: list[str]) -> str:
    return quotes[0][:120] if quotes else ""


def cluster_signals(signals: list[dict[str, str]]) -> list[dict[str, object]]:
    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for signal in signals:
        groups[(signal["product_module"], signal["requirement_type"])].append(signal)

    requirements: list[dict[str, object]] = []
    for (module, requirement_type), items in sorted(groups.items()):
        requirement_id = make_requirement_id(module, requirement_type)
        projects = sorted({item.get("project_name", "") for item in items if item.get("project_name")})
        customers = sorted({item.get("customer_name", "") for item in items if item.get("customer_name")})
        quotes = [item.get("quote", "") for item in items if item.get("quote")]
        requirements.append(
            {
                "requirement_id": requirement_id,
                "requirement_title": f"{module}-{requirement_type}",
                "requirement_summary": summarize_quote(quotes),
                "customer_type": "；".join(sorted({item.get("customer_type", "") for item in items if item.get("customer_type")})),
                "related_project_ids": "；".join(sorted({item.get("project_id", "") for item in items if item.get("project_id")})),
                "related_projects": "；".join(projects),
                "related_customer_count": str(len(customers)),
                "related_message_count": str(len(items)),
                "product_module": module,
                "requirement_type": requirement_type,
                "pain_point": infer_pain_point(module, requirement_type),
                "business_scenario": infer_scenario(module),
                "evidence_quotes": " / ".join(quotes[:3]),
                "signals": items,
            }
        )
    return requirements


def infer_pain_point(module: str, requirement_type: str) -> str:
    if module in {"报表中心", "监管端"}:
        return "监管材料和跨学校数据整理成本高"
    if module in {"智能结算", "刷脸支付", "一卡通支付"}:
        return "高峰结算效率和支付识别影响上线体验"
    if module in {"留样管理", "供应商管理"}:
        return "验收和台账材料依赖人工整理"
    if requirement_type == "竞品对比":
        return "客户以竞品能力作为采购或验收参照"
    return "客户表达了产品能力或交付效率缺口"


def infer_scenario(module: str) -> str:
    if module in {"报表中心", "监管端", "食安监管"}:
        return "教育局/监管方查看食堂运营和食品安全数据"
    if module in {"智能结算", "刷脸支付", "一卡通支付"}:
        return "食堂高峰期结算和支付"
    if module in {"留样管理", "供应商管理", "食材溯源"}:
        return "学校食堂验收、台账和食品安全追溯"
    return "智慧食堂项目售前、交付、验收或售后场景"
