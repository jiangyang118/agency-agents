from __future__ import annotations

from pathlib import Path

from clean.pii_redaction import redact_pii
from ingest.parse_chat_text import infer_project_id


def read_markdown_notes(inbox_dir: Path, source_type: str, projects: list[dict[str, str]]) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    for path in sorted(inbox_dir.glob("*")):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        current_heading = ""
        for idx, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
            raw = line.strip()
            if raw.startswith("#"):
                current_heading = raw.lstrip("#").strip()
                continue
            text = raw.lstrip("- ").strip()
            if not text:
                continue
            messages.append(
                {
                    "message_id": f"{path.stem}-{idx}",
                    "source_type": source_type,
                    "source_file": str(path),
                    "project_id": infer_project_id(f"{path.name} {current_heading} {text}", projects),
                    "customer_name": "",
                    "sender_name": "会议纪要",
                    "sender_role": "交付",
                    "message_time": "",
                    "message_text": text,
                    "clean_text": redact_pii(text),
                    "is_customer_message": "0",
                }
            )
    return messages
