# Research Pack Ingestion Guide

`ingest-research-pack` 负责读取智慧营养健康餐厅研究包并生成本地知识库。

## 当前行为

- 读取 zip 文件目录。
- 记录每个来源文件的 `source_status`。
- 对 PDF 默认标记为 `indexed_low_text_extract_pending`。
- 生成产品能力、食安能力、营养依据、招投标市场和竞品样例 JSON。

## 命令

```bash
node ./bin/canteen-growth.js ingest-research-pack
node ./bin/canteen-growth.js ingest-research-pack --pack /path/to/research-pack.zip
```

## 后续增强

- PPTX 文本抽取。
- PDF 文本抽取和扫描件识别。
- 招投标 Excel 完整解析、去重和相关性评分。
