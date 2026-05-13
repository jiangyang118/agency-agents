from __future__ import annotations

import csv
from pathlib import Path


BACKLOG_FIELDS = [
    "功能名称",
    "需求来源",
    "目标客户",
    "解决痛点",
    "核心功能点",
    "商业价值",
    "研发优先级",
    "建议版本",
    "证据链接",
]


def write_backlog(requirements: list[dict[str, object]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=BACKLOG_FIELDS)
        writer.writeheader()
        for requirement in requirements:
            if str(requirement.get("priority_level")) not in {"P0", "P1", "P2"}:
                continue
            writer.writerow(
                {
                    "功能名称": requirement.get("requirement_title", ""),
                    "需求来源": requirement.get("related_projects", ""),
                    "目标客户": requirement.get("customer_type", ""),
                    "解决痛点": requirement.get("pain_point", ""),
                    "核心功能点": requirement.get("requirement_summary", ""),
                    "商业价值": requirement.get("commercial_value", ""),
                    "研发优先级": requirement.get("priority_level", ""),
                    "建议版本": "V1.0 进入产品评审" if requirement.get("priority_level") in {"P0", "P1"} else "持续观察",
                    "证据链接": requirement.get("evidence_quotes", ""),
                }
            )
