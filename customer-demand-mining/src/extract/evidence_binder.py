from __future__ import annotations


def bind_evidence(requirement_id: str, signals: list[dict[str, str]]) -> list[dict[str, str]]:
    evidence: list[dict[str, str]] = []
    for idx, signal in enumerate(signals, start=1):
        evidence.append(
            {
                "evidence_id": f"ev-{requirement_id}-{idx}",
                "requirement_id": requirement_id,
                "project_id": signal.get("project_id", ""),
                "source_type": signal.get("source_type", ""),
                "source_file": signal.get("source_file", ""),
                "message_id": signal.get("message_id", ""),
                "quote": signal.get("quote", ""),
                "speaker": signal.get("speaker", ""),
                "message_time": signal.get("message_time", ""),
                "confidence": "客户明确原话" if signal.get("speaker_role", "").startswith("客户") else "交付/售后记录",
            }
        )
    return evidence
