#!/usr/bin/env python3
"""Build case analysis workbook for Haidian school food-safety project and Yangguang Zhiyuan tenders."""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
DELIVERABLE_ROOT = WORKSPACE_ROOT / "deliverables" / "latest"
TRACE_REF_ROOT = DELIVERABLE_ROOT / "trace" / "user_reference_files"
HAIDIAN_FILE = TRACE_REF_ROOT / "【2025】海淀区校园食安项目.xlsx"
YANGGUANG_FILE = TRACE_REF_ROOT / "阳光智园科技有限公司.xlsx"
OUTPUT_RUN_ROOT = WORKSPACE_ROOT / "runs" / "school_food_safety_case_analysis"


CLUSTER_RULES = [
    ("监管平台/多端协同", ["教委", "教育局", "监管端", "学校端", "供应商端", "家长端", "移动端", "H5", "监管"]),
    ("学校食安日常管理", ["晨检", "健康证", "消毒", "留样", "陪餐", "废弃物", "卫生检查", "培训", "日志"]),
    ("明厨亮灶/视频AI", ["明厨亮灶", "摄像", "视频", "回放", "快照", "AI", "行为分析", "未戴", "吸烟", "鼠患", "算法"]),
    ("采购进销存/库房", ["采购", "入库", "出库", "盘点", "库存", "库房", "供应商", "配送", "验收", "价格", "订单"]),
    ("营养食谱/带量菜谱", ["营养", "食谱", "菜谱", "带量", "食材", "营养素", "家长评价", "食谱评分"]),
    ("物联网设备接入", ["物联网", "传感", "网关", "汇聚", "接口", "API", "设备接入", "IPv6", "联动", "智控"]),
    ("硬件基础设施", ["摄像机", "交换机", "硬盘录像机", "硬盘", "路由器", "机柜", "插排", "服务器", "终端", "网关"]),
    ("实施交付/资质评分", ["评分", "业绩", "证书", "截图", "检测报告", "CMA", "合同", "实施", "验收", "付款"]),
]


def now_shanghai() -> dt.datetime:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))


def clean(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"[ \t]+", " ", str(value).replace("\r", "\n")).strip()


def compact(value: str) -> str:
    return re.sub(r"\s+", "", value)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def rows_from_sheet(path: Path) -> dict[str, list[list[str]]]:
    wb = load_workbook(path, read_only=True, data_only=True)
    out: dict[str, list[list[str]]] = {}
    for ws in wb.worksheets:
        rows = []
        for row in ws.iter_rows(values_only=True):
            vals = [clean(v) for v in row]
            while vals and vals[-1] == "":
                vals.pop()
            rows.append(vals)
        out[ws.title] = rows
    return out


def amount_from_sheet_name(name: str) -> str:
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*万", name)
    return match.group(1) if match else ""


def classify(text: str) -> str:
    hits = []
    normalized = compact(text)
    for cluster, terms in CLUSTER_RULES:
        if any(compact(term) in normalized for term in terms):
            hits.append(cluster)
    return "；".join(hits) if hits else "未分类"


def item_type(name: str, params: str) -> str:
    text = name + "\n" + params
    if any(term in text for term in ["系统", "平台", "软件", "H5", "端", "应用"]):
        if not any(term in name for term in ["摄像机", "交换机", "硬盘", "终端", "网关", "路由器", "机柜", "传感"]):
            return "软件/平台"
    if any(term in text for term in ["摄像机", "交换机", "硬盘录像机", "硬盘", "终端", "网关", "路由器", "机柜", "传感", "插排", "服务器"]):
        return "硬件/设备"
    if any(term in text for term in ["实施", "安装", "运维", "服务"]):
        return "实施/服务"
    return "其他"


