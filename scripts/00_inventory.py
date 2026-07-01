#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import OUTPUT_DIR, PRIORITY_PATHS, PROJECT_ROOT, SOURCE_FILES, SOURCE_ROOT  # noqa: E402
from src.io_utils import write_json, write_markdown  # noqa: E402


def file_inventory(path: Path) -> dict:
    info = {
        "path": str(path),
        "exists": path.exists(),
        "type": "directory" if path.is_dir() else path.suffix.lower().lstrip("."),
        "rows": None,
        "columns": None,
        "fields": [],
        "sheets": {},
        "null_top": {},
        "duplicate_rows": None,
        "notes": [],
    }
    if not path.exists():
        return info
    try:
        if path.suffix.lower() == ".csv":
            df = pd.read_csv(path)
            fill_table_info(info, df)
        elif path.suffix.lower() in {".xlsx", ".xls"}:
            xls = pd.ExcelFile(path)
            for sheet in xls.sheet_names:
                df = pd.read_excel(path, sheet_name=sheet)
                info["sheets"][sheet] = {
                    "rows": int(len(df)),
                    "columns": int(len(df.columns)),
                    "fields": [str(c) for c in df.columns],
                    "null_top": {str(k): int(v) for k, v in df.isna().sum().sort_values(ascending=False).head(10).items()},
                    "duplicate_rows": int(df.duplicated().sum()),
                }
        elif path.suffix.lower() == ".json":
            data = json.loads(path.read_text(encoding="utf-8"))
            info["rows"] = len(data) if isinstance(data, list) else None
            info["fields"] = list(data[0].keys()) if isinstance(data, list) and data and isinstance(data[0], dict) else []
        elif path.suffix.lower() == ".md":
            info["rows"] = len(path.read_text(encoding="utf-8", errors="ignore").splitlines())
            info["columns"] = 1
    except Exception as exc:
        info["notes"].append(f"读取失败：{exc}")
    return info


def fill_table_info(info: dict, df: pd.DataFrame) -> None:
    info["rows"] = int(len(df))
    info["columns"] = int(len(df.columns))
    info["fields"] = [str(c) for c in df.columns]
    info["null_top"] = {str(k): int(v) for k, v in df.isna().sum().sort_values(ascending=False).head(15).items()}
    info["duplicate_rows"] = int(df.duplicated().sum())
    amount_cols = [c for c in df.columns if any(k in str(c).lower() for k in ["amount", "金额", "预算", "中标"])]
    date_cols = [c for c in df.columns if any(k in str(c).lower() for k in ["date", "日期", "时间"])]
    if amount_cols:
        info["notes"].append(f"金额相关字段：{', '.join(map(str, amount_cols[:10]))}")
    if date_cols:
        info["notes"].append(f"日期相关字段：{', '.join(map(str, date_cols[:10]))}")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    priority_results = []
    for rel in PRIORITY_PATHS:
        root_path = PROJECT_ROOT / rel
        fallback = SOURCE_ROOT / rel
        item = {
            "requested_path": str(root_path),
            "requested_exists": root_path.exists(),
            "fallback_path": str(fallback),
            "fallback_exists": fallback.exists(),
        }
        priority_results.append(item)
    source_results = {name: file_inventory(path) for name, path in SOURCE_FILES.items()}
    inventory = {"priority_paths": priority_results, "source_files": source_results}
    write_json(inventory, OUTPUT_DIR / "data_inventory.json")
    lines = ["# 项目数据盘点", "", "## 优先检查路径", ""]
    for item in priority_results:
        status = "FOUND" if item["requested_exists"] else "MISSING"
        fallback = "；发现交付目录同名路径" if item["fallback_exists"] else ""
        lines.append(f"- `{item['requested_path']}`：{status}{fallback}")
    lines.extend(["", "## 核心数据文件", ""])
    for name, info in source_results.items():
        if not info["exists"]:
            lines.append(f"### {name}\n\n- 路径：`{info['path']}`\n- 状态：缺失\n")
            continue
        lines.append(f"### {name}")
        lines.append(f"- 路径：`{info['path']}`")
        if info["sheets"]:
            lines.append(f"- 工作表数：{len(info['sheets'])}")
            for sheet, s_info in list(info["sheets"].items())[:8]:
                lines.append(f"  - `{sheet}`：{s_info['rows']} 行，{s_info['columns']} 列；字段：{', '.join(s_info['fields'][:20])}")
        else:
            lines.append(f"- 规模：{info['rows']} 行，{info['columns']} 列")
            lines.append(f"- 字段：{', '.join(info['fields'][:80])}")
            lines.append(f"- 重复行：{info['duplicate_rows']}")
            if info["null_top"]:
                lines.append(f"- 空值最多字段：{info['null_top']}")
            if info["notes"]:
                lines.append(f"- 备注：{'；'.join(info['notes'])}")
        lines.append("")
    write_markdown("\n".join(lines), OUTPUT_DIR / "data_inventory.md")


if __name__ == "__main__":
    main()
