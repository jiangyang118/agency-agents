# Deal Evidence Guide

成交证据是 v0.4 的第一优先级。没有真实成交证据的能力，不能写成已成熟交付。

## 命令

```bash
node ./bin/canteen-growth.js ingest-deals
node ./bin/canteen-growth.js ingest-deals --file /path/to/deals.xlsx
```

## 当前控制口径

- 收入记录数：11。
- 合并项目数：10。
- 总金额：2951450。
- 2025 年：2390070。
- 2026 年：561380。
- 当前表无成本，不能判断毛利。

## 数据质量规则

- 保留 sourceFile 和 sourceRow。
- 总表金额和明细金额差异要打 warning。
- 对外版必须脱敏。
- 缺失销售、交付、成本、回款字段时，不补造。