def extract_haidian_product_list(rows_by_sheet: dict[str, list[list[str]]]) -> list[dict[str, Any]]:
    rows = rows_by_sheet.get("产品清单-1800万元", [])
    out = []
    for row in rows[1:]:
        if len(row) < 12 or not row[0]:
            continue
        name = row[1]
        params = row[2]
        out.append(
            {
                "source_sheet": "产品清单-1800万元",
                "seq": row[0],
                "item_name": name,
                "item_type": item_type(name, params),
                "cluster": classify(name + params),
                "manufacturer": row[3],
                "brand": row[7],
                "model": row[8],
                "unit_price_yuan": row[9],
                "quantity": row[10],
                "amount_yuan": row[11],
                "key_parameters": params[:1400],
            }
        )
    return out


def extract_haidian_package_items(rows_by_sheet: dict[str, list[list[str]]]) -> list[dict[str, Any]]:
    rows = rows_by_sheet.get("3包-2000万元", [])
    out = []
    for idx, row in enumerate(rows, start=1):
        text = " ".join(cell for cell in row if cell)
        if idx <= 2 or len(text) < 8:
            continue
        name = ""
        params = ""
        amount = ""
        qty = ""
        brand_model = ""
        if len(row) >= 11 and row[5]:
            name = row[5]
            brand_model = row[6] if len(row) > 6 else ""
            amount = row[9] if len(row) > 9 else ""
            qty = row[8] if len(row) > 8 else ""
            params = row[10] if len(row) > 10 else text
        elif len(row) >= 2:
            name = row[1] if len(row) > 1 else row[0]
            params = text
        if not name or name in {"设备名称", "货物名称"}:
            continue
        out.append(
            {
                "source_sheet": "3包-2000万元",
                "seq": str(idx),
                "item_name": name,
                "item_type": item_type(name, params),
                "cluster": classify(name + params),
                "manufacturer": "",
                "brand": brand_model.split("/")[0].strip() if "/" in brand_model else "",
                "model": brand_model,
                "unit_price_yuan": "",
                "quantity": qty,
                "amount_yuan": amount,
                "key_parameters": params[:1400],
            }
        )
    return out


def extract_haidian_software(rows_by_sheet: dict[str, list[list[str]]]) -> list[dict[str, str]]:
    rows = rows_by_sheet.get("软件端详细技术参数表-1800万元", [])
    out = []
    current_section = ""
    current_module = ""
    for idx, row in enumerate(rows, start=1):
        vals = row + ["", "", ""]
        if vals[0] and not vals[1] and not vals[2] and any(ch in vals[0] for ch in ["一", "二", "三", "四", "五", "六"]):
            current_section = vals[0]
            continue
        if vals[1] and vals[1] != "功能模块":
            current_module = vals[1]
        requirement = vals[2] or (vals[1] if not vals[2] and len(vals[1]) > 20 else "")
        if requirement and "功能要求" not in requirement:
            out.append(
                {
                    "source_sheet": "软件端详细技术参数表-1800万元",
                    "row_no": str(idx),
                    "section": current_section,
                    "module": current_module,
                    "cluster": classify(current_section + current_module + requirement),
                    "requirement": requirement[:1800],
                    "bid_key_signal": infer_bid_signal(requirement),
                }
            )
    return out


def infer_bid_signal(text: str) -> str:
    signals = []
    if "▲" in text:
        signals.append("带▲关键条款")
    if "截图" in text:
        signals.append("要求系统截图")
    if "加盖" in text:
        signals.append("要求盖章证明")
    if "检测报告" in text or "CMA" in text:
        signals.append("要求检测报告/CMA")
    if "自动" in text or "智能" in text or "AI" in text:
        signals.append("强调自动化/智能化")
    if "导出" in text or "报表" in text:
        signals.append("强调台账报表")
    return "；".join(signals)


