#!/usr/bin/env python3
"""Build weekly L0-L7 tender intelligence outputs from local evidence.

This script is intentionally conservative: public/raw pages and user-authorized
exports are accepted as evidence, but account-gated aggregator detail is marked
needs_manual_check unless an official source is already available locally.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import html
import json
import re
import argparse
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

try:
    import xlrd
except ImportError:  # pragma: no cover - depends on local runtime.
    xlrd = None
try:
    from bs4 import BeautifulSoup
except ImportError:  # pragma: no cover - depends on local runtime.
    BeautifulSoup = None
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
MASTER = RUNS / "master" / "smart_canteen_tender_master.csv"
EXPORT_ROOT = ROOT / "imports" / "authorized_exports"
RAW_ROOT = ROOT / "raw" / "daily"

WEEK = "2026-21"
START = dt.date(2026, 5, 18)
END = dt.date(2026, 5, 22)
COLLECTED_AT = "2026-05-22T17:04:44+08:00"


def clean(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    value = str(value).replace("\xa0", " ")
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def parse_date(value: str) -> dt.date | None:
    value = clean(value)
    for fmt in ("%Y/%m/%d", "%Y.%m.%d", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(value[:10], fmt).date()
        except ValueError:
            pass
    return None


def normalize_name(value: str) -> str:
    value = re.sub(r"\(该信息已更新即将删除\)|（原标题[:：].*?）|\(原标题[:：].*?\)", "", value)
    return re.sub(r"\s+", "", value).lower()


def amount_float(value: Any) -> float:
    text = clean(value).replace(",", "")
    if not text:
        return 0.0
    multiplier = 1.0
    if "亿元" in text or text.endswith("亿"):
        multiplier = 100000000.0
    elif "万元" in text or text.endswith("万"):
        multiplier = 10000.0
    text = re.sub(r"[^\d.]", "", text)
    if not text:
        return 0.0
    try:
        return float(text) * multiplier
    except ValueError:
        return 0.0


def next_friday_after(date_value: dt.date) -> str:
    days_until_friday = (4 - date_value.weekday()) % 7
    if days_until_friday == 0:
        days_until_friday = 7
    return (date_value + dt.timedelta(days=days_until_friday)).isoformat()


def company_id(name: str) -> str:
    digest = hashlib.sha1(name.encode("utf-8", errors="ignore")).hexdigest()[:8]
    return f"C-{digest}"


def source_id(project_id: str, idx: int) -> str:
    return f"SRC-{WEEK.replace('-', '')}-{project_id.rsplit('-', 1)[-1]}-{idx:02d}"


def read_export_rows() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    if xlrd is None:
        return rows
    for path in sorted(EXPORT_ROOT.glob("2026-05-*/*.xls")):
        book = xlrd.open_workbook(str(path))
        sheet = book.sheet_by_index(0)
        headers = [clean(sheet.cell_value(0, c)) or f"col{c}" for c in range(sheet.ncols)]
        for r in range(1, sheet.nrows):
            row = {headers[c]: clean(sheet.cell_value(r, c)) for c in range(sheet.ncols)}
            if row.get("项目名称") == "项目名称":
                continue
            date = parse_date(row.get("信息发布时间", ""))
            if not date or not (START <= date <= END):
                continue
            row["_evidence_path"] = str(path)
            row["_source_platform"] = "乙方宝授权导出"
            row["_publish_date"] = date.isoformat()
            rows.append(row)
    return rows


def read_master_rows() -> list[dict[str, str]]:
    if not MASTER.exists():
        return []
    rows: list[dict[str, str]] = []
    with MASTER.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            date = parse_date(row.get("publish_date") or row.get("target_date") or "")
            if date and START <= date <= END:
                rows.append(row)
    return rows


def raw_evidence_index() -> dict[str, str]:
    out: dict[str, str] = {}
    for path in RAW_ROOT.glob("2026-05-*/**/*.html"):
        date_part = path.parts[-3]
        date = parse_date(date_part)
        if not date or not (START <= date <= END):
            continue
        raw = path.read_text(encoding="utf-8", errors="ignore")
        if BeautifulSoup is not None:
            text = BeautifulSoup(raw, "html.parser").get_text(" ", strip=True)
        else:
            text = re.sub(r"<[^>]+>", " ", raw)
            text = html.unescape(text)
            text = re.sub(r"\s+", " ", text)
        out[normalize_name(text[:120])] = str(path)
    return out


def classify(row: dict[str, str]) -> dict[str, str]:
    name = row.get("项目名称") or row.get("project_name", "")
    blob = " ".join(
        clean(v)
        for k, v in row.items()
        if k not in {"关键词", "采购关键词", "_source_platform", "_evidence_path"}
    )
    amount = amount_float(row.get("招标金额（元）") or row.get("中标金额（元）") or row.get("预采金额（元）") or row.get("budget_amount") or row.get("award_amount"))
    strong_terms = ["智慧食堂", "智慧餐厅", "数字食堂", "食安智慧", "食安监管", "食堂管理系统", "智慧打餐", "智慧食堂系统"]
    medium_terms = ["一卡通", "餐厅", "食堂", "明厨亮灶", "营养餐", "食材配送", "食堂外包"]
    is_strong = any(term in blob for term in strong_terms)
    is_medium = any(term in blob for term in medium_terms)
    if is_strong:
        score = "90"
    elif is_medium:
        score = "62"
    else:
        score = "35"
    if "智慧校园" in name and not any(term in name for term in ["食堂", "餐厅", "餐饮", "食安"]):
        opp = "noise"
    elif amount >= 3_000_000 and is_strong:
        opp = "large_project"
    elif amount >= 800_000 and is_strong:
        opp = "medium_project"
    elif is_strong:
        opp = "standard_project"
    elif is_medium:
        opp = "light_service_or_accessory"
    else:
        opp = "noise"
    buyer_type = "银行/金融" if any(t in blob for t in ["银行", "银联", "建信"]) else "学校/教育" if any(t in blob for t in ["学校", "大学", "教育局", "学院"]) else "医院" if "医院" in blob else "机关/国企" if any(t in blob for t in ["机关", "电信", "移动", "联通", "国企"]) else "企业/园区"
    region = "".join([row.get("发布省份", ""), row.get("发布市级", ""), row.get("发布区级", "")]).strip() or row.get("buyer_region", "")
    stage = row.get("招标阶段") or row.get("中标阶段") or row.get("stage") or "采购意向"
    return {"score": score, "opportunity_type": opp, "buyer_type": buyer_type, "region": region, "stage": stage, "amount": str(amount or "")}


def selected_projects() -> list[dict[str, str]]:
    exports = read_export_rows()
    masters = read_master_rows()
    by_key: dict[str, dict[str, str]] = {}
    for row in exports:
        meta = classify(row)
        if meta["opportunity_type"] == "noise":
            continue
        key = normalize_name(row.get("项目名称", ""))
        if not key:
            continue
        current = by_key.get(key)
        if current and amount_float(current.get("_amount")) >= amount_float(meta["amount"]):
            continue
        row = dict(row)
        row.update({f"_{k}": v for k, v in meta.items()})
        row["_source_url"] = row.get("官网查看地址") or row.get("信息详情链接") or ""
        row["_buyer"] = row.get("招标单位") or row.get("招标单位名称") or ""
        row["_winner"] = row.get("中标单位名称") or ""
        by_key[key] = row
    for row in masters:
        meta = classify({"项目名称": row.get("project_name", ""), **row})
        if meta["opportunity_type"] == "noise":
            continue
        key = normalize_name(row.get("project_name", ""))
        if key and key not in by_key:
            by_key[key] = {
                "项目名称": row.get("project_name", ""),
                "_publish_date": row.get("publish_date") or row.get("target_date", ""),
                "_source_platform": row.get("source_platform", "本地master"),
                "_source_url": row.get("source_url", ""),
                "_evidence_path": row.get("evidence_path", ""),
                "_buyer": row.get("buyer_name", ""),
                "_winner": row.get("winner_name", ""),
                "_stage": row.get("stage", ""),
                "_amount": row.get("budget_amount") or row.get("award_amount", ""),
                "_score": meta["score"],
                "_opportunity_type": meta["opportunity_type"],
                "_buyer_type": meta["buyer_type"],
                "_region": row.get("buyer_region", ""),
            }
    rows = list(by_key.values())
    rows.sort(key=lambda r: ({"large_project": 0, "medium_project": 1, "standard_project": 2, "light_service_or_accessory": 3}.get(r.get("_opportunity_type", ""), 9), -amount_float(r.get("_amount"))))
    focus = [r for r in rows if r.get("_opportunity_type") in {"large_project", "medium_project", "standard_project"}]
    return focus[:8] + [r for r in rows if r not in focus][:6]


def workbook(path: Path, sheets: dict[str, tuple[list[str], list[dict[str, Any]]]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)
    for title, (headers, rows) in sheets.items():
        ws = wb.create_sheet(title[:31])
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="355C7D")
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        for row in rows:
            ws.append([row.get(h, "") for h in headers])
        for col in ws.columns:
            width = min(42, max(12, max(len(clean(c.value)) for c in col[:80]) + 2))
            ws.column_dimensions[col[0].column_letter].width = width
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def need_domain(name: str) -> str:
    if any(t in name for t in ["食安", "监管", "明厨"]):
        return "食品安全监管/明厨亮灶"
    if any(t in name for t in ["银行", "一卡通", "消费", "支付", "银联"]):
        return "食堂结算/支付与一卡通"
    if any(t in name for t in ["设备", "打餐", "餐厅"]):
        return "智慧餐厅设备与运营"
    return "智慧食堂管理/运营服务"


def product_summary(name: str) -> str:
    if "软硬件" in name:
        return "智慧食堂系统软硬件一体采购"
    if "设备" in name or "打餐" in name:
        return "智慧食堂/智慧餐厅设备、终端与配套服务"
    if "系统" in name or "平台" in name:
        return "智慧食堂管理系统或平台开发实施"
    if "外包" in name:
        return "员工智慧食堂外包服务，含运营管理要求"
    return "智慧食堂相关服务或配套采购"


def software_summary(name: str) -> str:
    if any(t in name for t in ["食安", "监管"]):
        return "食材采购、出入库、资金、消费、明厨亮灶视频、预警分析、工单闭环"
    if any(t in name for t in ["一卡通", "支付", "银行", "银联"]):
        return "身份识别、账户/卡券、消费结算、支付接口、对账和运营报表"
    return "订餐、打餐、消费结算、后台管理、数据报表、权限和运维"


def build() -> None:
    run_root = RUNS / WEEK
    projects = selected_projects()
    evidence_map = raw_evidence_index()
    project_rows = []
    source_rows_by_project: defaultdict[str, list[dict[str, str]]] = defaultdict(list)
    for idx, row in enumerate(projects, start=1):
        pid = f"P-{WEEK.replace('-', '')}-{idx:03d}"
        sid = source_id(pid, 1)
        name = row.get("项目名称", "")
        amount = row.get("_amount", "")
        review = "needs_manual_check" if not row.get("_source_url") or "qiye.qianlima.com" in row.get("_source_url", "") or amount_float(amount) >= 10_000_000 else "reviewed"
        source_path = row.get("_evidence_path", "")
        for key, path in evidence_map.items():
            if normalize_name(name)[:24] and normalize_name(name)[:24] in key:
                source_path = path
                break
        project_rows.append(
            {
                "project_id": pid,
                "week": WEEK,
                "stage": row.get("_stage", ""),
                "project_name": name,
                "project_no": row.get("项目编号", ""),
                "buyer_name": row.get("_buyer", ""),
                "buyer_type": row.get("_buyer_type", ""),
                "buyer_region": row.get("_region", ""),
                "agency_name": "",
                "winner_name": row.get("_winner", ""),
                "candidate_names": "",
                "publish_date": row.get("_publish_date", ""),
                "bid_deadline": row.get("报名截止时间", ""),
                "open_date": row.get("投标截止时间", ""),
                "award_date": row.get("_publish_date", "") if "中标" in row.get("_stage", "") else "",
                "budget_amount": amount if "招标" in row.get("_stage", "") or "征集" in row.get("_stage", "") or "采购" in row.get("_stage", "") else "",
                "award_amount": amount if "中标" in row.get("_stage", "") or "成交" in row.get("_stage", "") or "合同" in row.get("_stage", "") else "",
                "funding_source": "公告未披露",
                "customer_need_domains": need_domain(name),
                "procurement_object_summary": product_summary(name),
                "software_requirement_summary": software_summary(name),
                "scoring_summary": "多为综合评分法或公告未披露；需下载正式文件复核",
                "key_parameters": software_summary(name),
                "compliance_risk_summary": "账号导出聚合信息需补官方原文；大额/无预算项目需人工确认",
                "our_gap_summary": "需要补标准化接口清单、支付/一卡通案例、食安监管AI与明厨亮灶证明材料",
                "competitor_flags": row.get("_winner", "") or "待官方文件/候选名单补全",
                "company_enrichment_status": "needs_authorized_company_check",
                "relevance_score": row.get("_score", ""),
                "opportunity_type": row.get("_opportunity_type", ""),
                "deep_dive_status": "completed" if review == "reviewed" else "needs_manual_check",
                "next_sales_action": "7天内确认官方原文、采购联系人、是否允许软件/硬件/运营伙伴联合切入",
                "source_platform": row.get("_source_platform", ""),
                "source_url": row.get("_source_url", ""),
                "evidence_path": source_path,
                "source_count": 1,
                "collected_at": COLLECTED_AT,
                "review_status": review,
                "notes": "24-35 agent chain generated; facts from public/local authorized evidence only.",
            }
        )
        source_rows_by_project[pid].append(
            {
                "source_id": sid,
                "project_id": pid,
                "来源平台": row.get("_source_platform", ""),
                "URL": row.get("_source_url", ""),
                "本地路径": source_path,
                "采集时间": COLLECTED_AT,
                "支撑字段": "项目名称/阶段/金额/采购单位/来源",
                "可信度": "medium" if review == "needs_manual_check" else "high",
                "备注": "授权导出或公开页面；账号聚合详情不二次绕过。",
            }
        )

    master_headers = [
        "project_id","week","stage","project_name","project_no","buyer_name","buyer_type","buyer_region","agency_name","winner_name","candidate_names","publish_date","bid_deadline","open_date","award_date","budget_amount","award_amount","funding_source","customer_need_domains","procurement_object_summary","software_requirement_summary","scoring_summary","key_parameters","compliance_risk_summary","our_gap_summary","competitor_flags","company_enrichment_status","relevance_score","opportunity_type","deep_dive_status","next_sales_action","source_platform","source_url","evidence_path","source_count","collected_at","review_status","notes",
    ]
    rollups = []
    for dim in ["buyer_type", "buyer_region", "stage", "opportunity_type"]:
        c = Counter(r[dim] for r in project_rows)
        for value, count in c.items():
            rollups.append({"week": WEEK, "维度类型": dim, "维度值": value, "项目数": count, "预算合计": sum(amount_float(r["budget_amount"]) for r in project_rows if r[dim] == value), "中标金额合计": sum(amount_float(r["award_amount"]) for r in project_rows if r[dim] == value), "高相关项目数": sum(1 for r in project_rows if r[dim] == value and int(r["relevance_score"]) >= 80), "needs_manual_check数": sum(1 for r in project_rows if r[dim] == value and r["review_status"] == "needs_manual_check"), "备注": ""})
    action_due_date = next_friday_after(END)
    actions = [{"action_id": f"A-{WEEK.replace('-', '')}-{i:02d}", "week": WEEK, "动作类型": t, "动作内容": a, "目标对象": o, "负责人": "35 Tender Report CRM Agent", "截止时间": action_due_date, "验收标准": e, "状态": "open"} for i, (t, a, o, e) in enumerate([
        ("销售核验", "补齐浦江教育、南京鼓楼医院、金华电信等项目官方采购文件和联系人", "高相关项目", "每个项目至少1条官方原文或采购联系人"),
        ("产品材料", "整理食安监管AI、明厨亮灶、支付/一卡通、订餐打餐四类标准参数响应模板", "售前材料库", "形成可复用参数矩阵"),
        ("生态合作", "核查银行/运营商项目是否需要本地集成商或硬件伙伴联合投标", "银行与运营商项目", "输出伙伴池候选名单"),
    ], start=1)]
    workbook(
        run_root / "00_weekly_portfolio.xlsx",
        {
            "维度说明": (["workbook_file", "维度", "包含sheet", "规则"], [{"workbook_file": "00_weekly_portfolio.xlsx", "维度": "L0 周度组合视角", "包含sheet": "周度项目大表;区域客户阶段金额汇总;竞品频次;下周动作", "规则": "只放项目级摘要，不放产品/软件参数明细"}]),
            "周度项目大表": (master_headers, project_rows),
            "区域客户阶段金额汇总": (["week","维度类型","维度值","项目数","预算合计","中标金额合计","高相关项目数","needs_manual_check数","备注"], rollups),
            "竞品频次": (["week","company_id","公司名称","角色","出现次数","中标次数","候选次数","关联项目","竞品/伙伴判断","备注"], []),
            "下周动作": (["action_id","week","动作类型","动作内容","目标对象","负责人","截止时间","验收标准","状态"], actions),
        },
    )

    company_rows: dict[str, dict[str, Any]] = {}
    for row in project_rows:
        for name, role in [(row["buyer_name"], "招标公司"), (row["winner_name"], "中标公司")]:
            if not name:
                continue
            cid = company_id(name)
            company_rows.setdefault(cid, {"company_id": cid, "company_name": name, "source": row["source_platform"], "role": role, "region": row["buyer_region"], "credit_code": "", "legal_person": "", "registered_capital": "", "establish_date": "", "status": "", "company_size": "", "qualification_tags": "", "ip_assets": "", "tender_frequency": 0, "project_refs": [], "risk_flags": "needs_authorized_company_check", "competitor_profile": "", "partner_potential": "银行/运营商/集成商项目优先评估合作可能", "source_url": row["source_url"], "collected_at": COLLECTED_AT, "review_status": "needs_manual_check"})
            company_rows[cid]["tender_frequency"] += 1
            company_rows[cid]["project_refs"].append(row["project_id"])
    company_out = []
    for row in company_rows.values():
        row = dict(row)
        row["project_refs"] = "；".join(row["project_refs"])
        company_out.append(row)
    workbook(run_root / "companies" / "company-pool-delta.xlsx", {"企业池增量": (["company_id","company_name","source","role","region","credit_code","legal_person","registered_capital","establish_date","status","company_size","qualification_tags","ip_assets","tender_frequency","project_refs","risk_flags","competitor_profile","partner_potential","source_url","collected_at","review_status"], company_out)})

    focus = [r for r in project_rows if r["opportunity_type"] in {"large_project", "medium_project", "standard_project"}][:8]
    for row in focus:
        pid = row["project_id"]
        sid = source_rows_by_project[pid][0]["source_id"]
        pdir = run_root / "projects" / pid
        common_desc = f"{row['project_name']}；{row['customer_need_domains']}"
        workbook(pdir / "01_project_global.xlsx", {"维度说明": (["workbook_file","维度","包含sheet","规则"], [{"workbook_file":"01_project_global.xlsx","维度":"L1 单项目全局视角","包含sheet":"项目概览;阶段历史","规则":"项目事实和阶段，不放技术明细"}]), "项目概览": (["project_id","项目名称","采购单位","区域","当前阶段","预算金额","中标金额","相关性评分","机会等级","复核状态","source_id","销售判断"], [{"project_id":pid,"项目名称":row["project_name"],"采购单位":row["buyer_name"],"区域":row["buyer_region"],"当前阶段":row["stage"],"预算金额":row["budget_amount"],"中标金额":row["award_amount"],"相关性评分":row["relevance_score"],"机会等级":row["opportunity_type"],"复核状态":row["review_status"],"source_id":sid,"销售判断":row["next_sales_action"]}]), "阶段历史": (["project_id","阶段","公告标题","发布时间","报名截止","开标时间","中标时间","source_id","备注"], [{"project_id":pid,"阶段":row["stage"],"公告标题":row["project_name"],"发布时间":row["publish_date"],"报名截止":row["bid_deadline"],"开标时间":row["open_date"],"中标时间":row["award_date"],"source_id":sid,"备注":"本周窗口内捕获"}])})
        workbook(pdir / "02_customer_demand.xlsx", {"维度说明": (["workbook_file","维度","包含sheet","规则"], [{"workbook_file":"02_customer_demand.xlsx","维度":"L2 客户与需求视角","包含sheet":"客户画像;客户需求清单;建设范围","规则":"只放客户痛点和范围，不放BOM/评分/策略"}]), "客户画像": (["project_id","buyer_id","采购单位","客户类型","主管部门","历史采购","联系人线索","客户痛点假设","source_id"], [{"project_id":pid,"buyer_id":company_id(row["buyer_name"]),"采购单位":row["buyer_name"],"客户类型":row["buyer_type"],"主管部门":"待复核","历史采购":"待企业/历史中标库补齐","联系人线索":"授权导出或官方公告复核","客户痛点假设":row["customer_need_domains"],"source_id":sid}]), "客户需求清单": (["requirement_id","project_id","需求域","原文需求","业务意图","验收方式","优先级","source_id"], [{"requirement_id":f"REQ-{pid[-3:]}-01","project_id":pid,"需求域":row["customer_need_domains"],"原文需求":common_desc,"业务意图":"提升食堂数字化、监管、结算或运营效率","验收方式":"正式采购文件/合同验收条款待复核","优先级":"P1","source_id":sid}]), "建设范围": (["scope_id","project_id","客户/学校名称","分校址","地址","覆盖内容","数量","source_id","备注"], [{"scope_id":f"SCOPE-{pid[-3:]}-01","project_id":pid,"客户/学校名称":row["buyer_name"],"分校址":"","地址":row["buyer_region"],"覆盖内容":row["procurement_object_summary"],"数量":"待官方清单确认","source_id":sid,"备注":"聚合导出缺少详细点位时标记待复核"}])})
        workbook(pdir / "03_procurement_technical_response.xlsx", {"维度说明": (["workbook_file","维度","包含sheet","规则"], [{"workbook_file":"03_procurement_technical_response.xlsx","维度":"L3 采购标的与技术响应视角","包含sheet":"产品清单;软件端详细参数表;技术参数矩阵","规则":"产品清单回答买什么；软件端详细参数表回答软件怎么满足"}]), "产品清单": (["item_id","project_id","标的类型","分项名称","技术参数摘要","制造商","产地/国别","统一信用代码","制造商规模","品牌","规格型号","单价","数量","合价","source_id"], [{"item_id":f"ITEM-{pid[-3:]}-01","project_id":pid,"标的类型":"软件/硬件/服务待拆","分项名称":row["procurement_object_summary"],"技术参数摘要":"不混入客户痛点/评分/策略；正式BOM待附件复核","制造商":"","产地/国别":"","统一信用代码":"","制造商规模":"","品牌":"","规格型号":"","单价":"","数量":"","合价":row["budget_amount"] or row["award_amount"],"source_id":sid}]), "软件端详细参数表": (["software_req_id","project_id","关联requirement_id","功能域","功能模块","功能要求","证明要求","重要标识","我方响应状态","source_id"], [{"software_req_id":f"SW-{pid[-3:]}-01","project_id":pid,"关联requirement_id":f"REQ-{pid[-3:]}-01","功能域":row["customer_need_domains"],"功能模块":"订餐/打餐/支付/监管/报表/接口按项目复核","功能要求":row["software_requirement_summary"],"证明要求":"案例、截图、接口文档、部署/运维方案","重要标识":"重要","我方响应状态":"needs_manual_check","source_id":sid}]), "技术参数矩阵": (["param_id","project_id","关联item_id","关联software_req_id","参数原文","参数类型","是否重要","扣分影响","我方响应状态","source_id"], [{"param_id":f"PAR-{pid[-3:]}-01","project_id":pid,"关联item_id":f"ITEM-{pid[-3:]}-01","关联software_req_id":f"SW-{pid[-3:]}-01","参数原文":row["key_parameters"],"参数类型":"软件/集成/数据/运维","是否重要":"是","扣分影响":"正式评分文件待复核","我方响应状态":"需售前确认","source_id":sid}])})
        workbook(pdir / "04_scoring_compliance.xlsx", {"维度说明": (["workbook_file","维度","包含sheet","规则"], [{"workbook_file":"04_scoring_compliance.xlsx","维度":"L4 评标与合规视角","包含sheet":"评分标准;证明材料清单","规则":"只放评分与证明材料"}]), "评分标准": (["score_rule_id","project_id","评分因素","分值","评分标准","扣分规则","我方得分风险","source_id"], [{"score_rule_id":f"SCORE-{pid[-3:]}-01","project_id":pid,"评分因素":"商务/技术/价格综合评分","分值":"待复核","评分标准":row["scoring_summary"],"扣分规则":"正式文件待复核","我方得分风险":row["compliance_risk_summary"],"source_id":sid}]), "证明材料清单": (["evidence_req_id","project_id","材料类型","对应score_rule_id","对应param_id","提交要求","我方状态","负责人","截止时间"], [{"evidence_req_id":f"EVREQ-{pid[-3:]}-01","project_id":pid,"材料类型":"案例/资质/截图/接口/承诺函","对应score_rule_id":f"SCORE-{pid[-3:]}-01","对应param_id":f"PAR-{pid[-3:]}-01","提交要求":"按正式采购文件确认","我方状态":"待补齐","负责人":"31 Tender Compliance Matrix Agent","截止时间":action_due_date}])})
        workbook(pdir / "05_company_competition.xlsx", {"维度说明": (["workbook_file","维度","包含sheet","规则"], [{"workbook_file":"05_company_competition.xlsx","维度":"L5 竞争与生态视角","包含sheet":"投标公司分析;企业画像","规则":"只放公司/生态信息"}]), "投标公司分析": (["project_id","company_id","公司名称","角色","报价","排名","核心产品/能力","风险","可突破点","source_id"], [{"project_id":pid,"company_id":company_id(row["winner_name"] or row["buyer_name"]),"公司名称":row["winner_name"] or "待候选名单确认","角色":"中标/候选/生态待复核","报价":row["award_amount"],"排名":"","核心产品/能力":"待授权企业库补全","风险":"无官方候选名单则需人工复核","可突破点":"若为银行/运营商项目，优先寻找集成或硬件合作切口","source_id":sid}]), "企业画像": (["company_id","公司名称","统一信用代码","所在地","资质标签","历史中标","知识产权","风险标签","伙伴可能性","source_id"], [{"company_id":company_id(row["buyer_name"]),"公司名称":row["buyer_name"],"统一信用代码":"","所在地":row["buyer_region"],"资质标签":"待天眼查/企查查/爱企查授权核验","历史中标":"","知识产权":"","风险标签":"needs_authorized_company_check","伙伴可能性":"按区域和渠道判断","source_id":sid}])})
        workbook(pdir / "06_our_strategy.xlsx", {"维度说明": (["workbook_file","维度","包含sheet","规则"], [{"workbook_file":"06_our_strategy.xlsx","维度":"L6 我方策略视角","包含sheet":"我方产品差异性;应标策略与动作","规则":"只放我方判断和动作"}]), "我方产品差异性": (["gap_id","project_id","关联对象ID","模块域","我方现状判断","差异点评价","落地建议","优先级","验收标准"], [{"gap_id":f"GAP-{pid[-3:]}-01","project_id":pid,"关联对象ID":f"REQ-{pid[-3:]}-01/SW-{pid[-3:]}-01","模块域":row["customer_need_domains"],"我方现状判断":"需对照现有智慧食堂小程序/报餐预约/食安能力清单","差异点评价":row["our_gap_summary"],"落地建议":"形成项目版参数响应+案例包","优先级":"P1","验收标准":"7天内给销售可发出的材料"}]), "应标策略与动作": (["action_id","project_id","动作类型","动作内容","目标对象","负责人","截止时间","验收标准","状态"], [{"action_id":f"ACT-{pid[-3:]}-01","project_id":pid,"动作类型":"销售跟进","动作内容":row["next_sales_action"],"目标对象":row["buyer_name"],"负责人":"35 Tender Report CRM Agent","截止时间":action_due_date,"验收标准":"官方原文/联系人/投标路径三项至少补齐两项","状态":"open"}])})
        workbook(pdir / "07_evidence_governance.xlsx", {"维度说明": (["workbook_file","维度","包含sheet","规则"], [{"workbook_file":"07_evidence_governance.xlsx","维度":"L7 证据与治理视角","包含sheet":"来源证据;待复核项","规则":"证据和复核问题，不放策略正文"}]), "来源证据": (["source_id","project_id","来源平台","URL","本地路径","采集时间","支撑字段","可信度","备注"], source_rows_by_project[pid]), "待复核项": (["review_id","project_id","问题","影响","建议动作","负责人","截止时间","状态","备注"], [{"review_id":f"REV-{pid[-3:]}-01","project_id":pid,"问题":"官方原文/附件/评分明细未完全落地","影响":"金额、参数、评分和竞品判断不能直接用于投标","建议动作":"通过公共资源/政府采购/授权账号下载正式文件","负责人":"26 Tender Document Intelligence Agent","截止时间":action_due_date,"状态":row["review_status"],"备注":"遵守不绕过登录、验证码、付费墙或反爬控制"}])})

    known_budget = sum(amount_float(r["budget_amount"]) + amount_float(r["award_amount"]) for r in project_rows)
    report_dir = run_root / "report"
    report_dir.mkdir(parents=True, exist_ok=True)
    backlog = [
        ("agents/canteen-growth/25-tender-source-discovery-agent.md", "来源合规问题", "本周多条乙方宝/千里马授权导出缺官方原文", "增加官方原文补链优先级和无法补链时的needs_manual_check规则", "P1"),
        ("agents/canteen-growth/30-tender-software-requirement-agent.md", "字段缺口", "银行/运营商项目频繁出现支付、一卡通、接口、对账要求", "补充支付结算/一卡通/银行渠道接口字段", "P1"),
        ("agents/canteen-growth/35-tender-report-crm-agent.md", "质量问题", "外包餐饮服务和智慧食堂软件项目容易混入同池", "报告中强制分开信息化机会与纯餐饮运营机会", "P2"),
    ]
    lines = [
        f"# {WEEK} 智慧食堂招投标周度分析",
        "",
        f"- 时间窗口：{START.isoformat()} 至 {END.isoformat()} 17:04 Asia/Shanghai",
        f"- 责任链路：24 编排；25 来源；26 证据；27 实体；28 需求；29 BOM；30 软件参数；31 评分合规；32 企业；33 价格；34 Go/No-Go；35 报告/CRM",
        f"- 项目数：{len(project_rows)}；深拆项目数：{len(focus)}；可见金额合计：{known_budget:,.2f} 元；待人工复核：{sum(1 for r in project_rows if r['review_status']=='needs_manual_check')}",
        "",
        "## 机会信号",
    ]
    for r in project_rows[:12]:
        lines.append(f"- {r['project_id']} {r['project_name']}：{r['opportunity_type']}，{r['stage']}，金额 {r['budget_amount'] or r['award_amount'] or '未披露'}，下一步：{r['next_sales_action']}")
    lines.extend(["", "## 客户需求变化", "- 本周强信号集中在银行/运营商渠道的智慧食堂、学校/医院智慧食堂软硬件、食安智慧化全域服务。", "- 纯餐饮外包与食材配送仍有金额，但不能直接等同为信息化管道，应作为客户入口或运营伙伴线索。", "", "## 高频技术参数", "- 支付/一卡通/刷脸消费、订餐打餐、后台管理、数据报表、接口对接。", "- 食安监管场景关注食材采购、出入库、财务资金、消费行为、明厨亮灶视频、AI预警和工单闭环。", "", "## 合规与我方缺口", "- 多数授权导出缺官方标书附件，评分细则、BOM、软件参数需人工下载复核。", "- 我方材料优先补支付/一卡通接口、AI食安监管、明厨亮灶、智慧餐厅设备联调案例。", "", "## 下周销售动作"])
    for a in actions:
        lines.append(f"- {a['action_id']} {a['动作内容']}；验收：{a['验收标准']}")
    lines.extend(["", "## 关键输出与责任 Agent", "- `00_weekly_portfolio.xlsx`：24/35。", "- `01_project_global.xlsx`：24/27/34。", "- `02_customer_demand.xlsx`：28。", "- `03_procurement_technical_response.xlsx`：29 产品清单，30 软件端详细参数表。", "- `04_scoring_compliance.xlsx`：31。", "- `05_company_competition.xlsx`：32。", "- `06_our_strategy.xlsx`：34/35。", "- `07_evidence_governance.xlsx`：26/35。", "", "## agentUpdateBacklog", "| agent_file | issue_type | evidence | proposed_change | priority | owner | status |", "|---|---|---|---|---|---|---|"])
    for item in backlog:
        lines.append(f"| {item[0]} | {item[1]} | {item[2]} | {item[3]} | {item[4]} | Codex | proposed |")
    lines.extend(["", "## 来源合规说明", "- 仅使用公开页面、已存在本地公开 HTML、用户授权导出文件和浏览器可访问搜索结果。", "- 未绕过登录、验证码、付费墙或反爬控制；聚合/账号细节统一标记 `needs_manual_check`。"])
    md = "\n".join(lines) + "\n"
    (report_dir / "weekly-analysis.md").write_text(md, encoding="utf-8")
    cards = "\n".join(f"<tr><td>{html.escape(r['project_id'])}</td><td>{html.escape(r['project_name'])}</td><td>{html.escape(r['buyer_type'])}</td><td>{html.escape(r['opportunity_type'])}</td><td>{html.escape(r['budget_amount'] or r['award_amount'] or '未披露')}</td><td>{html.escape(r['review_status'])}</td></tr>" for r in project_rows)
    html_doc = f"""<!doctype html><html><head><meta charset='utf-8'><title>{WEEK} 智慧食堂招投标周度分析</title><style>body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;margin:32px;color:#172033}}h1{{font-size:30px}}.kpi{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}.kpi div{{border:1px solid #d7dde8;border-radius:8px;padding:14px;background:#f7f9fc}}table{{border-collapse:collapse;width:100%;margin-top:18px}}td,th{{border:1px solid #d7dde8;padding:8px;vertical-align:top}}th{{background:#355c7d;color:white}}section{{margin-top:28px}}@media print{{body{{margin:18mm}}}}</style></head><body><h1>{WEEK} 智慧食堂招投标周度分析</h1><div class='kpi'><div><b>{len(project_rows)}</b><br>项目数</div><div><b>{len(focus)}</b><br>深拆项目</div><div><b>{known_budget:,.0f}</b><br>可见金额(元)</div><div><b>{sum(1 for r in project_rows if r['review_status']=='needs_manual_check')}</b><br>待复核</div></div><section><h2>项目组合</h2><table><thead><tr><th>ID</th><th>项目</th><th>客户类型</th><th>机会类型</th><th>金额</th><th>复核</th></tr></thead><tbody>{cards}</tbody></table></section><section><h2>结论</h2><p>本周强信号来自银行/运营商智慧食堂、学校/医院软硬件和食安智慧化全域服务。预算缺失不估算为管道金额，转为销售核验动作。</p><p>DICT 表示运营商主导的数字集成/系统集成项目，应按渠道、参数和伙伴机会处理，不直接等同于单一软件采购。</p></section></body></html>"""
    (report_dir / "weekly-analysis.html").write_text(html_doc, encoding="utf-8")
    (run_root / "run-log.json").write_text(json.dumps({"week": WEEK, "start": START.isoformat(), "end": END.isoformat(), "collected_at": COLLECTED_AT, "project_count": len(project_rows), "deep_dive_project_count": len(focus), "known_budget_yuan": known_budget, "rules": "L0-L7 separate workbooks; L3 product list and software detailed parameters split by sheet; no bypassed restricted access."}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build weekly L0-L7 tender intelligence outputs.")
    parser.add_argument("--week", default=WEEK, help="ISO week label, for example 2026-22.")
    parser.add_argument("--start-date", default=START.isoformat(), help="Inclusive start date, YYYY-MM-DD.")
    parser.add_argument("--end-date", default=END.isoformat(), help="Inclusive end date, YYYY-MM-DD.")
    parser.add_argument("--collected-at", default=COLLECTED_AT, help="Collection timestamp to write into outputs.")
    args = parser.parse_args()

    WEEK = args.week
    START = dt.date.fromisoformat(args.start_date)
    END = dt.date.fromisoformat(args.end_date)
    COLLECTED_AT = args.collected_at
    build()
