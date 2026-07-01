#!/usr/bin/env node
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const input = process.argv[2];
const outBase = process.argv[3];

if (!input || !outBase) {
  console.error('Usage: node render_consulting_infographic_pdf.cjs <input.md> <output-base>');
  process.exit(1);
}

const md = fs.readFileSync(input, 'utf8');
fs.mkdirSync(path.dirname(outBase), { recursive: true });

function extractCoverage(text) {
  const match = text.match(/覆盖周期[:：]\s*(\d{4})-(\d{2})-(\d{2})\s*至\s*(\d{4})-(\d{2})-(\d{2})/);
  if (!match) return '智慧食堂市场资讯周报';
  return `${match[1]}.${match[2]}.${match[3]}-${match[4]}.${match[5]}.${match[6]}`;
}

const coverageLabel = extractCoverage(md);

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function splitSlides(text) {
  return text
    .split(/(?=^# 第\d+页\s*$)/m)
    .map((chunk) => chunk.trim())
    .filter((chunk) => /^# 第\d+页\s*$/m.test(chunk))
    .map((chunk) => {
      const header = chunk.match(/^# 第(\d+)页\s*$/m);
      const index = Number(header[1]);
      const body = chunk.replace(/^# 第\d+页\s*$/m, '').replace(/\n---\s*$/g, '').trim();
      const titleMatch = body.match(/^【(.+?)】\s*/);
      const title = titleMatch ? titleMatch[1].trim() : `第${index}页`;
      const rest = titleMatch ? body.slice(titleMatch[0].length).trim() : body;
      return parseSlide(index, title, rest);
    });
}

function parseSlide(index, title, body) {
  const imageIdx = body.indexOf('【配图建议】');
  const contentRaw = imageIdx >= 0 ? body.slice(0, imageIdx).trim() : body.trim();
  const imageRaw = imageIdx >= 0 ? body.slice(imageIdx).trim() : '';
  const sourceMatch = contentRaw.match(/来源：(.+?)(?:\n|$)/);
  const source = sourceMatch ? sourceMatch[1].trim() : '';
  const content = contentRaw.replace(/来源：.+?(?:\n|$)/g, '').trim();
  const paragraphs = content.split(/\n{2,}/).map((p) => p.trim()).filter(Boolean);
  const images = imageRaw
    .split('\n')
    .map((line) => line.replace(/^-\s*/, '').trim())
    .filter((line) => line && !line.startsWith('【'));
  return { index, title, paragraphs, source, images };
}

function sectionName(index) {
  if (index <= 7) return '宏观要闻';
  if (index <= 18) return '行业趋势';
  if (index <= 24) return '消费洞察';
  return '结束页';
}

function kindOf(slide) {
  if (slide.index === 1) return 'cover';
  if (slide.index === 2) return 'toc';
  if (/^PART/.test(slide.title)) return 'divider';
  if (slide.title === 'THANKS') return 'thanks';
  if (slide.index >= 4 && slide.index <= 7) return 'policy';
  if (slide.index >= 9 && slide.index <= 18) return 'industry';
  if (slide.index >= 20 && slide.index <= 24) return 'insight';
  return 'overview';
}

function pickMetric(text, index) {
  const metric = text.match(/(\d+(?:\.\d+)?%|\d+(?:\.\d+)?亿元|\d+(?:\.\d+)?万|\d+(?:\.\d+)?g|\d+(?:\.\d+)?mg|超\d+(?:\.\d+)?亿|超过\d+(?:\.\d+)?亿)/);
  return metric ? metric[1] : `P${String(index).padStart(2, '0')}`;
}

function normalize(text) {
  return text
    .replace(/《[^》]+》/g, '')
    .replace(/https?:\/\/\S+/g, '')
    .replace(/\s+/g, '')
    .trim();
}

function shortClause(text, max = 20) {
  const clean = normalize(text);
  if (clean.length <= max) return clean;
  return clean;
}

function completeBulletsFrom(text, limit = 2) {
  const clean = normalize(text);
  const sentences = clean
    .split(/[。；;]/)
    .map((part) => part.trim())
    .filter((part) => part.length >= 4);
  const parts = sentences.length ? sentences : clean
    .split(/[，,：:]/)
    .map((part) => part.trim())
    .filter((part) => part.length >= 4);
  const unique = [];
  for (const part of parts) {
    if (!unique.includes(part)) unique.push(part);
    if (unique.length >= limit) break;
  }
  while (unique.length < limit) unique.push('信息需持续跟踪');
  return unique;
}

function conclusion(slide, kind) {
  const joined = slide.paragraphs.join('');
  if (kind === 'policy') return '监管要求正在转化为智慧食堂建设入口。';
  if (kind === 'industry') return '竞争焦点已从单点设备转向全场景方案。';
  if (kind === 'insight') return '增长机会取决于合规、效率与体验的同时满足。';
  if (/PART 01/.test(slide.title)) return '政策信号决定客户采购优先级。';
  if (/PART 02/.test(slide.title)) return '项目动态正在抬高方案完整度要求。';
  if (/PART 03/.test(slide.title)) return '用户洞察要转化为产品与销售动作。';
  return shortClause(joined || slide.title, 28);
}

function cardLabels(kind) {
  if (kind === 'policy') return ['事实', '影响', '判断'];
  if (kind === 'industry') return ['动作', '模式', '信号'];
  if (kind === 'insight') return ['结论', '数据', '启示'];
  return ['主线', '证据', '动作'];
}

function renderBulletList(items) {
  return `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>`;
}

function renderMain(slide, kind) {
  const ps = slide.paragraphs;
  const labels = cardLabels(kind);
  const metric = pickMetric(ps.join(''), slide.index);
  const cards = labels.map((label, idx) => {
    const paragraph = ps[idx] || ps[ps.length - 1] || slide.title;
    return `
      <div class="card">
        <div class="card-title">${escapeHtml(label)}</div>
        ${renderBulletList(completeBulletsFrom(paragraph, 2))}
      </div>`;
  }).join('');

  return `
    <div class="key-strip">
      <div>
        <div class="eyebrow">KEY FACT</div>
        <div class="metric">${escapeHtml(metric)}</div>
      </div>
      <div class="caption">${escapeHtml(slide.images[0] || sectionName(slide.index))}</div>
    </div>
    <div class="content-grid">
      <main class="cards-grid">${cards}</main>
    </div>
    <div class="judgement">${escapeHtml(conclusion(slide, kind))}</div>`;
}

function renderCover(slide) {
  return `
    <div class="cover-layout">
      <div>
        <div class="eyebrow orange">SMART CANTEEN INTELLIGENCE</div>
        <h1>${escapeHtml(slide.title)}</h1>
        <p>${escapeHtml(normalize(slide.paragraphs.join('')).slice(0, 110))}</p>
      </div>
      <div class="cover-panel">
        ${['食安监管', '智慧运营', '用户体验'].map((label) => `
          <div class="mini-card">
            <strong>${label}</strong>
            <span>${label === '食安监管' ? '明厨亮灶 / 溯源' : label === '智慧运营' ? '结算 / 订餐' : '效率 / 营养'}</span>
          </div>`).join('')}
      </div>
    </div>
    <div class="judgement">这不是素材汇总，而是智慧食堂销售与产品判断的输入面板。</div>`;
}

function renderToc() {
  return `
    <div class="toc-layout">
      ${[
        ['01', '宏观要闻', '政策与监管信号'],
        ['02', '行业趋势', '项目与竞品动作'],
        ['03', '消费洞察', '用户与运营变化'],
      ].map(([num, title, desc]) => `
        <div class="toc-card">
          <span>${num}</span>
          <strong>${title}</strong>
          <p>${desc}</p>
        </div>`).join('')}
    </div>
    <div class="judgement">目录服务于管理层快速定位，而不是展示信息量。</div>`;
}

function renderDivider(slide, kind) {
  return `
    <div class="divider-layout">
      <div class="divider-number">${String(slide.index).padStart(2, '0')}</div>
      <div>
        <div class="eyebrow orange">SECTION</div>
        <h2>${escapeHtml(sectionName(slide.index))}</h2>
        ${renderBulletList(completeBulletsFrom(slide.paragraphs.join(''), 4))}
      </div>
    </div>
    <div class="judgement">${escapeHtml(conclusion(slide, kind))}</div>`;
}

function renderThanks() {
  return `
    <div class="thanks-layout">
      <div class="eyebrow orange">SMART CANTEEN INTELLIGENCE</div>
      <h1>THANKS</h1>
      <p>市场中心 · 智慧食堂周度信息图版</p>
    </div>
    <div class="judgement">下一步不是增加页数，而是把信号转成商机、产品与渠道动作。</div>`;
}

function renderSlide(slide) {
  const kind = kindOf(slide);
  const body = kind === 'cover'
    ? renderCover(slide)
    : kind === 'toc'
      ? renderToc()
      : kind === 'divider'
        ? renderDivider(slide, kind)
        : kind === 'thanks'
          ? renderThanks()
          : renderMain(slide, kind);
  return `
    <section class="slide">
      <header>
        <div class="page">PAGE ${String(slide.index).padStart(2, '0')}</div>
        <div class="section">${escapeHtml(sectionName(slide.index))}</div>
      </header>
      <div class="title-row">
        <h1>${escapeHtml(slide.title)}</h1>
      </div>
      ${body}
      <footer>
        <span>${escapeHtml(slide.source || '智慧食堂市场资讯周报 · 咨询信息图版')}</span>
        <span>${escapeHtml(coverageLabel)}</span>
      </footer>
    </section>`;
}

const slides = splitSlides(md);
const html = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>智慧食堂市场资讯周报_咨询信息图版</title>
<style>
@page { size: 1600px 900px; margin: 0; }
* { box-sizing: border-box; }
body {
  margin: 0;
  background: #F3F4F6;
  color: #111827;
  font-family: "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", "Microsoft YaHei", Arial, sans-serif;
}
.slide {
  width: 1600px;
  height: 900px;
  padding: 54px 72px 42px;
  position: relative;
  page-break-after: always;
  overflow: hidden;
  background: #FFFFFF;
}
.slide::before {
  content: "";
  position: absolute;
  left: 72px;
  right: 72px;
  top: 118px;
  height: 1px;
  background: #E5E7EB;
}
header, .title-row, .content-grid, .judgement, footer, .cover-layout, .toc-layout, .divider-layout, .thanks-layout {
  position: relative;
  z-index: 2;
}
header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 48px;
  color: #6B7280;
  font-size: 18px;
}
.page {
  font-weight: 700;
  color: #FF5011;
  letter-spacing: 0;
}
.section {
  padding: 8px 14px;
  border: 1px solid #E5E7EB;
  border-radius: 999px;
  color: #111827;
  background: #FFFFFF;
}
.title-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 160px;
  gap: 24px;
  margin-bottom: 28px;
}
.title-row::after {
  content: "";
  align-self: end;
  height: 6px;
  border-radius: 999px;
  background: #FF5011;
}
h1 {
  margin: 0;
  font-size: 44px;
  line-height: 1.16;
  font-weight: 780;
  letter-spacing: 0;
}
.key-strip {
  display: grid;
  grid-template-columns: 260px 1fr;
  gap: 22px;
  align-items: center;
  min-height: 88px;
  padding: 14px 24px;
  margin-bottom: 14px;
  background: #F3F4F6;
  border-radius: 16px;
  border: 1px solid #E5E7EB;
  box-shadow: 0 10px 26px rgba(17, 24, 39, 0.05);
}
.content-grid {
  height: 390px;
}
.key-strip, .card, .toc-card, .mini-card, .cover-panel, .divider-layout, .thanks-layout {
  border-radius: 16px;
  border: 1px solid #E5E7EB;
  box-shadow: 0 10px 26px rgba(17, 24, 39, 0.06);
}
.eyebrow {
  font-size: 13px;
  font-weight: 800;
  color: #6B7280;
  letter-spacing: 0;
  margin-bottom: 8px;
}
.orange { color: #FF5011; }
.metric {
  font-size: 42px;
  line-height: 1;
  font-weight: 820;
  color: #FF5011;
  margin-bottom: 0;
  word-break: break-all;
}
.caption {
  color: #6B7280;
  font-size: 20px;
  line-height: 1.38;
}
.cards-grid {
  display: grid;
  grid-template-rows: repeat(3, 1fr);
  gap: 10px;
  height: 100%;
}
.card {
  background: #FFFFFF;
  padding: 16px 24px;
  display: grid;
  grid-template-columns: 118px 1fr;
  gap: 20px;
  align-items: start;
  min-width: 0;
}
.card-title {
  font-size: 23px;
  font-weight: 800;
  color: #FF5011;
  margin-bottom: 0;
}
ul {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 7px;
}
li {
  font-size: 17px;
  line-height: 1.24;
  color: #111827;
  padding-left: 22px;
  position: relative;
}
li::before {
  content: "";
  position: absolute;
  left: 0;
  top: 8px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #FF5011;
}
.judgement {
  position: absolute;
  left: 72px;
  right: 72px;
  bottom: 84px;
  min-height: 58px;
  padding: 16px 22px;
  border-left: 6px solid #FF5011;
  background: #F3F4F6;
  border-radius: 0 16px 16px 0;
  font-size: 26px;
  line-height: 1.25;
  font-weight: 760;
}
footer {
  position: absolute;
  left: 72px;
  right: 72px;
  bottom: 36px;
  display: flex;
  justify-content: space-between;
  gap: 24px;
  color: #6B7280;
  font-size: 15px;
}
footer span:first-child {
  max-width: 1120px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.cover-layout {
  display: grid;
  grid-template-columns: 1fr 420px;
  gap: 32px;
  height: 548px;
  align-items: center;
}
.cover-layout h1 {
  font-size: 76px;
  max-width: 860px;
  margin-bottom: 24px;
}
.cover-layout p {
  max-width: 760px;
  color: #6B7280;
  font-size: 28px;
  line-height: 1.42;
  margin: 0;
}
.cover-panel {
  background: #F3F4F6;
  padding: 24px;
  display: grid;
  gap: 16px;
}
.mini-card {
  background: #FFFFFF;
  padding: 24px;
}
.mini-card strong {
  display: block;
  font-size: 28px;
  color: #111827;
  margin-bottom: 8px;
}
.mini-card span {
  font-size: 21px;
  color: #6B7280;
}
.toc-layout {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 22px;
  height: 548px;
}
.toc-card {
  padding: 34px;
  background: #FFFFFF;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.toc-card span {
  font-size: 76px;
  font-weight: 840;
  color: #FF5011;
}
.toc-card strong {
  font-size: 40px;
}
.toc-card p {
  margin: 0;
  font-size: 24px;
  color: #6B7280;
}
.divider-layout {
  height: 548px;
  background: #F3F4F6;
  padding: 48px;
  display: grid;
  grid-template-columns: 240px 1fr;
  gap: 48px;
  align-items: center;
}
.divider-number {
  font-size: 118px;
  line-height: 1;
  font-weight: 860;
  color: #FF5011;
}
.divider-layout h2 {
  font-size: 58px;
  margin: 0 0 28px;
}
.thanks-layout {
  height: 548px;
  background: #F3F4F6;
  padding: 60px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  text-align: center;
}
.thanks-layout h1 {
  font-size: 112px;
  color: #111827;
}
.thanks-layout p {
  color: #6B7280;
  font-size: 26px;
}
</style>
</head>
<body>
${slides.map(renderSlide).join('\n')}
</body>
</html>`;

const htmlPath = `${outBase}.html`;
const pdfPath = `${outBase}.pdf`;
const previewPath = `${outBase}_preview.png`;
fs.writeFileSync(htmlPath, html, 'utf8');

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1 });
  await page.goto(`file://${htmlPath}`, { waitUntil: 'load' });
  await page.pdf({
    path: pdfPath,
    width: '1600px',
    height: '900px',
    printBackground: true,
    preferCSSPageSize: true,
  });
  await page.locator('.slide').first().screenshot({ path: previewPath });
  await browser.close();
  console.log(JSON.stringify({ htmlPath, pdfPath, previewPath, slides: slides.length }, null, 2));
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
