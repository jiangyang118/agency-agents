import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const buildDir = "/Users/jack/code/099-github/agency-agents/outputs/policy-original-list/build_20260623";
const outputDir = "/Users/jack/code/099-github/agency-agents/outputs/policy-original-list";
const dataPath = path.join(buildDir, "policy_rows_requirements.json");
const outputPath = path.join(outputDir, "智慧食堂政策原文与要求全量清单_20260623_含北京.xlsx");

const data = JSON.parse(await fs.readFile(dataPath, "utf8"));
const workbook = Workbook.create();

const colors = {
  dark: "#174E52",
  mid: "#2F7E79",
  pale: "#E7F3F1",
  beige: "#F7F4EA",
  line: "#D8E2DF",
  warn: "#FFF4D6",
  blue: "#EAF2FF",
};

function colLetter(n) {
  let s = "";
  while (n > 0) {
    const m = (n - 1) % 26;
    s = String.fromCharCode(65 + m) + s;
    n = Math.floor((n - m) / 26);
  }
  return s;
}

function asMatrix(headers, rows, keys) {
  return [headers, ...rows.map((r) => keys.map((k) => r[k] ?? ""))];
}

function setupSheet(sheet, title, note, headers, rows, keys, tableName, widthMap = {}) {
  sheet.showGridLines = false;
  const colCount = headers.length;
  const lastCol = colLetter(colCount);
  sheet.getRange(`A1:${lastCol}1`).merge();
  sheet.getRange("A1").values = [[title]];
  sheet.getRange("A1").format = {
    fill: colors.dark,
    font: { bold: true, color: "#FFFFFF", size: 14 },
  };
  sheet.getRange("A1").format.rowHeight = 28;

  sheet.getRange(`A2:${lastCol}2`).merge();
  sheet.getRange("A2").values = [[note]];
  sheet.getRange("A2").format = {
    fill: colors.pale,
    font: { color: "#243B3A", size: 10 },
    wrapText: true,
  };
  sheet.getRange("A2").format.rowHeight = 34;

  const matrix = asMatrix(headers, rows, keys);
  const startRow = 4;
  const endRow = startRow + matrix.length - 1;
  sheet.getRange(`A${startRow}:${lastCol}${endRow}`).values = matrix;
  sheet.getRange(`A${startRow}:${lastCol}${startRow}`).format = {
    fill: colors.mid,
    font: { bold: true, color: "#FFFFFF" },
    wrapText: true,
    verticalAlignment: "center",
  };
  sheet.getRange(`A${startRow}:${lastCol}${endRow}`).format.borders = {
    preset: "all",
    style: "thin",
    color: colors.line,
  };
  sheet.getRange(`A${startRow + 1}:${lastCol}${endRow}`).format = {
    font: { size: 10, color: "#172625" },
    wrapText: true,
    verticalAlignment: "top",
  };
  if (rows.length > 0) {
    const table = sheet.tables.add(`A${startRow}:${lastCol}${endRow}`, true, tableName);
    table.style = "TableStyleMedium2";
    table.showFilterButton = true;
  }
  sheet.freezePanes.freezeRows(4);
  for (let c = 1; c <= colCount; c += 1) {
    const letter = colLetter(c);
    const width = widthMap[headers[c - 1]] ?? 18;
    sheet.getRange(`${letter}:${letter}`).format.columnWidth = width;
  }
  sheet.getRange(`A${startRow + 1}:A${Math.max(endRow, startRow + 1)}`).setNumberFormat("@");
  return sheet;
}

const policyRows = data.rows.map((r) => ({
  "序号": r["全量序号"],
  "来源分组": r["Sheet"],
  "表内序号": r["表内序号"],
  "政策日期": r["政策日期（抽象）"],
  "政策名称/原文": r["原文"],
  "政策关键点": r["政策关键点"],
  "原链接": r["链接"],
  "下载状态": r["下载状态"],
  "本地原文文件": r["本地文件"],
  "文件大小KB": r["文件大小KB"],
  "备注": r["备注"],
}));

