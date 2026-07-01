# 智慧食堂政策原文分析语料库

生成时间：2026-06-23

## 内容

- `original_files/`：57 个原始 HTML/PDF 文件副本
- `markdown/`：57 个逐篇 Markdown 原文，含元数据、政策关键点、正文抽取
- `text/`：57 个逐篇 TXT 正文
- `all_policy_originals_merged.md`：全量合并 Markdown，适合直接给模型/NotebookLM/检索工具分析
- `policy_original_corpus_manifest.xlsx`：索引表，含原链接、本地路径、Markdown/TXT 路径、正文字符数
- `policy_original_corpus_manifest.csv`：同上 CSV 版

## 使用建议

1. 想逐篇读：打开 `markdown/` 目录。
2. 想整体分析：打开或上传 `all_policy_originals_merged.md`。
3. 想筛选来源和文件：打开 `policy_original_corpus_manifest.xlsx`。

## 注意

正文由本地 HTML/PDF 自动抽取生成。PDF 版式复杂时可能存在换行、页眉页脚或少量识别噪声；正式对外引用请回到 `original_files/` 或源链接核验。
