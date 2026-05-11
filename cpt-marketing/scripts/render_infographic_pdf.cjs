#!/usr/bin/env node
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const input = process.argv[2];
const outBase = process.argv[3];

if (!input || !outBase) {
  console.error('Usage: node render_infographic_pdf.js <input.md> <output-base>');
  process.exit(1);
}

const md = fs.readFileSync(input, 'utf8');
const outDir = path.dirname(outBase);
fs.mkdirSync(outDir, { recursive: true });

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function splitSlides(text) {
  const chunks = text
    .split(/(?=^# 第\d+页\s*$)/m)
    .map((chunk) => chunk.trim())
    .filter((chunk) => /^# 第\d+页\s*$/m.test(chunk));
  return chunks.map((chunk) => {
    const header = chunk.match(/^# 第(\d+)页\s*$/m);
    const index = Number(header[1]);
    const body = chunk
      .replace(/^# 第\d+页\s*$/m, '')
      .trim()
      .replace(/\n---\s*$/g, '')
      .trim();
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
  const paragraphs = content
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean);
  const images = imageRaw
    .split('\n')
    .map((line) => line.replace(/^-\s*/, '').trim())
    .filter((line) => line && !line.startsWith('【'));
  return { index, title, paragraphs, source, images };
}

function getKind(slide) {
  if (slide.index === 1) return 'cover';
  if (slide.index === 2) return 'toc';
  if (/^PART/.test(slide.title)) return 'divider';
  if (slide.title === 'THANKS') return 'thanks';
  if (slide.index >= 4 && slide.index <= 7) return 'policy';
  if (slide.index >= 9 && slide.index <= 18) return 'industry';
  if (slide.index >= 20 && slide.index <= 24) return 'insight';
  return 'overview';
}

function sectionName(index) {
  if (index <= 7) return '宏观要闻';
  if (index <= 18) return '行业趋势';
  if (index <= 24) return '消费洞察';
  return '结束页';
}

function pickMetric(text) {
  const match = text.match(/(\d+(?:\.\d+)?%|\d+(?:\.\d+)?亿元|\d+(?:\.\d+)?万|\d+(?:\.\d+)?g|\d+(?:\.\d+)?mg|超\d+(?:\.\d+)?亿|超过\d+(?:\.\d+)?亿|第\d+周|2026-\d{2}-\d{2})/);
  return match ? match[1] : '';
}

function trimText(text, max) {
  const normalized = text.replace(/\s+/g, '');
  if (normalized.length <= max) return normalized;
  return `${normalized.slice(0, max - 1)}…`;
}

function renderCards(slide, kind) {
  const ps = slide.paragraphs;
  if (kind === 'cover') {
    return `
      <div class="cover-grid">
        <div class="hero-card">
          <div class="kicker">MARKET INTELLIGENCE</div>
          <h1>${escapeHtml(slide.title)}</h1>
          <p>${escapeHtml(ps.join(' '))}</p>
        </div>
        <div class="signal-stack">
          <div><b>运动营养</b><span>蛋白 / 电解质 / 恢复</span></div>
          <div><b>功能食品</b><span>合规原料 / 真实功效</span></div>
          <div><b>消费洞察</b><span>安全背书 / 复购逻辑</span></div>
        </div>
      </div>`;
  }
  if (kind === 'toc') {
    return `
      <div class="toc-grid">
        ${['宏观要闻', '行业趋势', '消费洞察'].map((label, i) => `
          <div class="toc-card tone-${i}">
            <div class="toc-num">0${i + 1}</div>
            <h2>${label}</h2>
            <p>${['国家宏观政策与监管信号', '行业动态与竞品信息', '消费者调研报告与数据'][i]}</p>
          </div>
        `).join('')}
      </div>`;
  }
  if (kind === 'divider') {
    return `
      <div class="divider-card">
        <div class="section-label">${escapeHtml(sectionName(slide.index))}</div>
        <p>${escapeHtml(ps.join(' '))}</p>
      </div>`;
  }
  if (kind === 'thanks') {
    return `
      <div class="thanks-card">
        <h1>THANKS</h1>
        <p>市场中心 · 每周市场资讯简报测试版</p>
      </div>`;
  }

  const metric = pickMetric(ps.join(' '));
  const cardTitles = kind === 'policy'
    ? ['事件事实', '政策重点', '行业信号']
    : kind === 'industry'
      ? ['发生了什么', '产品与模式', '为什么重要']
      : ['核心结论', '关键数据', '行业启示'];
  const cards = cardTitles.map((label, i) => {
    const text = ps[i] || ps[ps.length - 1] || '';
    return `
      <div class="info-card card-${i}">
        <div class="card-label">${label}</div>
        <p>${escapeHtml(trimText(text, i === 2 ? 118 : 104))}</p>
      </div>`;
  }).join('');

  return `
    <div class="main-grid">
      <div class="metric-panel">
        <div class="metric-label">${escapeHtml(sectionName(slide.index))}</div>
        <div class="metric">${escapeHtml(metric || `第${slide.index}页`)}</div>
        <div class="mini-line"></div>
        <p>${escapeHtml(slide.images[0] || '配图建议：产品、场景、报告或政策截图')}</p>
      </div>
      <div class="cards">${cards}</div>
    </div>`;
}

function renderSlide(slide) {
  const kind = getKind(slide);
  return `
    <section class="slide ${kind}">
      <div class="bg-shape one"></div>
      <div class="bg-shape two"></div>
      <header>
        <div class="page-chip">PAGE ${String(slide.index).padStart(2, '0')}</div>
        <div class="section-chip">${escapeHtml(sectionName(slide.index))}</div>
      </header>
      <div class="title-row">
        <h1>${escapeHtml(slide.title)}</h1>
        <div class="title-rule"></div>
      </div>
      ${renderCards(slide, kind)}
      <footer>
        <span>${escapeHtml(slide.source || '市场资讯周报 · 测试版')}</span>
        <span>2026.05.05-2026.05.11</span>
      </footer>
    </section>`;
}

const slides = splitSlides(md);
const html = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>市场资讯周报信息图版</title>
<style>
@page { size: 1600px 900px; margin: 0; }
* { box-sizing: border-box; }
body {
  margin: 0;
  background: #eef2f4;
  color: #132022;
  font-family: "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", "Microsoft YaHei", Arial, sans-serif;
}
.slide {
  width: 1600px;
  height: 900px;
  page-break-after: always;
  position: relative;
  overflow: hidden;
  padding: 46px 72px 42px;
  background:
    linear-gradient(135deg, rgba(255,255,255,0.98), rgba(246,249,248,0.94)),
    radial-gradient(circle at 88% 12%, rgba(39, 118, 116, 0.16), transparent 28%),
    radial-gradient(circle at 8% 86%, rgba(239, 151, 86, 0.18), transparent 28%);
}
.slide::before {
  content: "";
  position: absolute;
  inset: 28px;
  border: 1px solid rgba(19, 32, 34, 0.09);
  border-radius: 34px;
  pointer-events: none;
}
header, footer, .title-row, .main-grid, .cover-grid, .toc-grid, .divider-card, .thanks-card {
  position: relative;
  z-index: 2;
}
header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 18px;
}
.page-chip, .section-chip {
  padding: 10px 18px;
  border-radius: 999px;
  font-size: 17px;
  letter-spacing: 0;
  background: rgba(19, 32, 34, 0.08);
  color: #335052;
}
.section-chip {
  background: #132022;
  color: #fff;
}
.title-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 230px;
  gap: 28px;
  align-items: end;
  margin-bottom: 24px;
}
h1 {
  margin: 0;
  font-size: 48px;
  line-height: 1.08;
  font-weight: 760;
  letter-spacing: 0;
  max-width: 1120px;
}
.title-rule {
  height: 12px;
  border-radius: 999px;
  background: linear-gradient(90deg, #2f7f79, #e69b52, #d95f62);
  margin-bottom: 12px;
}
.main-grid {
  display: grid;
  grid-template-columns: 410px 1fr;
  gap: 30px;
  height: 570px;
}
.metric-panel, .info-card, .hero-card, .signal-stack > div, .toc-card, .divider-card, .thanks-card {
  border-radius: 28px;
  background: rgba(255,255,255,0.84);
  box-shadow: 0 24px 70px rgba(35, 55, 57, 0.14);
  border: 1px solid rgba(19, 32, 34, 0.08);
}
.metric-panel {
  padding: 32px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  background: #143638;
  color: #fff;
}
.metric-label {
  font-size: 22px;
  color: #b9d7d4;
  margin-bottom: 32px;
}
.metric {
  font-size: 62px;
  line-height: 1.02;
  font-weight: 800;
  color: #f4c27d;
  word-break: break-all;
}
.mini-line {
  width: 84px;
  height: 8px;
  border-radius: 999px;
  background: #e3665e;
  margin: 26px 0;
}
.metric-panel p {
  font-size: 21px;
  line-height: 1.45;
  color: #dcebea;
  margin: 0;
}
.cards {
  display: grid;
  grid-template-rows: repeat(3, 1fr);
  gap: 18px;
}
.info-card {
  padding: 24px 30px;
  display: grid;
  grid-template-columns: 180px 1fr;
  gap: 22px;
  align-items: center;
  overflow: hidden;
}
.card-label {
  font-size: 25px;
  font-weight: 760;
  color: #2d7572;
}
.info-card p {
  margin: 0;
  font-size: 24px;
  line-height: 1.36;
}
.card-1 .card-label { color: #c57a2e; }
.card-2 .card-label { color: #c64d57; }
.cover-grid {
  display: grid;
  grid-template-columns: 1fr 430px;
  gap: 34px;
  height: 620px;
}
.hero-card {
  padding: 58px;
  background: linear-gradient(135deg, #143638, #235e5b);
  color: #fff;
}
.hero-card .kicker {
  color: #f4c27d;
  font-size: 22px;
  margin-bottom: 34px;
}
.hero-card h1 {
  font-size: 76px;
  max-width: 800px;
}
.hero-card p {
  margin-top: 34px;
  font-size: 28px;
  line-height: 1.55;
  color: #e7f1f0;
  max-width: 900px;
}
.signal-stack {
  display: grid;
  gap: 22px;
}
.signal-stack > div {
  padding: 34px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.signal-stack b {
  font-size: 36px;
  color: #132022;
}
.signal-stack span {
  margin-top: 12px;
  font-size: 24px;
  color: #547072;
}
.toc-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 28px;
  height: 610px;
}
.toc-card {
  padding: 42px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.toc-num {
  font-size: 96px;
  font-weight: 820;
  color: rgba(47, 127, 121, 0.22);
}
.toc-card h2 {
  font-size: 50px;
  margin: 0;
}
.toc-card p {
  font-size: 28px;
  line-height: 1.45;
  color: #536a6c;
  margin: 0;
}
.tone-1 .toc-num { color: rgba(230, 155, 82, 0.26); }
.tone-2 .toc-num { color: rgba(217, 95, 98, 0.23); }
.divider-card, .thanks-card {
  height: 610px;
  padding: 60px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  background: linear-gradient(135deg, #143638, #fff);
}
.divider-card .section-label {
  font-size: 30px;
  color: #e69b52;
  margin-bottom: 26px;
  font-weight: 760;
}
.divider-card p {
  max-width: 1040px;
  font-size: 36px;
  line-height: 1.5;
  margin: 0;
  color: #132022;
}
.thanks-card {
  align-items: center;
  text-align: center;
  background: linear-gradient(135deg, #143638, #2f7f79);
  color: #fff;
}
.thanks-card h1 { font-size: 110px; }
.thanks-card p { font-size: 30px; color: #dcebea; }
footer {
  position: absolute;
  left: 72px;
  right: 72px;
  bottom: 38px;
  display: flex;
  justify-content: space-between;
  gap: 30px;
  font-size: 17px;
  color: #63797b;
}
footer span:first-child {
  max-width: 1120px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.bg-shape {
  position: absolute;
  border-radius: 999px;
  filter: blur(0.2px);
  opacity: 0.2;
  z-index: 1;
}
.bg-shape.one {
  width: 280px;
  height: 280px;
  right: -84px;
  top: 120px;
  background: #2f7f79;
}
.bg-shape.two {
  width: 210px;
  height: 210px;
  left: -70px;
  bottom: 70px;
  background: #e69b52;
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
