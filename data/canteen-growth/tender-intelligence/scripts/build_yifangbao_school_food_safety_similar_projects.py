#!/usr/bin/env python3
"""Build a focused Yifangbao similar-project pack for school food-safety tenders.

The collector uses public Yifangbao mobile pages only. It does not log in,
reuse cookies, solve captchas, or bypass member-only fields.
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[4]
RUN_ROOT = WORKSPACE_ROOT / "runs" / "yifangbao_similar_school_food_safety"
DELIVERABLE_ROOT = WORKSPACE_ROOT / "deliverables" / "2026-05-22-yifangbao-school-food-safety"

MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)

SEEDS = [
    {
        "id": "yfb_20260116_sichuan_university_food_safety",
        "title": "四川轻化工大学智慧食安系统(二次)中标（成交）结果公告",
        "url": "https://m.yfbzb.com/winbid/detail/20260116_571023291.html",
        "query_group": "school_food_safety",
        "scenario_focus": "高校智慧食安/餐饮监管",
    },
    {
        "id": "yfb_20260327_qingdao_military_smart_canteen",
        "title": "智慧食堂建设项目（2026-JH10-W1003）需求意见征集",
        "url": "https://m.yfbzb.com/inviteBid/detail/20260327_585038946.html",
        "query_group": "smart_canteen_core",
        "scenario_focus": "军队/机关智慧食堂建设需求公示",
    },
    {
        "id": "yfb_20260114_wulan_kindergarten_campus_meal",
        "title": "2026年乌兰县8所幼儿园“校园餐”智慧监管平台设备采购项目",
        "url": "https://m.yfbzb.com/inviteBid/detail/20260114_570401192.html",
        "query_group": "school_food_safety",
        "scenario_focus": "幼儿园校园餐智慧监管",
    },
    {
        "id": "yfb_20260419_shandong_info_procurement_intentions",
        "title": "山东省近期信息化采购意向（智慧校园、智慧食堂、智慧水务）",
        "url": "https://m.yfbzb.com/inviteBid/detail/20260419_590682898.html",
        "query_group": "school_food_safety",
        "scenario_focus": "教育局学校智慧食堂采购意向组合",
        "subprojects": [
            {
                "project_name": "邹平市学校（幼儿园）智慧食堂建设项目",
                "buyer_name": "邹平市教育和体育局",
                "budget_amount_yuan": 3510000,
                "stage": "采购意向",
                "publish_date": "2026-04-19",
                "province": "山东",
                "city": "滨州",
                "summary": "1个主系统+5个子系统，覆盖食材、就餐、财务、运营保障、监管预警；硬件含AI智能秤、晨检仪、AI盒子、服务器、快检设备、智能留样柜。",
            },
            {
                "project_name": "平邑县中小学校智慧食堂建设项目",
                "buyer_name": "平邑县教育和体育局",
                "budget_amount_yuan": 8460000,
                "stage": "采购意向",
                "publish_date": "2026-04-19",
                "province": "山东",
                "city": "临沂",
                "summary": "建设目标是实现临沂市中小学校食堂智慧管理系统覆盖全市80%以上学校食堂。",
            },
        ],
    },
    {
        "id": "yfb_20260403_fujian_smart_dining_dev",
        "title": "2026年智慧餐饮场景应用开发建设项目采购公告",
        "url": "https://m.yfbzb.com/inviteBid/detail/20260403_586883695.html",
        "query_group": "smart_canteen_core",
        "scenario_focus": "智慧食堂H5/PC应用开发",
    },
    {
        "id": "yfb_20260115_lanzhou_smart_canteen_equipment",
        "title": "智慧食堂改造项目设备采购成交候选人公示",
        "url": "https://m.yfbzb.com/winbid/detail/20260115_570746974.html",
        "query_group": "smart_canteen_core",
        "scenario_focus": "智慧食堂设备改造/正元智慧竞品信号",
    },
    {
        "id": "yfb_20260119_hunan_staff_smart_canteen_service",
        "title": "湖南省环境保护科学研究院职工智慧食堂外聘厨师团队服务外包项目成交结果公告",
        "url": "https://m.yfbzb.com/winbid/detail/20260119_571461364.html",
        "query_group": "smart_canteen_core",
        "scenario_focus": "职工智慧食堂运营服务",
    },
    {
        "id": "yfb_20260328_xiongan_sunshine_canteen_supplier",
        "title": "雄安容和德辉学校2026年4月份食堂食材供应商评选结果公示",
        "url": "https://m.yfbzb.com/inviteBid/detail/20260328_585120746.html",
        "query_group": "supply_chain_traceability",
        "scenario_focus": "阳光食堂供应商评选/食材治理",
    },
]

MODULE_RULES = [
    ("监管平台/多端协同", ["监管平台", "智慧监管", "监管预警", "教委端", "学校端", "管理平台", "运行监管", "驾驶舱", "智慧管理系统", "食堂智慧管理"]),
    ("学校食安日常管理", ["食安", "食品安全", "晨检", "健康证", "消毒", "留样", "添加剂", "快检"]),
    ("明厨亮灶/视频AI", ["明厨亮灶", "摄像头", "视频", "AI", "动火离人", "阳光公示", "AI盒子"]),
    ("采购进销存/溯源", ["进销存", "食材管理", "食材溯源", "验货", "验收", "供应商", "智能溯源"]),
    ("营养/带量菜谱", ["营养", "菜谱", "带量", "膳食", "校园餐"]),
    ("结算/一卡通/支付", ["结算", "一卡通", "人脸识别支付", "收银", "就餐管理", "消费"]),
    ("硬件/物联网设备", ["智能秤", "晨检仪", "留样柜", "留样机", "传感器", "门禁", "服务器", "交换机", "UPS", "网关"]),
    ("实施/集成/运维", ["系统集成", "安装调试", "维保", "售后", "免费维保", "质保", "对接"]),
]

COMPETITOR_TERMS = [
    "银光软件",
    "小牛智讯",
    "正元智慧集团股份有限公司",
    "四川省通信产业服务有限公司",
    "海康威视",
    "云绘智能",
    "灵孩科技",
    "长沙市银龙餐饮管理有限公司",
]

PROJECT_COLUMNS = [
    "project_id",
    "source_seed_id",
    "project_name",
    "stage",
    "province",
    "city",
    "publish_date",
    "buyer_name",
    "winner_name",
    "budget_amount_yuan",
    "award_amount_yuan",
    "scenario_focus",
    "module_tags",
    "competitor_tags",
    "relevance_level",
    "summary",
    "next_sales_action",
    "source_url",
    "raw_text_path",
    "fetch_status",
    "review_status",
]


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self.skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self.skip = False
        elif tag.lower() in {"p", "div", "li", "tr", "br", "h1", "h2", "h3", "td"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def now_stamp() -> str:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y%m%d-%H%M%S")


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def html_to_text(html_text: str) -> str:
    parser = TextExtractor()
    parser.feed(html_text)
    text = html.unescape("\n".join(parser.parts))
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def fetch_html(url: str, timeout: int = 20) -> tuple[str, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": MOBILE_UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": "https://m.yfbzb.com/",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        content_type = resp.headers.get("Content-Type", "")
    charset = "utf-8"
    match = re.search(r"charset=([\w-]+)", content_type, re.I)
    if match:
        charset = match.group(1)
    return raw.decode(charset, "replace"), f"ok:{content_type}"


def safe_name(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z_.-]+", "_", value).strip("_")[:90] or "item"


def first_match(patterns: list[str], text: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, text, re.S)
        if match:
            return normalize_space(match.group(1))
    return ""


def parse_money_to_yuan(value: str) -> int | None:
    value = normalize_space(value).replace(",", "")
    if not value:
        return None
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(万元|万|元)?", value)
    if not match:
        return None
    amount = float(match.group(1))
    unit = match.group(2) or ""
    if unit in {"万元", "万"}:
        amount *= 10000
    return int(round(amount))


def extract_amount(text: str, labels: list[str]) -> int | None:
    label = "|".join(re.escape(item) for item in labels)
    patterns = [
        rf"(?:{label})[：:\s|]*([0-9,.]+)\s*(万元|万|元|元人民币)?",
        rf"([0-9,.]+)\s*(万元|万|元|元人民币)[^\n]{{0,30}}(?:{label})",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.S)
        if match:
            return parse_money_to_yuan("".join(part or "" for part in match.groups()))
    return None


def extract_region_date(text: str) -> tuple[str, str, str]:
    provinces = "北京|天津|河北|山西|内蒙古|辽宁|吉林|黑龙江|上海|江苏|浙江|安徽|福建|江西|山东|河南|湖北|湖南|广东|广西|海南|重庆|四川|贵州|云南|西藏|陕西|甘肃|青海|宁夏|新疆"
    match = re.search(rf"({provinces})([\u4e00-\u9fa5]{{0,8}})\s+(20\d{{2}})年(\d{{1,2}})月(\d{{1,2}})日", text)
    if not match:
        return "", "", ""
    province, city = match.group(1), match.group(2)
    date_value = dt.date(int(match.group(3)), int(match.group(4)), int(match.group(5))).isoformat()
    return province, city, date_value


def guess_stage(title: str, text: str) -> str:
    for term, stage in [
        ("采购意向", "采购意向"),
        ("需求意见征集", "需求公示"),
        ("需求公示", "需求公示"),
        ("成交候选人", "候选人公示"),
        ("候选人", "候选人公示"),
        ("中标", "中标/成交"),
        ("成交", "中标/成交"),
        ("结果公告", "中标/成交"),
        ("采购公告", "招标公告"),
        ("招标公告", "招标公告"),
        ("询价", "招标公告"),
    ]:
        if term in title:
            return stage
    combined = text[:3000]
    for term, stage in [
        ("采购意向", "采购意向"),
        ("需求意见征集", "需求公示"),
        ("需求公示", "需求公示"),
        ("成交候选人", "候选人公示"),
        ("候选人", "候选人公示"),
        ("中标", "中标/成交"),
        ("成交", "中标/成交"),
        ("结果公告", "中标/成交"),
        ("采购公告", "招标公告"),
        ("招标公告", "招标公告"),
        ("询价", "招标公告"),
    ]:
        if term in combined:
            return stage
    return "待复核"


def clean_entity(value: str) -> str:
    value = normalize_space(value)
    bad_fragments = ["点击登录查看", "不予受理", "供应商隐私", "异议", "名单", "标段/包", "信息："]
    if not value or any(fragment in value for fragment in bad_fragments):
        return ""
    if len(value) < 4:
        return ""
    if len(value) > 50:
        return ""
    return value.strip("：: ，,。；;|〖〗[]【】")


def module_tags(text: str) -> list[str]:
    compact = normalize_space(text)
    tags = []
    for name, terms in MODULE_RULES:
        if any(term in compact for term in terms):
            tags.append(name)
    return tags


def competitor_tags(text: str) -> list[str]:
    return [term for term in COMPETITOR_TERMS if term in text]


def relevance_level(tags: list[str], scenario_focus: str) -> str:
    if "学校" in scenario_focus or "幼儿园" in scenario_focus or "高校" in scenario_focus:
        if any(tag in tags for tag in ["监管平台/多端协同", "学校食安日常管理", "采购进销存/溯源"]):
            return "P0-校园食安强相关"
    if len(tags) >= 4:
        return "P1-智慧食堂强相关"
    if len(tags) >= 2:
        return "P2-相似场景可参考"
    return "P3-弱相关/仅保留"


def next_action(stage: str, relevance: str) -> str:
    if relevance.startswith("P0") and stage in {"采购意向", "需求公示", "招标公告"}:
        return "进入7天线索核验：回源公告、补采购人真实名称、拆软件/硬件/BOM、准备方案差异表。"
    if relevance.startswith("P0") or relevance.startswith("P1"):
        return "沉淀为竞品与产品参数样本，补中标单位、品牌型号、价格-to-win。"
    if relevance.startswith("P2"):
        return "作为相似项目材料池，暂不进入主动销售。"
    return "仅留存证据，不投入销售动作。"


def summary_from_text(text: str, tags: list[str]) -> str:
    candidates = []
    for line in text.splitlines():
        line = normalize_space(line)
        if len(line) < 12:
            continue
        if any(term in line for _, terms in MODULE_RULES for term in terms):
            candidates.append(line)
        if len(candidates) >= 3:
            break
    if candidates:
        return " / ".join(candidates)[:420]
    return "；".join(tags)


def build_project_row(seed: dict[str, Any], text: str, raw_text_path: Path, fetch_status: str) -> dict[str, Any]:
    province, city, publish_date = extract_region_date(text)
    title = seed["title"]
    tags = module_tags(title + "\n" + text)
    competitors = competitor_tags(text)
    stage = guess_stage(title, text)
    budget = "" if seed.get("subprojects") else extract_amount(text, ["预算金额", "项目预算", "最高限价", "项目规模：预算金额", "预算"])
    award = extract_amount(text, ["中标（成交）金额", "中标金额", "成交金额", "中标价格", "成交价格", "响应报价"])
    buyer = clean_entity(first_match([r"招标单位[：:\s|]*([^\n]{2,80})", r"采购人(?:名称)?[：:\s|]*([^\n]{2,80})", r"采购单位[：:\s|]*([^\n]{2,80})"], text))
    winner = clean_entity(first_match([r"中标人[：:\s|]*([^\n]{2,80})", r"供应商名称[^\n]*\n?([^\n]{2,80})", r"第一成交候选人\s*[\s\S]{0,80}?单位名称[：:\s〖]*([^〗\n]{2,80})"], text))
    for candidate in ["四川省通信产业服务有限公司", "正元智慧集团股份有限公司", "长沙市银龙餐饮管理有限公司"]:
        if not winner and candidate in text:
            winner = candidate
    project_name = first_match([r"项目名称[：:\s]*([^\n]{3,120})"], text)
    if not clean_entity(project_name) or len(project_name) > 80:
        project_name = title
    relevance = relevance_level(tags, seed["scenario_focus"])
    return {
        "project_id": hashlib.sha1(seed["url"].encode("utf-8")).hexdigest()[:12],
        "source_seed_id": seed["id"],
        "project_name": project_name,
        "stage": stage,
        "province": province,
        "city": city,
        "publish_date": publish_date,
        "buyer_name": buyer,
        "winner_name": winner,
        "budget_amount_yuan": budget or "",
        "award_amount_yuan": award or "",
        "scenario_focus": seed["scenario_focus"],
        "module_tags": "；".join(tags),
        "competitor_tags": "；".join(competitors),
        "relevance_level": relevance,
        "summary": summary_from_text(text, tags),
        "next_sales_action": next_action(stage, relevance),
        "source_url": seed["url"],
        "raw_text_path": str(raw_text_path.relative_to(REPO_ROOT)),
        "fetch_status": fetch_status,
        "review_status": "needs_source_verification" if "点击登录查看" in text or "****" in text else "public_text_extracted",
    }


def expand_subprojects(seed: dict[str, Any], raw_text_path: Path, fetch_status: str) -> list[dict[str, Any]]:
    rows = []
    for idx, item in enumerate(seed.get("subprojects", []), start=1):
        tags = module_tags(item["summary"])
        relevance = relevance_level(tags, seed["scenario_focus"])
        rows.append(
            {
                "project_id": f"{hashlib.sha1((seed['url'] + str(idx)).encode('utf-8')).hexdigest()[:12]}",
                "source_seed_id": seed["id"],
                "project_name": item["project_name"],
                "stage": item["stage"],
                "province": item["province"],
                "city": item["city"],
                "publish_date": item["publish_date"],
                "buyer_name": item["buyer_name"],
                "winner_name": "",
                "budget_amount_yuan": item["budget_amount_yuan"],
                "award_amount_yuan": "",
                "scenario_focus": seed["scenario_focus"],
                "module_tags": "；".join(tags),
                "competitor_tags": "",
                "relevance_level": relevance,
                "summary": item["summary"],
                "next_sales_action": next_action(item["stage"], relevance),
                "source_url": seed["url"],
                "raw_text_path": str(raw_text_path.relative_to(REPO_ROOT)),
                "fetch_status": fetch_status,
                "review_status": "aggregate_page_subproject_needs_source_verification",
            }
        )
    return rows


def extract_module_rows(project_rows: list[dict[str, Any]], text_by_seed: dict[str, str]) -> list[dict[str, Any]]:
    out = []
    seen: set[tuple[str, str, str]] = set()
    for row in project_rows:
        text = row["summary"] + "\n" + text_by_seed.get(row["source_seed_id"], "")
        for module, terms in MODULE_RULES:
            hits = [term for term in terms if term in text]
            if not hits:
                continue
            evidence = ""
            for line in text.splitlines():
                line = normalize_space(line)
                if any(term in line for term in hits) and len(line) >= 8:
                    evidence = line[:260]
                    break
            key = (row["project_id"], module, evidence)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                {
                    "project_id": row["project_id"],
                    "project_name": row["project_name"],
                    "module": module,
                    "matched_terms": "；".join(hits),
                    "evidence": evidence,
                    "source_url": row["source_url"],
                }
            )
    return out


def scoring_rows(project_rows: list[dict[str, Any]], text_by_seed: dict[str, str]) -> list[dict[str, Any]]:
    out = []
    markers = ["业绩", "资质", "截图", "检测报告", "CMA", "信用中国", "软件著作权", "联合体", "分包", "转包", "评审"]
    for row in project_rows:
        text = text_by_seed.get(row["source_seed_id"], "")
        hits = [marker for marker in markers if marker in text]
        if not hits:
            continue
        snippets = []
        for line in text.splitlines():
            line = normalize_space(line)
            if any(marker in line for marker in hits) and len(line) >= 10:
                snippets.append(line[:240])
            if len(snippets) >= 4:
                break
        out.append(
            {
                "project_id": row["project_id"],
                "project_name": row["project_name"],
                "stage": row["stage"],
                "scoring_or_compliance_terms": "；".join(hits),
                "evidence": " / ".join(snippets),
                "source_url": row["source_url"],
            }
        )
    return out


def competitor_rows(project_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for row in project_rows:
        for company in [x for x in str(row["competitor_tags"]).split("；") if x]:
            out.append(
                {
                    "company_name": company,
                    "project_id": row["project_id"],
                    "project_name": row["project_name"],
                    "stage": row["stage"],
                    "role_hint": "中标/候选/品牌/生态供应商",
                    "source_url": row["source_url"],
                }
            )
    return out


def write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})


def auto_width(ws) -> None:
    for col_idx, column_cells in enumerate(ws.columns, start=1):
        max_len = 8
        for cell in column_cells:
            max_len = max(max_len, min(42, len(str(cell.value or "")) + 2))
        ws.column_dimensions[get_column_letter(col_idx)].width = max_len


def add_sheet(wb: Workbook, title: str, rows: list[dict[str, Any]], columns: list[str]) -> None:
    ws = wb.create_sheet(title)
    ws.append(columns)
    for row in rows:
        ws.append([row.get(col, "") for col in columns])
    header_fill = PatternFill("solid", fgColor="1F4E78")
    for cell in ws[1]:
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    auto_width(ws)


def write_workbook(path: Path, project_rows: list[dict[str, Any]], module_rows: list[dict[str, Any]], score_rows: list[dict[str, Any]], comp_rows: list[dict[str, Any]], evidence_rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    wb.remove(wb.active)
    kpi_rows = [
        {"metric": "抓取乙方宝公开页", "value": len(evidence_rows), "note": "仅公开移动页，不含会员隐藏内容"},
        {"metric": "结构化项目/子项目", "value": len(project_rows), "note": "山东聚合采购意向拆出2个教育局子项目"},
        {"metric": "P0强相关项目", "value": sum(1 for r in project_rows if str(r["relevance_level"]).startswith("P0")), "note": "校园/高校/幼儿园食安强相关"},
        {"metric": "产品模块信号", "value": len(module_rows), "note": "按海淀样表模块域映射"},
        {"metric": "竞品/生态信号", "value": len(comp_rows), "note": "来自公开正文品牌/供应商名称"},
    ]
    add_sheet(wb, "00_摘要", kpi_rows, ["metric", "value", "note"])
    add_sheet(wb, "01_项目总表", project_rows, PROJECT_COLUMNS)
    add_sheet(wb, "02_产品模块", module_rows, ["project_id", "project_name", "module", "matched_terms", "evidence", "source_url"])
    add_sheet(wb, "03_评分资质", score_rows, ["project_id", "project_name", "stage", "scoring_or_compliance_terms", "evidence", "source_url"])
    add_sheet(wb, "04_竞品生态", comp_rows, ["company_name", "project_id", "project_name", "stage", "role_hint", "source_url"])
    add_sheet(wb, "05_证据治理", evidence_rows, ["seed_id", "title", "url", "fetch_status", "raw_html_path", "raw_text_path", "sha256", "review_status"])
    wb.save(path)


def write_report(path: Path, project_rows: list[dict[str, Any]], module_rows: list[dict[str, Any]], score_rows: list[dict[str, Any]], comp_rows: list[dict[str, Any]], evidence_rows: list[dict[str, Any]]) -> None:
    p0 = [r for r in project_rows if str(r["relevance_level"]).startswith("P0")]
    budgets = [int(r["budget_amount_yuan"]) for r in project_rows if str(r.get("budget_amount_yuan", "")).isdigit()]
    top_modules = {}
    for row in module_rows:
        top_modules[row["module"]] = top_modules.get(row["module"], 0) + 1
    module_text = "；".join(f"{k}({v})" for k, v in sorted(top_modules.items(), key=lambda kv: kv[1], reverse=True))
    comp_text = "；".join(sorted({r["company_name"] for r in comp_rows})) or "公开页未识别明确竞品"
    lines = [
        "# 乙方宝校园食安/智慧食堂相似项目沉淀",
        "",
        f"- 抓取日期：2026-05-22",
        f"- 来源范围：乙方宝公开移动页 {len(evidence_rows)} 个；不包含会员隐藏字段、联系方式、附件内未公开内容。",
        f"- 结构化项目/子项目：{len(project_rows)} 条，其中 P0 校园食安强相关 {len(p0)} 条。",
        f"- 有明确预算字段项目：{len(budgets)} 条，预算合计约 {sum(budgets) / 10000:.2f} 万元。",
        "",
        "## 暂定结论",
        "",
        "乙方宝公开页能补足海淀样表之外的两类相似项目：一类是教育局/学校的校园餐智慧监管与智慧食堂采购意向，另一类是高校/机关/军队智慧食堂建设或成交样本。它们与海淀项目共通的投标资产不是单一软件，而是监管平台、食安台账、进销存/溯源、视频AI、晨检留样硬件、结算/一卡通和系统集成的组合包。",
        "",
        "## 支持证据",
        "",
        f"- 高频模块：{module_text}",
        f"- 竞品/生态信号：{comp_text}",
        "- 山东采购意向中，邹平项目明确出现主系统+5个子系统、AI智能秤、晨检仪、AI盒子、快检设备、智能留样柜；平邑项目指向临沂市中小学校食堂智慧管理系统覆盖目标。",
        "- 四川轻化工大学成交页给出较完整的品牌/型号/单价清单，适合作为海淀样表之外的产品BOM与价格颗粒度参照。",
        "- 青岛需求公示出现智慧餐厅服务系统、智厨运行监管系统、智慧食堂管理平台、食品安全快检仪、智能留样冰箱、传感器、门禁、服务器等组合，接近海淀“软件+硬件+集成+评分证明”结构。",
        "",
        "## 反向证据/缺口",
        "",
        "- 乙方宝页面中部分采购人、联系方式、项目编号被隐藏为“点击登录查看”或“****”，不能直接当成完整CRM线索。",
        "- 山东信息化采购意向是聚合页，已拆出两个子项目，但仍需回源政府采购公告确认正式项目编号、采购人和采购文件。",
        "- 当前样本是公开页精选，不是全站全量导出；不能推出全国市场规模，只能作为近期线索和投标资产补样。",
        "",
        "## 7天落地动作",
        "",
        "1. P0 线索回源：优先核验邹平、平邑、乌兰、四川轻化工大学、青岛需求公示的官方公告或附件。",
        "2. 投标资产补齐：把四川成交清单和青岛需求清单拆成产品BOM、软件功能、硬件参数、证明材料四张表。",
        "3. 销售动作：对教育局/高校项目先准备“校园餐智慧监管闭环”方案，不先推泛智慧食堂。",
        "4. 竞品动作：银光软件、小牛智讯、正元智慧进入竞品参数库；四川通信服务进入系统集成交付伙伴/对手池。",
        "",
        "## 输出文件",
        "",
        "- `final/乙方宝校园食安相似项目_结构化分析.xlsx`",
        "- `final/乙方宝校园食安相似项目_分析报告.md`",
        "- `process/yifangbao_similar_projects.csv`",
        "- `trace/yifangbao_public_page_evidence.csv`",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    run_dir = RUN_ROOT / now_stamp()
    raw_dir = run_dir / "raw"
    process_dir = run_dir / "process"
    final_dir = run_dir / "final"
    trace_dir = run_dir / "trace"
    for folder in [raw_dir, process_dir, final_dir, trace_dir]:
        folder.mkdir(parents=True, exist_ok=True)

    project_rows: list[dict[str, Any]] = []
    evidence_rows: list[dict[str, Any]] = []
    text_by_seed: dict[str, str] = {}
    for seed in SEEDS:
        raw_html_path = raw_dir / f"{safe_name(seed['id'])}.html"
        raw_text_path = raw_dir / f"{safe_name(seed['id'])}.txt"
        sha = ""
        try:
            html_text, fetch_status = fetch_html(seed["url"])
            text = html_to_text(html_text)
            raw_html_path.write_text(html_text, encoding="utf-8")
            raw_text_path.write_text(text, encoding="utf-8")
            sha = hashlib.sha256(html_text.encode("utf-8")).hexdigest()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            text = seed["title"]
            fetch_status = f"fetch_failed:{type(exc).__name__}:{exc}"
            raw_text_path.write_text(text, encoding="utf-8")
        text_by_seed[seed["id"]] = text
        row = build_project_row(seed, text, raw_text_path, fetch_status)
        project_rows.append(row)
        project_rows.extend(expand_subprojects(seed, raw_text_path, fetch_status))
        evidence_rows.append(
            {
                "seed_id": seed["id"],
                "title": seed["title"],
                "url": seed["url"],
                "fetch_status": fetch_status,
                "raw_html_path": str(raw_html_path.relative_to(REPO_ROOT)) if raw_html_path.exists() else "",
                "raw_text_path": str(raw_text_path.relative_to(REPO_ROOT)),
                "sha256": sha,
                "review_status": row["review_status"],
            }
        )

    module_rows = extract_module_rows(project_rows, text_by_seed)
    score_rows = scoring_rows(project_rows, text_by_seed)
    comp_rows = competitor_rows(project_rows)

    write_csv(process_dir / "yifangbao_similar_projects.csv", project_rows, PROJECT_COLUMNS)
    write_csv(process_dir / "yifangbao_product_module_signals.csv", module_rows, ["project_id", "project_name", "module", "matched_terms", "evidence", "source_url"])
    write_csv(process_dir / "yifangbao_scoring_compliance_signals.csv", score_rows, ["project_id", "project_name", "stage", "scoring_or_compliance_terms", "evidence", "source_url"])
    write_csv(process_dir / "yifangbao_competitor_signals.csv", comp_rows, ["company_name", "project_id", "project_name", "stage", "role_hint", "source_url"])
    write_csv(trace_dir / "yifangbao_public_page_evidence.csv", evidence_rows, ["seed_id", "title", "url", "fetch_status", "raw_html_path", "raw_text_path", "sha256", "review_status"])

    workbook_path = final_dir / "乙方宝校园食安相似项目_结构化分析.xlsx"
    report_path = final_dir / "乙方宝校园食安相似项目_分析报告.md"
    write_workbook(workbook_path, project_rows, module_rows, score_rows, comp_rows, evidence_rows)
    write_report(report_path, project_rows, module_rows, score_rows, comp_rows, evidence_rows)
    (trace_dir / "run_manifest.json").write_text(
        json.dumps(
            {
                "run_dir": str(run_dir),
                "records": len(project_rows),
                "seed_pages": len(SEEDS),
                "module_signals": len(module_rows),
                "competitor_signals": len(comp_rows),
                "workbook": str(workbook_path),
                "report": str(report_path),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    if DELIVERABLE_ROOT.exists():
        shutil.rmtree(DELIVERABLE_ROOT)
    for sub in ["final", "process", "trace"]:
        shutil.copytree(run_dir / sub, DELIVERABLE_ROOT / sub)
    (DELIVERABLE_ROOT / "README.md").write_text(
        "# 乙方宝校园食安相似项目沉淀\n\n"
        "本目录由 `build_yifangbao_school_food_safety_similar_projects.py` 生成，"
        "用于补充海淀校园食安样表之外的公开乙方宝相似项目、产品模块、竞品信号和销售动作。\n\n"
        "- `final/`：业务可读工作簿与分析报告\n"
        "- `process/`：结构化 CSV 中间表\n"
        "- `trace/`：公开页证据、抓取状态和运行清单\n",
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "run_dir": str(run_dir),
                "deliverable_dir": str(DELIVERABLE_ROOT),
                "records": len(project_rows),
                "seed_pages": len(SEEDS),
                "module_signals": len(module_rows),
                "competitor_signals": len(comp_rows),
                "workbook": str(workbook_path),
                "report": str(report_path),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