const reqRows = data.requirements.map((r, i) => ({
  "要求序号": i + 1,
  "政策序号": r["全量序号"],
  "来源分组": r["Sheet"],
  "政策日期": r["政策日期"],
  "政策名称/原文": r["政策名称"],
  "要求来源": r["要求来源"],
  "要求类别": r["要求类别"],
  "要求明细": r["要求明细"],
  "原链接": r["链接"],
  "本地原文文件": r["本地文件"],
  "下载状态": r["下载状态"],
}));

const beijingPolicyRows = data.beijing_policies.map((r, i) => ({
  "北京序号": i + 1,
  ...r,
}));

const beijingReqRows = data.beijing_requirements.map((r, i) => ({
  "北京要求序号": i + 1,
  ...r,
}));

const focusRows = policyRows.filter((r) => {
  const hay = `${r["来源分组"]} ${r["政策名称/原文"]} ${r["政策关键点"]}`;
  return /校园|学校|托幼|幼儿园|明厨亮灶/.test(hay);
});

const summary = workbook.worksheets.add("阅读说明");
summary.showGridLines = false;
summary.getRange("A1:H1").merge();
summary.getRange("A1").values = [["智慧食堂政策原文与要求全量清单"]];
summary.getRange("A1").format = { fill: colors.dark, font: { bold: true, color: "#FFFFFF", size: 16 } };
summary.getRange("A1").format.rowHeight = 32;
summary.getRange("A3:B10").values = [
  ["生成日期", "2026-06-23"],
  ["全量政策原文", policyRows.length],
  ["全量要求拆解", reqRows.length],
  ["北京相关政策", beijingPolicyRows.length],
  ["北京要求拆解", beijingReqRows.length],
  ["校园/学校/托幼重点", focusRows.length],
  ["源工作簿", data.source_workbook],
  ["说明", "全量要求由表内政策关键点和已下载本地原文按关键词抽取，适合做销售资料、投标需求拆解和产品功能映射；北京 sheet 是新增地方政策入口，需用于正式引用前人工复核原文。"],
];
summary.getRange("A3:B10").format = { wrapText: true, verticalAlignment: "top" };
summary.getRange("A3:A10").format = { fill: colors.pale, font: { bold: true } };
summary.getRange("A3:B10").format.borders = { preset: "all", style: "thin", color: colors.line };
summary.getRange("A:A").format.columnWidth = 20;
summary.getRange("B:B").format.columnWidth = 100;

setupSheet(
  workbook.worksheets.add("全量政策原文"),
  "全量政策原文",
  "保留 67 条源政策记录、链接、下载状态和本地原文文件路径。",
  ["序号", "来源分组", "表内序号", "政策日期", "政策名称/原文", "政策关键点", "原链接", "下载状态", "本地原文文件", "文件大小KB", "备注"],
  policyRows,
  ["序号", "来源分组", "表内序号", "政策日期", "政策名称/原文", "政策关键点", "原链接", "下载状态", "本地原文文件", "文件大小KB", "备注"],
  "AllPolicyTable",
  { "政策名称/原文": 44, "政策关键点": 70, "原链接": 48, "本地原文文件": 64, "来源分组": 18 }
);

setupSheet(
  workbook.worksheets.add("全量要求拆解"),
  "全量要求拆解",
  "从表内关键点和本地原文抽取要求句，尽量多保留“应当/不得/必须/落实/建立/推进/明厨亮灶/留样/采购/营养”等要求。",
  ["要求序号", "政策序号", "来源分组", "政策日期", "政策名称/原文", "要求来源", "要求类别", "要求明细", "原链接", "本地原文文件", "下载状态"],
  reqRows,
  ["要求序号", "政策序号", "来源分组", "政策日期", "政策名称/原文", "要求来源", "要求类别", "要求明细", "原链接", "本地原文文件", "下载状态"],
  "AllRequirementTable",
  { "政策名称/原文": 42, "要求明细": 90, "原链接": 42, "本地原文文件": 56, "要求类别": 18 }
);

