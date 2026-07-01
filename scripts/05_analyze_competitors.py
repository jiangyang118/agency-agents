#!/usr/bin/env python3
from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.analysis import write_competitor_analysis
from src.config import OUTPUT_DIR
write_competitor_analysis(pd.read_csv(OUTPUT_DIR / "unified_smart_canteen_tender.csv"))
