from __future__ import annotations

import argparse
import csv
from pathlib import Path

from cluster.requirement_cluster import cluster_signals
from clean.deduplicate import dedupe_by_key
from extract.demand_signal_extractor import extract_signals
from ingest.parse_chat_text import read_chat_dir
from ingest.parse_excel import read_after_sales
from ingest.parse_markdown import read_markdown_notes
from ingest.parse_project_table import read_project_tables
from report.backlog_exporter import write_backlog
from report.product_suggestion_exporter import write_product_suggestions
from report.weekly_report_generator import write_requirement_pool, write_weekly_report
from score.priority_scorer import score_requirements


def write_rows(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields: list[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fields and key != "signals":
                fields.append(key)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def run(root: Path) -> dict[str, int]:
    inbox = root / "data" / "inbox"
    projects = read_project_tables(inbox / "project_table")
    messages = []
    messages.extend(read_chat_dir(inbox / "wecom_chat", "wecom_chat", projects))
    messages.extend(read_chat_dir(inbox / "wechat_chat", "wechat_chat", projects))
    messages.extend(read_markdown_notes(inbox / "meeting_notes", "meeting_notes", projects))
    messages.extend(read_after_sales(inbox / "after_sales", projects))
    messages = dedupe_by_key(messages, ["source_file", "message_id", "clean_text"])

    signals = extract_signals(messages, projects)
    requirements = score_requirements(cluster_signals(signals))
    requirements = sorted(requirements, key=lambda item: float(item.get("priority_score", 0)), reverse=True)

    write_rows(root / "data" / "processed" / "projects.csv", projects)
    write_rows(root / "data" / "processed" / "messages.csv", messages)
    write_rows(root / "data" / "processed" / "demand_signals.csv", signals)
    write_requirement_pool(requirements, root / "outputs" / "requirement_pool")
    write_weekly_report(requirements, messages, projects, root / "outputs" / "weekly_reports" / "weekly_product_report.md")
    write_backlog(requirements, root / "outputs" / "backlog" / "product_backlog.csv")
    write_product_suggestions(requirements, root / "outputs" / "product_suggestions" / "product_suggestions.csv")

    return {
        "projects": len(projects),
        "messages": len(messages),
        "signals": len(signals),
        "requirements": len(requirements),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the smart canteen customer demand mining MVP.")
    parser.add_argument("--root", default=Path(__file__).resolve().parents[1], type=Path)
    args = parser.parse_args()
    summary = run(args.root.resolve())
    for key, value in summary.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
