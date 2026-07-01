#!/usr/bin/env python3
from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import OUTPUT_DIR
from src.report_utils import generate_report, write_data_quality_report
df = pd.read_csv(OUTPUT_DIR / "unified_smart_canteen_tender.csv")
generate_report(df)
write_data_quality_report(df)
