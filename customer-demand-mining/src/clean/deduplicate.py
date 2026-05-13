from __future__ import annotations


def dedupe_by_key(rows: list[dict[str, str]], key_fields: list[str]) -> list[dict[str, str]]:
    seen: set[tuple[str, ...]] = set()
    out: list[dict[str, str]] = []
    for row in rows:
        key = tuple(str(row.get(field, "")).strip() for field in key_fields)
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out
