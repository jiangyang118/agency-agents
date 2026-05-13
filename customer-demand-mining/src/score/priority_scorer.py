from __future__ import annotations


def _amount_score(signals: list[dict[str, str]]) -> float:
    total = 0.0
    for signal in signals:
        try:
            total += float(signal.get("deal_amount") or 0)
        except ValueError:
            continue
    return min(total / 2_000_000 * 100, 100)


def score_requirement(requirement: dict[str, object]) -> dict[str, object]:
    signals = list(requirement.get("signals", []))
    customer_count = int(requirement.get("related_customer_count") or 0)
    message_count = int(requirement.get("related_message_count") or 0)
    quotes = str(requirement.get("evidence_quotes", ""))
    requirement_type = str(requirement.get("requirement_type", ""))

    customer_score = min(customer_count * 35, 100)
    amount_score = _amount_score(signals)
    impact_score = 100 if any(k in quotes for k in ["验收", "合同", "上线", "教育局要看", "监管局要查"]) else 40
    reuse_score = min(message_count * 25, 100)
    strategic_score = 90 if str(requirement.get("product_module")) in {"监管端", "食安监管", "报表中心"} else 65
    competitor_score = 90 if requirement_type == "竞品对比" or "竞品" in quotes or "之前供应商" in quotes else 30
    complexity_penalty = 45 if any(k in quotes for k in ["接口", "对接", "识别慢"]) else 20

    score = (
        customer_score * 0.25
        + amount_score * 0.20
        + impact_score * 0.20
        + reuse_score * 0.15
        + strategic_score * 0.10
        + competitor_score * 0.10
        - complexity_penalty * 0.20
    )
    score = round(max(0, min(score, 100)), 1)
    if score >= 85:
        priority = "P0"
    elif score >= 70:
        priority = "P1"
    elif score >= 50:
        priority = "P2"
    elif score >= 30:
        priority = "P3"
    else:
        priority = "P4"
    requirement["commercial_value"] = round(amount_score, 1)
    requirement["delivery_risk"] = "高" if "验收" in quotes or "上线" in quotes else "中"
    requirement["development_complexity"] = "高" if complexity_penalty >= 45 else "中"
    requirement["priority_score"] = score
    requirement["priority_level"] = priority
    requirement["suggested_action"] = suggest_action(priority)
    return requirement


def suggest_action(priority: str) -> str:
    if priority in {"P0", "P1"}:
        return "进入产品评审，补充证据后评估近期版本"
    if priority == "P2":
        return "进入需求池并持续观察复现频率"
    if priority == "P3":
        return "保留为客户定制/样板项目观察项"
    return "暂缓，不进入产品排期"


def score_requirements(requirements: list[dict[str, object]]) -> list[dict[str, object]]:
    return [score_requirement(requirement) for requirement in requirements]
