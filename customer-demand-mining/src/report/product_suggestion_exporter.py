from __future__ import annotations

import csv
from pathlib import Path


FIELDS = [
    "suggestion_id",
    "suggestion_title",
    "background",
    "target_customers",
    "solved_pain_points",
    "function_description",
    "core_features",
    "data_value",
    "commercial_value",
    "priority",
    "version_plan",
    "related_requirement_ids",
]


def write_product_suggestions(requirements: list[dict[str, object]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for idx, requirement in enumerate(requirements, start=1):
            if str(requirement.get("priority_level")) not in {"P0", "P1", "P2"}:
                continue
            writer.writerow(
                {
                    "suggestion_id": f"sug-{idx:04d}",
                    "suggestion_title": requirement.get("requirement_title", ""),
                    "background": requirement.get("evidence_quotes", ""),
                    "target_customers": requirement.get("customer_type", ""),
                    "solved_pain_points": requirement.get("pain_point", ""),
                    "function_description": requirement.get("requirement_summary", ""),
                    "core_features": requirement.get("product_module", ""),
                    "data_value": requirement.get("business_scenario", ""),
                    "commercial_value": requirement.get("commercial_value", ""),
                    "priority": requirement.get("priority_level", ""),
                    "version_plan": "V1.0 产品评审" if requirement.get("priority_level") in {"P0", "P1"} else "持续观察",
                    "related_requirement_ids": requirement.get("requirement_id", ""),
                }
            )
