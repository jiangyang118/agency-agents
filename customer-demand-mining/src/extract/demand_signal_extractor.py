from __future__ import annotations

from extract.requirement_classifier import classify_module, classify_requirement_type


SIGNAL_KEYWORDS = [
    "能不能",
    "有没有",
    "是否支持",
    "希望",
    "最好",
    "不方便",
    "每次都要",
    "人工",
    "之前供应商",
    "竞品",
    "验收要求",
    "验收",
    "领导要求",
    "教育局要看",
    "监管局要查",
    "接口",
    "导出",
    "报表",
    "太久",
    "慢",
    "不符合",
    "担心",
]


def is_demand_signal(text: str) -> bool:
    return any(keyword in text for keyword in SIGNAL_KEYWORDS)


def make_signal_id(message_id: str) -> str:
    return f"sig-{message_id}"


def extract_signals(messages: list[dict[str, str]], projects: list[dict[str, str]]) -> list[dict[str, str]]:
    project_by_id = {p["project_id"]: p for p in projects}
    signals: list[dict[str, str]] = []
    for message in messages:
        text = message.get("clean_text", "")
        if message.get("source_type") in {"wecom_chat", "wechat_chat"} and message.get("is_customer_message") != "1":
            continue
        if not is_demand_signal(text):
            continue
        project = project_by_id.get(message.get("project_id", ""), {})
        module = classify_module(text)
        requirement_type = classify_requirement_type(text)
        signals.append(
            {
                "signal_id": make_signal_id(message["message_id"]),
                "message_id": message["message_id"],
                "project_id": message.get("project_id", ""),
                "project_name": project.get("project_name", ""),
                "customer_name": project.get("customer_name") or message.get("customer_name", ""),
                "customer_type": project.get("customer_type", ""),
                "deal_amount": project.get("deal_amount", "0"),
                "product_module": module,
                "requirement_type": requirement_type,
                "quote": text,
                "speaker": message.get("sender_name", ""),
                "speaker_role": message.get("sender_role", ""),
                "source_type": message.get("source_type", ""),
                "source_file": message.get("source_file", ""),
                "message_time": message.get("message_time", ""),
            }
        )
    return signals
