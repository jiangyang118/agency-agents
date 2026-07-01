# 追溯层

这里用于验证，不用于日常阅读。

- `authorized_export_file_manifest.csv`：文件级追溯主表。
- `source_files/`：本交付包内的原始导出文件快照。
- `quality_and_coverage.csv`：覆盖质量、行数和“非平台全量”的边界说明。
- `run_manifest.json`：本次生成路径、行数和输出文件的机器清单。

验证顺序：

1. 在最终工作簿里找到要验证的项目。
2. 看 `source_urls` 和 `source_ids`。
3. 如果要验证源文件，打开 `authorized_export_file_manifest.csv`，用文件名和 SHA256 对应到 `source_files/`。
4. 如果要验证去重逻辑，看最终工作簿里的 `重复合并记录`。

