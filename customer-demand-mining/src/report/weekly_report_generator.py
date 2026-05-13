from __future__ import annotations

import csv
from pathlib import Path


POOL_FIELDS = [
    "需求标题",
    "需求描述",
    "客户类型",
    "涉及项目",
    "涉及客户数量",
    "涉及消息数量",
    "对应模块",
    "需求类型",
    "痛点",
    "业务场景",
    "客户原话",
    "证据来源",
    "优先级",
    "需求得分",
    "建议动作",
]


def requirement_to_row(requirement: dict[str, object]) -> dict[str, object]:
    signals = list(requirement.get("signals", []))
    sources = sorted({str(signal.get("source_file", "")) for signal in signals if signal.get("source_file")})
    return {
        "需求标题": requirement.get("requirement_title", ""),
        "需求描述": requirement.get("requirement_summary", ""),
        "客户类型": requirement.get("customer_type", ""),
        "涉及项目": requirement.get("related_projects", ""),
        "涉及客户数量": requirement.get("related_customer_count", ""),
        "涉及消息数量": requirement.get("related_message_count", ""),
        "对应模块": requirement.get("product_module", ""),
        "需求类型": requirement.get("requirement_type", ""),
        "痛点": requirement.get("pain_point", ""),
        "业务场景": requirement.get("business_scenario", ""),
        "客户原话": requirement.get("evidence_quotes", ""),
        "证据来源": "；".join(sources),
        "优先级": requirement.get("priority_level", ""),
        "需求得分": requirement.get("priority_score", ""),
        "建议动作": requirement.get("suggested_action", ""),
    }


def write_csv(rows: list[dict[str, object]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=POOL_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def write_xlsx(rows: list[dict[str, object]], output_path: Path) -> bool:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except Exception:
        return False

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "需求池"
    ws.append(POOL_FIELDS)
    fill = PatternFill("solid", fgColor="1F4E78")
    for cell in ws[1]:
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = fill
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    for row in rows:
        ws.append([row.get(field, "") for field in POOL_FIELDS])
    ws.freeze_panes = "A2"
    for col in range(1, len(POOL_FIELDS) + 1):
        ws.column_dimensions[ws.cell(1, col).column_letter].width = 22
    wb.save(output_path)
    return True


def write_requirement_pool(requirements: list[dict[str, object]], output_dir: Path) -> None:
    rows = [requirement_to_row(requirement) for requirement in requirements]
    write_csv(rows, output_dir / "requirement_pool.csv")
    write_xlsx(rows, output_dir / "requirement_pool.xlsx")


def write_weekly_report(requirements: list[dict[str, object]], messages: list[dict[str, str]], projects: list[dict[str, str]], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sorted_reqs = sorted(requirements, key=lambda item: float(item.get("priority_score", 0)), reverse=True)
    high = [r for r in sorted_reqs if r.get("priority_level") in {"P0", "P1"}]
    acceptance = [r for r in sorted_reqs if "验收" in str(r.get("evidence_quotes", ""))]
    competitor = [r for r in sorted_reqs if r.get("requirement_type") == "竞品对比" or "竞品" in str(r.get("evidence_quotes", "")) or "之前供应商" in str(r.get("evidence_quotes", ""))]
    delivery_cost = [r for r in sorted_reqs if any(k in str(r.get("evidence_quotes", "")) for k in ["手工", "每次都要", "人工", "重新整理"])]

    lines = [
        "# 智慧食堂客户需求洞察与产品迭代建议周报",
        "",
        "## 1. 本周数据概览",
        "",
        f"- 本周分析项目数：{len(projects)} 个",
        f"- 处理记录数：{len(messages)} 条",
        f"- 合并后有效需求：{len(requirements)} 条",
        f"- 高优先级需求：{len(high)} 条",
        f"- 验收阻塞需求：{len(acceptance)} 条",
        f"- 竞品相关需求：{len(competitor)} 条",
        "",
        "## 2. 高频客户需求 TOP10",
        "",
    ]
    for idx, req in enumerate(sorted_reqs[:10], start=1):
        lines.extend(
            [
                f"{idx}. {req.get('requirement_title')}（{req.get('priority_level')} / {req.get('priority_score')}）",
                f"   - 涉及客户数：{req.get('related_customer_count')}",
                f"   - 对应模块：{req.get('product_module')}",
                f"   - 典型原话：{req.get('evidence_quotes')}",
            ]
        )
    lines.extend(["", "## 3. 验收阻塞需求", ""])
    for req in acceptance[:5]:
        lines.append(f"- {req.get('requirement_title')}：{req.get('suggested_action')}")
    lines.extend(["", "## 4. 竞品相关需求", ""])
    for req in competitor[:5]:
        lines.append(f"- {req.get('requirement_title')}：{req.get('evidence_quotes')}")
    lines.extend(["", "## 5. 交付高成本需求", ""])
    for req in delivery_cost[:5]:
        lines.append(f"- {req.get('requirement_title')}：{req.get('pain_point')}")
    lines.extend(["", "## 6. 产品研发建议", ""])
    for req in high[:5]:
        lines.extend(
            [
                f"### {req.get('requirement_title')}",
                "",
                f"- 背景依据：{req.get('evidence_quotes')}",
                f"- 目标客户：{req.get('customer_type')}",
                f"- 解决痛点：{req.get('pain_point')}",
                f"- 核心功能：{req.get('requirement_summary')}",
                f"- 商业价值：{req.get('commercial_value')}",
                f"- 研发优先级：{req.get('priority_level')}",
                f"- 建议动作：{req.get('suggested_action')}",
                "",
            ]
        )
    lines.extend(["## 7. 需人工确认的问题", "", "- 未关联项目的聊天片段需要人工补 project_id。", "- P0/P1 需求进入产品评审前需要销售和交付复核。"])
    output_path.write_text("\n".join(lines), encoding="utf-8")
