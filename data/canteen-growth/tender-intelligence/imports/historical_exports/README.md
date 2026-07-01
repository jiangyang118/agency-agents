# Historical Tender Exports

This directory stores project-local copies of external historical tender datasets.

The current canonical import is:

- `yifangbao_smart_canteen_tender_2023_2025.xls`

It was copied from NotebookLM/ChatGPT intake output and is treated as an authorized or user-provided historical export. Use this project-local copy for future imports instead of reading from `notebooklm-mcp/output/chatgpt-intake`.

Import command:

```bash
python3 data/canteen-growth/tender-intelligence/scripts/collect_daily_tenders.py \
  --import-historical-tender-file data/canteen-growth/tender-intelligence/imports/historical_exports/yifangbao_smart_canteen_tender_2023_2025.xls
```

After import, rebuilds should include:

- `runs/master/history/historical_tender_records.csv`
- `runs/master/smart_canteen_tender_master.xlsx`
- `runs/master/by_year/smart_canteen_tender_YYYY.xlsx`

See `manifest.json` for source paths, SHA-256, detected columns, row counts, and date coverage.
