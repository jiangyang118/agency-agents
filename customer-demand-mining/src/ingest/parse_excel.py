from __future__ import annotations

import csv
from pathlib import Path

from clean.pii_redaction import redact_pii
from ingest.parse_chat_text import infer_project_id


def read_after_sales(inbox_dir: Path, projects: list[dict[str, str]]) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    for path in sorted(inbox_dir.glob("*")):
        if path.suffix.lower() == ".csv":
            with path.open("r", encoding="utf-8-sig", newline="") as f:
                for idx, row in enumerate(csv.DictReader(f), start=1):
                    text = row.get("issue_text", "") or ""
                    project_id = infer_project_id(f"{row.get('project_name','')} {row.get('customer_name','')} {text}", projects)
                    messages.append(
                        {
                            "message_id": f"{path.stem}-{idx}",
                            "source_type": "after_sales",
                            "source_file": str(path),
                            "project_id": project_id,
                            "customer_name": row.get("customer_name", ""),
                            "sender_name": row.get("owner", "售后记录"),
                            "sender_role": "售后",
                            "message_time": row.get("issue_time", ""),
                            "message_text": text,
                            "clean_text": redact_pii(text),
                            "is_customer_message": "0",
                        }
                    )
        elif path.suffix.lower() == ".xlsx":
            try:
                from openpyxl import load_workbook
            except Exception:
                continue
            wb = load_workbook(path, read_only=True, data_only=True)
            ws = wb.active
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                continue
            headers = [str(v or "").strip() for v in rows[0]]
            for idx, values in enumerate(rows[1:], start=1):
                row = {headers[i]: str(v or "").strip() for i, v in enumerate(values) if i < len(headers)}
                text = row.get("issue_text") or row.get("问题") or row.get("反馈") or ""
                if not text:
                    continue
                messages.append(
                    {
                        "message_id": f"{path.stem}-{idx}",
                        "source_type": "after_sales",
                        "source_file": str(path),
                        "project_id": infer_project_id(f"{row.get('project_name','')} {row.get('customer_name','')} {text}", projects),
                        "customer_name": row.get("customer_name", ""),
                        "sender_name": row.get("owner", "售后记录"),
                        "sender_role": "售后",
                        "message_time": row.get("issue_time", ""),
                        "message_text": text,
                        "clean_text": redact_pii(text),
                        "is_customer_message": "0",
                    }
                )
    return messages
