from __future__ import annotations

from typing import Any

from .normalization import clean_text


def normalize_evidence(value: Any, best_layer: Any = "", detail_status: Any = "") -> str:
    text = " ".join([clean_text(value), clean_text(best_layer), clean_text(detail_status)])
    if not text:
        return "D"
    if any(k in text for k in ["A级", "A-", "public_source", "local_public", "公开源站", "本地公开", "附件"]):
        return "A"
    if any(k in text for k in ["B级", "B-", "authorized_export_body", "授权导出正文"]):
        return "B"
    if any(k in text for k in ["C级", "C-", "聚合", "候选", "candidate", "aggregate"]):
        return "C"
    if any(k in text for k in ["D级", "D-", "无详情", "blocked", "missing"]):
        return "D"
    return "B" if "evidence_found" in text else "D"


def confidence_score(evidence_level: str, relevance_level: str, has_detail: bool) -> float:
    base = {"A": 0.9, "B": 0.72, "C": 0.45, "D": 0.2}.get(evidence_level, 0.2)
    rel_adj = {"strong": 0.08, "medium": 0.03, "weak": -0.08, "irrelevant": -0.2}.get(relevance_level, 0)
    detail_adj = 0.05 if has_detail else -0.05
    return round(max(0, min(1, base + rel_adj + detail_adj)), 2)
