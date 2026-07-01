#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.cleaning import build_unified_table  # noqa: E402
from src.config import OUTPUT_DIR  # noqa: E402
from src.io_utils import ensure_dirs, write_table  # noqa: E402


def main() -> None:
    ensure_dirs(OUTPUT_DIR)
    df = build_unified_table()
    write_table(df, OUTPUT_DIR / "unified_smart_canteen_tender.csv")
    write_table(df, OUTPUT_DIR / "unified_smart_canteen_tender.xlsx")


if __name__ == "__main__":
    main()