def extract_score_rows(rows_by_sheet: dict[str, list[list[str]]]) -> list[dict[str, str]]:
    out = []
    for sheet in ["评分标准-1800万元", "3个包的评分表"]:
        for idx, row in enumerate(rows_by_sheet.get(sheet, []), start=1):
            text = " ".join(cell for cell in row if cell)
            if idx == 1 or len(text) < 6:
                continue
            out.append(
                {
                    "source_sheet": sheet,
                    "row_no": str(idx),
                    "factor": row[1] if len(row) > 1 else row[0],
                    "score": row[2] if len(row) > 2 else "",
                    "key_requirement": text[:1600],
                    "cluster": classify(text),
                }
            )
    return out


def extract_competitor_rows(rows_by_sheet: dict[str, list[list[str]]], product_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    counter = defaultdict(lambda: {"amount": 0.0, "items": 0, "brands": Counter(), "examples": []})
    for row in product_rows:
        manufacturer = row.get("manufacturer", "")
        if not manufacturer:
            continue
        try:
            amount = float(str(row.get("amount_yuan", "")).replace(",", ""))
        except ValueError:
            amount = 0.0
        counter[manufacturer]["amount"] += amount
        counter[manufacturer]["items"] += 1
        if row.get("brand"):
            counter[manufacturer]["brands"][row["brand"]] += 1
        if len(counter[manufacturer]["examples"]) < 5:
            counter[manufacturer]["examples"].append(row.get("item_name", ""))
    out = []
    for company, data in sorted(counter.items(), key=lambda kv: kv[1]["amount"], reverse=True):
        out.append(
            {
                "company": company,
                "role": "制造商/品牌方",
                "amount_yuan": round(data["amount"], 2),
                "item_count": data["items"],
                "brands": "；".join(k for k, _ in data["brands"].most_common()),
                "example_items": "；".join(data["examples"]),
                "source": "海淀产品清单/三包清单",
            }
        )
    analysis_text = "\n".join(" ".join(cell for cell in row if cell) for row in rows_by_sheet.get("3家中标厨具商分析", []))
    for name in ["北京龙华顺成", "金丽厨", "中天白云", "正元智慧", "鼎合思锐", "海康威视"]:
        if name in analysis_text and not any(row["company"].startswith(name) for row in out):
            out.append(
                {
                    "company": name,
                    "role": "中标/竞品线索",
                    "amount_yuan": "",
                    "item_count": "",
                    "brands": "",
                    "example_items": "",
                    "source": "3家中标厨具商分析/文本线索",
                }
            )
    return out


def extract_haidian_differences(rows_by_sheet: dict[str, list[list[str]]]) -> list[dict[str, str]]:
    rows = rows_by_sheet.get("我方产品差异性", [])
    out = []
    for row in rows[1:]:
        vals = row + ["", "", "", "", "", ""]
        if not vals[0]:
            continue
        out.append(
            {
                "module_domain": vals[0],
                "bid_baseline": vals[1],
                "our_status": vals[2],
                "gap_eval": vals[3],
                "recommended_action": vals[4],
                "priority": vals[5],
                "cluster": classify(vals[0] + vals[1] + vals[4]),
            }
        )
    return out


def extract_yangguang_projects(rows_by_sheet: dict[str, list[list[str]]]) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    projects = []
    functions = []
    for sheet, rows in rows_by_sheet.items():
        amount = amount_from_sheet_name(sheet)
        text_blob = "\n".join(" | ".join(cell for cell in row if cell) for row in rows if any(row))
        cluster_counter = Counter()
        module_counter = Counter()
        for idx, row in enumerate(rows, start=1):
            cells = [cell for cell in row if cell]
            if not cells:
                continue
            row_text = " | ".join(cells)
            cluster = classify(row_text)
            if cluster != "未分类":
                for c in cluster.split("；"):
                    cluster_counter[c] += 1
            module = infer_module_name(row)
            if module:
                module_counter[module] += 1
            if len(row_text) >= 20 and (cluster != "未分类" or any(term in row_text for term in ["系统", "平台", "管理", "支持", "食谱", "采购", "留样", "晨检"])):
                functions.append(
                    {
                        "project": sheet,
                        "amount_wan": amount,
                        "row_no": str(idx),
                        "module": module,
                        "cluster": cluster,
                        "requirement_text": row_text[:1600],
                    }
                )
        projects.append(
            {
                "project": sheet,
                "amount_wan": amount,
                "row_count": len(rows),
                "function_rows": sum(cluster_counter.values()),
                "top_clusters": "；".join(f"{k}({v})" for k, v in cluster_counter.most_common(6)),
                "top_modules": "；".join(f"{k}({v})" for k, v in module_counter.most_common(8)),
                "product_shape": infer_product_shape(text_blob),
            }
        )
    return projects, functions


def infer_module_name(row: list[str]) -> str:
    for cell in row[:3]:
        value = clean(cell).replace("\n", "")
        if 2 <= len(value) <= 40 and any(term in value for term in ["管理", "系统", "平台", "首页", "报表", "采购", "库存", "食谱", "留样", "晨检", "明厨", "消毒"]):
            return value
    return ""


def infer_product_shape(text: str) -> str:
    parts = []
    if "膳食经费" in text:
        parts.append("膳食经费管理")
    if "食材集采" in text or "采购" in text:
        parts.append("食材集采/采购")
    if "营养" in text or "食谱" in text:
        parts.append("营养食谱")
    if "食品安全智慧管理云平台" in text or "食安" in text:
        parts.append("食安监管")
    if "明厨亮灶" in text or "摄像" in text or "AI" in text:
        parts.append("明厨亮灶/AI巡检")
    if "留样" in text or "晨检" in text or "消毒" in text:
        parts.append("日常台账")
    return " + ".join(parts) if parts else "资料不足，需人工复核"


def build_cluster_summary(haidian_items, haidian_software, yangguang_functions) -> list[dict[str, Any]]:
    cluster_data = defaultdict(lambda: {"haidian_items": 0, "haidian_software": 0, "yangguang_rows": 0, "examples": []})
    for row in haidian_items:
        for cluster in row["cluster"].split("；"):
            if not cluster or cluster == "未分类":
                continue
            cluster_data[cluster]["haidian_items"] += 1
            if len(cluster_data[cluster]["examples"]) < 5:
                cluster_data[cluster]["examples"].append(row["item_name"])
    for row in haidian_software:
        for cluster in row["cluster"].split("；"):
            if not cluster or cluster == "未分类":
                continue
            cluster_data[cluster]["haidian_software"] += 1
            if len(cluster_data[cluster]["examples"]) < 5:
                cluster_data[cluster]["examples"].append(row["module"])
    for row in yangguang_functions:
        for cluster in row["cluster"].split("；"):
            if not cluster or cluster == "未分类":
                continue
            cluster_data[cluster]["yangguang_rows"] += 1
            if len(cluster_data[cluster]["examples"]) < 5:
                cluster_data[cluster]["examples"].append(row["module"] or row["project"])
    out = []
    for cluster, data in sorted(cluster_data.items(), key=lambda kv: kv[1]["haidian_items"] + kv[1]["haidian_software"] + kv[1]["yangguang_rows"], reverse=True):
        out.append(
            {
                "cluster": cluster,
                "haidian_item_count": data["haidian_items"],
                "haidian_software_rows": data["haidian_software"],
                "yangguang_function_rows": data["yangguang_rows"],
                "product_shape": cluster_product_shape(cluster),
                "example_terms": "；".join(dict.fromkeys(data["examples"])),
            }
        )
    return out


def cluster_product_shape(cluster: str) -> str:
    mapping = {
        "监管平台/多端协同": "教育局/教委监管端 + 学校端 + 供应商/家长/移动端，多角色协同和数据上报。",
        "学校食安日常管理": "把晨检、消毒、留样、陪餐、废弃物、卫生检查做成学校日常台账和待办闭环。",
        "明厨亮灶/视频AI": "摄像头/NVR/AI算法终端识别后厨违规行为，形成抓拍、预警、处理和监管报表。",
        "采购进销存/库房": "商品库、供应商、采购计划、订单、配送验收、入出库、盘点、价格分析。",
        "营养食谱/带量菜谱": "食谱/菜谱、营养素分析、带量计算、采购计划、家长评价和营养报表。",
        "物联网设备接入": "传感器、网关、接口、设备联动、温湿度/燃气/烟雾/电器状态采集。",
        "硬件基础设施": "摄像机、交换机、NVR、硬盘、网关、路由器、机柜等学校现场部署底座。",
        "实施交付/资质评分": "资质证书、软件著作权、业绩、检测报告、截图证明、实施方案构成投标门槛。",
    }
    return mapping.get(cluster, "")


def build_key_findings(haidian_items, haidian_software, score_rows, competitors, yangguang_projects, cluster_rows) -> list[dict[str, str]]:
    total_amount = 0.0
    for row in haidian_items:
        try:
            total_amount += float(str(row.get("amount_yuan", "")).replace(",", ""))
        except ValueError:
            pass
    top_hw = [row for row in haidian_items if row["item_type"] == "硬件/设备"][:5]
    top_clusters = cluster_rows[:5]
    return [
        {
            "question": "海淀 4800 万级项目包含什么？",
            "answer": "不是单一食堂系统，而是“教委监管平台 + 学校端食安管理 + 视频AI + 物联网设备 + 学校现场基础硬件 + 三包厨具/晨检等硬件”的组合项目。",
            "evidence": f"已抽取海淀产品/设备 {len(haidian_items)} 项、软件功能要求 {len(haidian_software)} 行、评分/投标关键点 {len(score_rows)} 条；1800 万产品清单可计算金额约 {round(total_amount/10000, 2)} 万元。",
            "action": "后续按模块拆报价和能力差距，不能只按“智慧食堂软件”看这个项目。",
        },
        {
            "question": "关键硬件/设备是什么？",
            "answer": "核心现场硬件包括防油污摄像机、POE交换机、硬盘录像机、硬盘、行为分析算法终端、温湿度传感网关、物联网汇聚通讯机、路由器、机柜等。",
            "evidence": "；".join(row["item_name"] for row in top_hw),
            "action": "建立硬件参数库：分辨率/PoE/IPv6/NPU算力/CMA检测报告/联动能力是高频门槛。",
        },
        {
            "question": "竞品/相关公司有哪些？",
            "answer": "海淀项目涉及鼎合思锐、海康威视、正元智慧、灵孩科技、坚果智慧、TP-LINK、联唐科技等制造商/品牌方，厨具中标分析还出现北京龙华顺成、金丽厨、中天白云。",
            "evidence": "；".join(row["company"] for row in competitors[:10]),
            "action": "竞品库要分软件平台商、安防硬件商、物联网设备商、厨具集成商，不要混成一类。",
        },
        {
            "question": "阳光智园的产品到底长什么样？",
            "answer": "8 个项目显示其产品形态更偏“学校膳食经费/食材集采/营养食谱/食品安全智慧管理云平台”的教育局监管型产品，而不只是前厅消费结算。",
            "evidence": "；".join(f'{row['project']}={row['product_shape']}' for row in yangguang_projects[:8]),
            "action": "对阳光智园要按监管型校园食安平台聚类，重点看教育局端、学校端、供应商端、家长端和营养食谱能力。",
        },
        {
            "question": "最重要的聚类是什么？",
            "answer": "高频聚类集中在采购进销存/库房、学校食安日常管理、监管平台/多端协同、营养食谱/带量菜谱、明厨亮灶/视频AI。",
            "evidence": "；".join(f'{row['cluster']}({row['haidian_item_count'] + row['haidian_software_rows'] + row['yangguang_function_rows']})' for row in top_clusters),
            "action": "下一轮竞品分析按这些聚类建产品地图，每个聚类再下钻到功能、硬件、参数、评分条款、典型项目。",
        },
    ]


def append_sheet(wb: Workbook, title: str, rows: list[dict[str, Any]], columns: list[tuple[str, str]]) -> None:
    ws = wb.create_sheet(title[:31])
    keys = [key for key, _ in columns]
    ws.append([label for _, label in columns])
    for row in rows:
        ws.append([row.get(key, "") for key in keys])
    style_sheet(ws)


def style_sheet(ws) -> None:
    fill = PatternFill("solid", fgColor="1F4E78")
    font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    for col in range(1, ws.max_column + 1):
        letter = get_column_letter(col)
        max_len = 8
        for cell in ws[letter][:80]:
            value = str(cell.value or "")
            max_len = max(max_len, min(80, len(value)))
        ws.column_dimensions[letter].width = min(48, max(10, max_len * 1.15))


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})


