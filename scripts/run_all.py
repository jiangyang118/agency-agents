#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = [
    "00_inventory.py",
    "01_build_unified_table.py",
    "02_analyze_market.py",
    "03_analyze_region_buyer.py",
    "04_analyze_product_modules.py",
    "05_analyze_competitors.py",
    "06_analyze_price_budget.py",
    "07_analyze_cases.py",
    "08_analyze_bidding_strategy.py",
    "09_generate_sales_opportunities.py",
    "10_generate_report.py",
    "11_generate_charts.py",
]


def main() -> None:
    for script in SCRIPTS:
        path = ROOT / "scripts" / script
        print(f"==> {script}")
        subprocess.run([sys.executable, str(path)], cwd=ROOT, check=True)
    print("done")


if __name__ == "__main__":
    main()
