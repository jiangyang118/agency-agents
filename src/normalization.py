from __future__ import annotations

import hashlib
import math
import re
from typing import Any

import pandas as pd


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    return str(value).strip()


def normalize_name(value: Any) -> str:
    text = clean_text(value)
    text = re.sub(r"（原标题：.*?）", "", text)
    text = re.sub(r"\(该信息已更新即将删除\)", "", text)
    text = re.sub(r"[【】\[\]（）()《》\"'“”‘’\s]+", "", text)
    text = re.sub(r"(招标公告|中标公告|成交公告|合同公告|采购意向|竞争性磋商公告|公开招标公告|结果公告)$", "", text)
    return text[:120]


def project_key(project_name: Any, buyer_name: Any, province: Any, amount: Any, publish_date: Any) -> str:
    date = parse_date(publish_date)
    year_month = ""
    if pd.notna(date):
        year_month = f"{date.year}-{date.month:02d}"
    amount_bucket = ""
    try:
        val = float(amount)
        if not math.isnan(val):
            amount_bucket = str(int(val // 100000))
    except Exception:
        pass
    base = "|".join(
        [
            normalize_name(project_name),
            normalize_name(buyer_name),
            clean_text(province),
            amount_bucket,
            year_month,
        ]
    )
    return hashlib.sha1(base.encode("utf-8")).hexdigest()[:14]


def parse_amount(value: Any, default_unit: str = "yuan") -> float | None:
    text = clean_text(value)
    if not text:
        return None
    text = text.replace(",", "").replace("，", "")
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        return None
    num = float(match.group())
    unit_text = text
    unit = default_unit
    if "亿元" in unit_text or unit_text.endswith("亿"):
        unit = "yi"
    elif "万元" in unit_text or unit_text.endswith("万"):
        unit = "wan"
    elif "元" in unit_text:
        unit = "yuan"
    if unit in {"wan", "万元"}:
        return num * 10000
    if unit in {"yi", "亿元", "亿"}:
        return num * 100000000
    return num


def parse_date(value: Any) -> pd.Timestamp | pd.NaT:
    text = clean_text(value)
    if not text:
        return pd.NaT
    return pd.to_datetime(text, errors="coerce")


def normalize_stage(value: Any) -> str:
    text = clean_text(value)
    if not text:
        return "其他"
    mapping = [
        ("采购意向", "采购意向"),
        ("意见征集", "意见征集"),
        ("重新招标", "重新招标"),
        ("废标", "废标公告"),
        ("流标", "流标公告"),
        ("候选", "候选人公示"),
        ("合同", "合同公告"),
        ("验收", "验收合同"),
        ("中标", "中标通知"),
        ("成交", "中标通知"),
        ("招标预告", "招标预告"),
        ("招标", "招标公告"),
    ]
    for key, label in mapping:
        if key in text:
            return label
    return text


def map_buyer_type(value: Any) -> str:
    text = clean_text(value)
    if text in {"教育/学校", "学校", "教育局", "学校/教育"}:
        return "学校/教育局"
    if text in {"政府/机关事业", "机关事业", "政府"}:
        return "政府/机关事业"
    if text in {"医院", "医疗"}:
        return "医院"
    if text in {"企业园区/物业", "企业", "园区"}:
        return "企业园区/物业"
    if text in {"金融/银行", "银行"}:
        return "金融/银行"
    if text in {"军队/部队", "部队"}:
        return "军队/部队"
    if text in {"社区/养老", "养老"}:
        return "社区/养老"
    return text or "其他"


def join_unique(values: list[Any]) -> str:
    out: list[str] = []
    for value in values:
        for part in re.split(r"[;；,，|/、]+", clean_text(value)):
            part = part.strip()
            if part and part not in out:
                out.append(part)
    return "；".join(out)


def split_multi(value: Any) -> list[str]:
    text = clean_text(value)
    if not text:
        return []
    return [p.strip() for p in re.split(r"[;；,，|]+", text) if p.strip()]
