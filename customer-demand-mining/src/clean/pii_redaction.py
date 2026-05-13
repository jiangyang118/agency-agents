from __future__ import annotations

import re


PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def redact_pii(text: str) -> str:
    text = PHONE_RE.sub("[手机号]", text)
    text = EMAIL_RE.sub("[邮箱]", text)
    return text
