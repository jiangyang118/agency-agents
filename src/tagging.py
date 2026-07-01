from __future__ import annotations

from typing import Any

from .normalization import clean_text, join_unique


def tag_by_keywords(text: Any, keyword_map: dict[str, list[str]]) -> list[str]:
    body = clean_text(text)
    tags: list[str] = []
    for label, keywords in keyword_map.items():
        if label == "其他":
            continue
        if any(k and k.lower() in body.lower() for k in keywords):
            tags.append(label)
    return tags


def infer_scene(text: Any, scene_keywords: dict[str, list[str]], existing: Any = "") -> str:
    existing_text = clean_text(existing)
    if existing_text and existing_text != "其他":
        if existing_text == "教育/学校":
            return "学校/教育局"
        return existing_text
    body = clean_text(text)
    for label, keywords in scene_keywords.items():
        if label == "其他":
            continue
        if any(k in body for k in keywords):
            return label
    return "其他"


def infer_relevance(text: Any, existing: Any = "") -> tuple[str, str]:
    value = clean_text(existing).lower()
    if value in {"strong", "medium", "weak", "irrelevant", "excluded"}:
        return ("irrelevant" if value == "excluded" else value, f"source:{existing}")
    body = clean_text(text)
    strong = ["智慧食堂", "智慧餐厅", "智慧厨房", "食堂监管", "团餐管理", "校园食安", "食堂结算"]
    medium = ["一卡通", "校园卡", "明厨亮灶", "后厨", "食安", "营养", "进销存", "食材溯源", "采购验收"]
    weak = ["信息化", "硬件", "安防", "监控", "食堂", "餐饮"]
    if any(k in body for k in strong):
        return "strong", "命中明确智慧食堂/智慧厨房/校园食安/食堂监管关键词"
    if any(k in body for k in medium):
        return "medium", "命中一卡通/食安/营养/明厨亮灶/进销存等相关关键词"
    if any(k in body for k in weak):
        return "weak", "仅命中泛信息化/硬件/餐饮等弱关联关键词"
    return "irrelevant", "未命中智慧食堂相关关键词"


def supplier_group(name: Any, aliases: dict[str, dict[str, Any]]) -> tuple[str, str]:
    body = clean_text(name)
    if not body:
        return "", ""
    for group, meta in aliases.items():
        for alias in meta.get("aliases", []):
            if alias and alias.lower() in body.lower():
                return group, meta.get("type", "其他")
    return body, "其他"


def module_fields(tags: list[str], text: str) -> dict[str, str]:
    text = clean_text(text)
    def hits(keys: list[str]) -> str:
        return join_unique([k for k in keys if k in text])

    return {
        "hardware_items": hits(["摄像机", "交换机", "硬盘录像机", "网关", "路由器", "机柜", "留样柜", "智能秤", "农残检测", "终端", "设备"]),
        "software_functions": hits(["平台", "系统", "管理", "报表", "台账", "驾驶舱", "小程序", "移动端"]),
        "ai_functions": hits(["AI巡检", "行为识别", "视觉识别", "视频AI", "违规识别", "图像"]),
        "nutrition_functions": hits(["营养", "带量菜谱", "营养食谱", "营养报告", "配餐", "家校透明"]),
        "food_safety_functions": hits(["食安", "食品安全", "留样", "晨检", "健康证", "明厨亮灶", "整改闭环", "陪餐"]),
        "supply_chain_functions": hits(["采购", "进销存", "供应链", "溯源", "验收", "库存", "入库", "盘点", "农残检测"]),
        "payment_functions": hits(["刷脸", "刷卡", "扫码", "支付", "一卡通", "校园卡", "消费", "结算", "充值"]),
        "supervision_functions": hits(["监管", "教育局端", "学校端", "供应商端", "家长端", "数据大屏", "风险预警", "经费监管"]),
        "operation_service_functions": hits(["运维", "维保", "维护", "系统升级", "售后", "培训", "服务"]),
    }