def main() -> int:
    haidian = rows_from_sheet(HAIDIAN_FILE)
    yangguang = rows_from_sheet(YANGGUANG_FILE)
    haidian_items = extract_haidian_product_list(haidian) + extract_haidian_package_items(haidian)
    haidian_software = extract_haidian_software(haidian)
    score_rows = extract_score_rows(haidian)
    competitors = extract_competitor_rows(haidian, haidian_items)
    differences = extract_haidian_differences(haidian)
    yangguang_projects, yangguang_functions = extract_yangguang_projects(yangguang)
    cluster_rows = build_cluster_summary(haidian_items, haidian_software, yangguang_functions)
    findings = build_key_findings(haidian_items, haidian_software, score_rows, competitors, yangguang_projects, cluster_rows)

    run_id = now_shanghai().strftime("%Y%m%d-%H%M%S")
    out_root = OUTPUT_RUN_ROOT / run_id
    out_root.mkdir(parents=True, exist_ok=True)

    write_csv(out_root / "haidian_items.csv", haidian_items, list(haidian_items[0].keys()))
    write_csv(out_root / "haidian_software_requirements.csv", haidian_software, list(haidian_software[0].keys()))
    write_csv(out_root / "haidian_bid_key_points.csv", score_rows, list(score_rows[0].keys()))
    write_csv(out_root / "haidian_competitors.csv", competitors, list(competitors[0].keys()))
    write_csv(out_root / "haidian_gap_actions.csv", differences, list(differences[0].keys()))
    write_csv(out_root / "yangguang_projects.csv", yangguang_projects, list(yangguang_projects[0].keys()))
    write_csv(out_root / "yangguang_function_pool.csv", yangguang_functions, list(yangguang_functions[0].keys()))
    write_csv(out_root / "product_clusters.csv", cluster_rows, list(cluster_rows[0].keys()))
    write_csv(out_root / "key_findings.csv", findings, list(findings[0].keys()))

    wb = Workbook()
    wb.remove(wb.active)
    append_sheet(wb, "结论回答", findings, [("question", "问题"), ("answer", "回答"), ("evidence", "证据"), ("action", "下一步动作")])
    append_sheet(
        wb,
        "海淀项目软硬件清单",
        haidian_items,
        [
            ("source_sheet", "来源sheet"),
            ("seq", "序号"),
            ("item_name", "分项/设备"),
            ("item_type", "类型"),
            ("cluster", "聚类"),
            ("manufacturer", "制造商"),
            ("brand", "品牌"),
            ("model", "型号"),
            ("unit_price_yuan", "单价/万元或元"),
            ("quantity", "数量"),
            ("amount_yuan", "金额"),
            ("key_parameters", "关键参数"),
        ],
    )
    append_sheet(
        wb,
        "海淀软件功能要求",
        haidian_software,
        [
            ("section", "软件域"),
            ("module", "模块"),
            ("cluster", "聚类"),
            ("bid_key_signal", "投标信号"),
            ("requirement", "功能要求"),
            ("row_no", "原行号"),
        ],
    )
    append_sheet(
        wb,
        "海淀招投标关键点",
        score_rows,
        [("source_sheet", "来源sheet"), ("factor", "评分/因素"), ("score", "分值"), ("cluster", "聚类"), ("key_requirement", "关键条款"), ("row_no", "原行号")],
    )
    append_sheet(
        wb,
        "海淀竞品公司线索",
        competitors,
        [("company", "公司"), ("role", "角色"), ("amount_yuan", "金额"), ("item_count", "条目数"), ("brands", "品牌"), ("example_items", "样例产品"), ("source", "来源")],
    )
    append_sheet(
        wb,
        "我方差异与动作",
        differences,
        [
            ("priority", "优先级"),
            ("cluster", "聚类"),
            ("module_domain", "模块域"),
            ("bid_baseline", "投标基线"),
            ("our_status", "我方现状"),
            ("gap_eval", "差异评价"),
            ("recommended_action", "落地建议"),
        ],
    )
    append_sheet(
        wb,
        "阳光智园8项目概览",
        yangguang_projects,
        [
            ("project", "项目/sheet"),
            ("amount_wan", "金额万元"),
            ("row_count", "原始行数"),
            ("function_rows", "聚类命中数"),
            ("top_clusters", "高频聚类"),
            ("top_modules", "高频模块"),
            ("product_shape", "产品形态判断"),
        ],
    )
    append_sheet(
        wb,
        "阳光智园功能池",
        yangguang_functions,
        [("project", "项目"), ("amount_wan", "金额万元"), ("module", "模块"), ("cluster", "聚类"), ("requirement_text", "需求/参数文本"), ("row_no", "原行号")],
    )
    append_sheet(
        wb,
        "产品形态聚类",
        cluster_rows,
        [
            ("cluster", "聚类"),
            ("product_shape", "产品形态解释"),
            ("haidian_item_count", "海淀软硬件条目"),
            ("haidian_software_rows", "海淀软件功能行"),
            ("yangguang_function_rows", "阳光智园功能行"),
            ("example_terms", "样例"),
        ],
    )
    trace_rows = [
        {
            "source": "海淀区校园食安项目",
            "path": str(HAIDIAN_FILE),
            "sha256": sha256(HAIDIAN_FILE),
            "count": f"{len(haidian)} sheets; {len(haidian_items)} item rows; {len(haidian_software)} software rows",
        },
        {
            "source": "阳光智园科技有限公司",
            "path": str(YANGGUANG_FILE),
            "sha256": sha256(YANGGUANG_FILE),
            "count": f"{len(yangguang)} projects/sheets; {len(yangguang_functions)} function rows",
        },
    ]
    append_sheet(wb, "数据追溯", trace_rows, [("source", "来源"), ("path", "项目内路径"), ("sha256", "SHA256"), ("count", "抽取数量")])

    workbook_path = out_root / "校园食安项目与阳光智园标的深度分析_增强版.xlsx"
    wb.save(workbook_path)
    manifest = {
        "generated_at": now_shanghai().replace(microsecond=0).isoformat(),
        "haidian_file": str(HAIDIAN_FILE),
        "haidian_sha256": sha256(HAIDIAN_FILE),
        "yangguang_file": str(YANGGUANG_FILE),
        "yangguang_sha256": sha256(YANGGUANG_FILE),
        "haidian_item_rows": len(haidian_items),
        "haidian_software_rows": len(haidian_software),
        "haidian_score_rows": len(score_rows),
        "haidian_competitor_rows": len(competitors),
        "yangguang_project_count": len(yangguang_projects),
        "yangguang_function_rows": len(yangguang_functions),
        "cluster_rows": len(cluster_rows),
        "outputs": {
            "workbook": str(workbook_path),
            "run_dir": str(out_root),
        },
    }
    (out_root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
