from __future__ import annotations

import csv
import html
import re
import shutil
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pypdf import PdfReader


ROOT = Path("/Users/jack/code/099-github/agency-agents")
SOURCE_XLSX = ROOT / "outputs/policy-original-list/智慧食堂政策原文与要求全量清单_20260623_含北京.xlsx"
OUT_DIR = ROOT / "outputs/policy-original-list/policy_original_corpus_20260623"
ORIGINAL_DIR = OUT_DIR / "original_files"
MARKDOWN_DIR = OUT_DIR / "markdown"
TEXT_DIR = OUT_DIR / "text"


class HTMLTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skip = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style", "noscript"}:
            self.skip = True
        if tag in {"h1", "h2", "h3", "h4", "p", "br", "div", "li", "tr", "section", "article"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"}:
            self.skip = False
        if tag in {"h1", "h2", "h3", "h4", "p", "div", "li", "tr", "section", "article"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)

    def text(self) -> str:
        raw = html.unescape("".join(self.parts))
        return normalize_text(raw)


@dataclass
class PolicyFile:
    seq: str
    group: str
    date: str
    name: str
    key_points: str
    source_url: str
    status: str
    local_path: Path
    file_size_kb: str
    note: str


def normalize_text(text: str) -> str:
    text = text.replace("\u3000", " ")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n[ \t]+", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    lines = [line.strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    return "\n".join(lines).strip()


def safe_name(text: str, limit: int = 72) -> str:
    text = re.sub(r"[\\/:*?\"<>|]+", "_", text)
    text = re.sub(r"\s+", "_", text).strip("._ ")
    return text[:limit] or "policy"


def read_policy_rows() -> list[PolicyFile]:
    wb = load_workbook(SOURCE_XLSX, read_only=True, data_only=True)
    ws = wb["全量政策原文"]
    rows = list(ws.iter_rows(values_only=True))
    header_idx = None
    headers: list[str] = []
    for i, row in enumerate(rows):
        values = ["" if v is None else str(v) for v in row]
        if "本地原文文件" in values and "政策名称/原文" in values:
            header_idx = i
            headers = values
            break
    if header_idx is None:
        raise RuntimeError("Cannot find policy table header")
    idx = {name: pos for pos, name in enumerate(headers) if name}
    policies: list[PolicyFile] = []
    seen: set[Path] = set()
    for row in rows[header_idx + 1 :]:
        values = ["" if v is None else str(v) for v in row]

        def get(name: str) -> str:
            pos = idx.get(name)
            if pos is None or pos >= len(values):
                return ""
            return values[pos]

        local = get("本地原文文件")
        if not local:
            continue
        path = Path(local)
        if path in seen:
            continue
        seen.add(path)
        policies.append(
            PolicyFile(
                seq=get("序号"),
                group=get("来源分组"),
                date=get("政策日期"),
                name=get("政策名称/原文"),
                key_points=get("政策关键点"),
                source_url=get("原链接"),
                status=get("下载状态"),
                local_path=path,
                file_size_kb=get("文件大小KB"),
                note=get("备注"),
            )
        )
    return policies


def extract_text(path: Path) -> tuple[str, str]:
    suffix = path.suffix.lower()
    if suffix in {".html", ".htm"}:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        parser = HTMLTextParser()
        parser.feed(raw)
        return parser.text(), "html_parser"
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        pages = []
        for i, page in enumerate(reader.pages, 1):
            try:
                text = page.extract_text() or ""
            except Exception as exc:  # noqa: BLE001
                text = f"[第 {i} 页抽取失败：{exc}]"
            if text.strip():
                pages.append(f"## 第 {i} 页\n\n{normalize_text(text)}")
        return "\n\n".join(pages).strip(), "pypdf"
    return normalize_text(path.read_text(encoding="utf-8", errors="ignore")), "text"


def source_link_to_markdown(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme in {"http", "https"}:
        return f"[原链接]({url})"
    if Path(url).exists():
        return f"[来源文件](file://{url})"
    return url


def build() -> None:
    for directory in [ORIGINAL_DIR, MARKDOWN_DIR, TEXT_DIR]:
        directory.mkdir(parents=True, exist_ok=True)

    policies = read_policy_rows()
    manifest_rows = []
    combined_parts = [
        "# 智慧食堂政策原文分析语料库",
        "",
        f"- 来源工作簿：`{SOURCE_XLSX}`",
        f"- 原文数量：{len(policies)}",
        "- 说明：本文件由本地 HTML/PDF 原文抽取生成，适合初步分析；正式引用请回到原文件或原链接复核。",
        "",
    ]

    for index, policy in enumerate(policies, 1):
        if not policy.local_path.exists():
            extracted = ""
            method = "missing"
            original_copy = ""
        else:
            stem = f"{index:03d}_{safe_name(policy.group)}_{safe_name(policy.date)}_{safe_name(policy.name)}"
            original_copy_path = ORIGINAL_DIR / f"{stem}{policy.local_path.suffix.lower()}"
            shutil.copy2(policy.local_path, original_copy_path)
            extracted, method = extract_text(policy.local_path)
            original_copy = str(original_copy_path)

            md_path = MARKDOWN_DIR / f"{stem}.md"
            txt_path = TEXT_DIR / f"{stem}.txt"
            source_md = source_link_to_markdown(policy.source_url)
            md_body = "\n".join(
                [
                    f"# {policy.name}",
                    "",
                    f"- 序号：{policy.seq}",
                    f"- 分组：{policy.group}",
                    f"- 日期：{policy.date}",
                    f"- 下载状态：{policy.status}",
                    f"- 抽取方式：{method}",
                    f"- 原链接：{policy.source_url}",
                    f"- 本地原文件：`{policy.local_path}`",
                    f"- 语料包原文件：`{original_copy_path}`",
                    "",
                    "## 政策关键点",
                    "",
                    policy.key_points or "（源表未填写）",
                    "",
                    "## 原文抽取",
                    "",
                    extracted or "（未抽取到正文）",
                    "",
                ]
            )
            md_path.write_text(md_body, encoding="utf-8")
            txt_path.write_text(extracted, encoding="utf-8")

            combined_parts.extend(
                [
                    f"# {index:03d}. {policy.name}",
                    "",
                    f"- 分组：{policy.group}",
                    f"- 日期：{policy.date}",
                    f"- 原链接：{source_md or policy.source_url}",
                    f"- 原文件：`{original_copy_path}`",
                    f"- Markdown：`{md_path}`",
                    "",
                    "## 政策关键点",
                    "",
                    policy.key_points or "（源表未填写）",
                    "",
                    "## 原文",
                    "",
                    extracted or "（未抽取到正文）",
                    "",
                    "---",
                    "",
                ]
            )

        manifest_rows.append(
            {
                "序号": index,
                "源表序号": policy.seq,
                "分组": policy.group,
                "日期": policy.date,
                "政策名称": policy.name,
                "下载状态": policy.status,
                "抽取方式": method,
                "原链接": policy.source_url,
                "源本地路径": str(policy.local_path),
                "语料包原文件": original_copy,
                "Markdown文件": str(MARKDOWN_DIR / f"{index:03d}_{safe_name(policy.group)}_{safe_name(policy.date)}_{safe_name(policy.name)}.md"),
                "TXT文件": str(TEXT_DIR / f"{index:03d}_{safe_name(policy.group)}_{safe_name(policy.date)}_{safe_name(policy.name)}.txt"),
                "正文字符数": len(extracted),
                "政策关键点": policy.key_points,
                "备注": policy.note,
            }
        )

    (OUT_DIR / "all_policy_originals_merged.md").write_text("\n".join(combined_parts), encoding="utf-8")

    headers = list(manifest_rows[0].keys()) if manifest_rows else []
    with (OUT_DIR / "policy_original_corpus_manifest.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        writer.writerows(manifest_rows)

    out_wb = Workbook()
    ws = out_wb.active
    ws.title = "原文语料索引"
    ws.append(headers)
    for row in manifest_rows:
        ws.append([row[h] for h in headers])
    header_fill = PatternFill("solid", fgColor="174E52")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    widths = {
        "序号": 8,
        "源表序号": 10,
        "分组": 18,
        "日期": 14,
        "政策名称": 46,
        "下载状态": 14,
        "抽取方式": 14,
        "原链接": 48,
        "源本地路径": 56,
        "语料包原文件": 56,
        "Markdown文件": 56,
        "TXT文件": 56,
        "正文字符数": 12,
        "政策关键点": 72,
        "备注": 20,
    }
    for col_idx, header in enumerate(headers, 1):
        letter = ws.cell(1, col_idx).column_letter
        ws.column_dimensions[letter].width = widths.get(header, 18)
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    out_wb.save(OUT_DIR / "policy_original_corpus_manifest.xlsx")

    readme = f"""# 智慧食堂政策原文分析语料库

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
"""
    (OUT_DIR / "README.md").write_text(readme, encoding="utf-8")

    total_chars = sum(row["正文字符数"] for row in manifest_rows)
    print(OUT_DIR)
    print("policies", len(policies))
    print("manifest_rows", len(manifest_rows))
    print("total_chars", total_chars)
    print("empty_text", sum(1 for row in manifest_rows if row["正文字符数"] == 0))


if __name__ == "__main__":
    build()