setupSheet(
  workbook.worksheets.add("北京相关政策"),
  "北京相关政策",
  "北京单独 sheet：原全量包未命中北京，本页补入北京教育、市场监管、区级政策入口，正式引用前请复核原文页面。",
  ["北京序号", "政策日期", "政策名称", "来源层级", "来源机构", "链接", "命中原因", "关键要求", "适用场景", "证据等级"],
  beijingPolicyRows,
  ["北京序号", "政策日期", "政策名称", "来源层级", "来源机构", "链接", "命中原因", "关键要求", "适用场景", "证据等级"],
  "BeijingPolicyTable",
  { "政策名称": 54, "链接": 48, "关键要求": 72, "适用场景": 44, "命中原因": 36 }
);

setupSheet(
  workbook.worksheets.add("北京要求拆解"),
  "北京要求拆解",
  "北京政策要求拆解，用于单独做北京校园餐/学校食堂/阳光餐饮/校外供餐销售方案。",
  ["北京要求序号", "北京序号", "政策日期", "政策名称", "要求类别", "要求明细", "链接", "证据等级"],
  beijingReqRows,
  ["北京要求序号", "北京序号", "政策日期", "政策名称", "要求类别", "要求明细", "链接", "证据等级"],
  "BeijingRequirementTable",
  { "政策名称": 54, "要求明细": 86, "链接": 50, "要求类别": 18 }
);

setupSheet(
  workbook.worksheets.add("校园食堂重点"),
  "校园食堂重点",
  "按校园、学校、托幼、幼儿园、明厨亮灶筛出的重点政策，便于先看最贴近智慧食堂销售与投标的内容。",
  ["序号", "来源分组", "表内序号", "政策日期", "政策名称/原文", "政策关键点", "原链接", "下载状态", "本地原文文件"],
  focusRows,
  ["序号", "来源分组", "表内序号", "政策日期", "政策名称/原文", "政策关键点", "原链接", "下载状态", "本地原文文件"],
  "CampusFocusTable",
  { "政策名称/原文": 48, "政策关键点": 76, "原链接": 48, "本地原文文件": 64 }
);

const sourceRows = [
  ["类型", "路径/说明"],
  ["整理源工作簿", data.source_workbook],
  ["原始政策梳理表", "/Users/jack/同步空间/cpt/08_商务合作_会议培训_市场资讯/011_市场资讯/智慧食堂政策梳理_20260616.xlsx"],
  ["原文下载清单", "/Users/jack/同步空间/cpt/08_商务合作_会议培训_市场资讯/011_市场资讯/智慧食堂政策原文_20260616/政策原文下载清单_20260616.xlsx"],
  ["原文文件夹", "/Users/jack/同步空间/cpt/08_商务合作_会议培训_市场资讯/011_市场资讯/智慧食堂政策原文_20260616/原文文件/"],
  ["抽取限制", "原文要求抽取依赖关键词和前 12 页 PDF 文本，适合扩展阅读和初筛；正式投标/对外引用时应回到原链接或本地原文逐条复核。"],
  ["北京补充限制", "北京相关政策为本轮新增官方/准官方链接入口；原源表未包含北京命中行。"],
];
const source = workbook.worksheets.add("来源与限制");
source.showGridLines = false;
source.getRange("A1:B1").values = [["类型", "路径/说明"]];
source.getRange(`A1:B${sourceRows.length}`).values = sourceRows;
source.getRange("A1:B1").format = { fill: colors.mid, font: { bold: true, color: "#FFFFFF" } };
source.getRange(`A1:B${sourceRows.length}`).format = { wrapText: true, verticalAlignment: "top" };
source.getRange(`A1:B${sourceRows.length}`).format.borders = { preset: "all", style: "thin", color: colors.line };
source.getRange("A:A").format.columnWidth = 22;
source.getRange("B:B").format.columnWidth = 110;
source.tables.add(`A1:B${sourceRows.length}`, true, "SourceLimitTable");

for (const sheetName of ["阅读说明", "全量政策原文", "全量要求拆解", "北京相关政策", "北京要求拆解", "校园食堂重点", "来源与限制"]) {
  await workbook.render({ sheetName, range: "A1:J25", scale: 1, format: "png" });
}

const errorScan = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 50 },
  maxChars: 2000,
});
console.log(errorScan.ndjson);

await fs.mkdir(outputDir, { recursive: true });
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(outputPath);
