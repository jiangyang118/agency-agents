from __future__ import annotations

import re
from pathlib import Path

from clean.pii_redaction import redact_pii


CHAT_LINE = re.compile(r"^\[(?P<time>[^\]]+)\]\s*(?P<speaker>[^:：]+)[：:]\s*(?P<text>.*)$")


def infer_sender_role(speaker: str) -> str:
    if any(token in speaker for token in ["客户", "校长", "主任", "经理", "负责人", "食堂"]):
        if "后勤" in speaker:
            return "客户后勤负责人"
        if "信息化" in speaker:
            return "客户信息化负责人"
        if "财务" in speaker:
            return "客户财务人员"
        return "客户使用人"
    if "销售" in speaker:
        return "销售"
    if "售前" in speaker:
        return "售前"
    if "交付" in speaker or "项目经理" in speaker:
        return "交付"
    if "售后" in speaker:
        return "售后"
    if "研发" in speaker:
        return "研发"
    return "未知"


def infer_project_id(text: str, projects: list[dict[str, str]]) -> str:
    for project in projects:
        if project.get("project_name") and project["project_name"] in text:
            return project["project_id"]
        if project.get("customer_name") and project["customer_name"] in text:
            return project["project_id"]
    return ""


def parse_chat_file(path: Path, source_type: str, projects: list[dict[str, str]]) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        match = CHAT_LINE.match(line)
        if match:
            speaker = match.group("speaker").strip()
            raw_text = match.group("text").strip()
            message_time = match.group("time").strip()
        else:
            speaker = "未知"
            raw_text = line
            message_time = ""
        clean_text = redact_pii(raw_text)
        role = infer_sender_role(speaker)
        messages.append(
            {
                "message_id": f"{path.stem}-{idx}",
                "source_type": source_type,
                "source_file": str(path),
                "project_id": infer_project_id(f"{path.name} {raw_text}", projects),
                "customer_name": "",
                "sender_name": speaker,
                "sender_role": role,
                "message_time": message_time,
                "message_text": raw_text,
                "clean_text": clean_text,
                "is_customer_message": "1" if role.startswith("客户") else "0",
            }
        )
    return messages


def read_chat_dir(inbox_dir: Path, source_type: str, projects: list[dict[str, str]]) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    for path in sorted(inbox_dir.glob("*")):
        if path.suffix.lower() in {".txt", ".md"}:
            messages.extend(parse_chat_file(path, source_type, projects))
    return messages
