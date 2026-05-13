from __future__ import annotations

import csv
import json
from pathlib import Path


PROJECT_FIELDS = [
    "project_name",
    "customer_name",
    "customer_type",
    "region",
    "deal_amount",
    "deal_date",
    "project_stage",
    "sales_owner",
    "delivery_owner",
    "modules_purchased",
    "competitors",
    "acceptance_requirements",
    "risk_level",
]


def _read_xlsx(path: Path) -> list[dict[str, str]]:
    try:
        from openpyxl import load_workbook
    except Exception as exc:  # pragma: no cover - depends on local runtime
        raise RuntimeError(f"openpyxl is required to read {path}") from exc

    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [str(v or "").strip() for v in rows[0]]
    out: list[dict[str, str]] = []
    for row in rows[1:]:
        item = {headers[i]: str(v or "").strip() for i, v in enumerate(row) if i < len(headers)}
        out.append(normalize_project(item))
    return out


def normalize_project(row: dict[str, str]) -> dict[str, str]:
    item = {field: str(row.get(field, "") or "").strip() for field in PROJECT_FIELDS}
    item["project_id"] = make_project_id(item.get("project_name", ""), item.get("customer_name", ""))
    return item


def make_project_id(project_name: str, customer_name: str) -> str:
    key = f"{project_name}-{customer_name}".strip("-") or "unknown-project"
    cleaned = "".join(ch if ch.isalnum() else "-" for ch in key.lower())
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    return cleaned.strip("-")[:80]


def read_project_tables(inbox_dir: Path) -> list[dict[str, str]]:
    projects: list[dict[str, str]] = []
    for path in sorted(inbox_dir.glob("*")):
        if path.suffix.lower() == ".csv":
            with path.open("r", encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    projects.append(normalize_project(row))
        elif path.suffix.lower() == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            rows = data if isinstance(data, list) else data.get("projects", [])
            projects.extend(normalize_project(row) for row in rows)
        elif path.suffix.lower() == ".xlsx":
            projects.extend(_read_xlsx(path))
    return projects
