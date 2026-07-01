#!/usr/bin/env node
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const input = process.argv[2];
const outBase = process.argv[3];
const imageDir = process.argv[4];
const allowPlaceholders = process.argv.includes('--allow-placeholders');

if (!input || !outBase || !imageDir) {
  console.error('Usage: node render_weekly_with_images.cjs <input.md> <output-base> <image-dir> [--allow-placeholders]');
  process.exit(1);
}

const md = fs.readFileSync(input, 'utf8');
fs.mkdirSync(path.dirname(outBase), { recursive: true });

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
  if (index === 1) return '封面';
  if (index === 2) return '目录';
  if (index <= 8) return '宏观要闻';
  if (index <= 21) return '行业趋势';
  if (index <= 27) return '消费洞察';
  return '结束页';
}

function kindOf(slide) {
  if (slide.index === 1) return 'cover';
  if (slide.index === 2) return 'toc';
  if (/^PART/.test(slide.title)) return 'divider';
  if (slide.title === 'THANKS') return 'thanks';
  if (slide.index >= 4 && slide.index <= 8) return 'policy';
  if (slide.index >= 10 && slide.index <= 21) return 'industry';
  if (slide.index >= 23 && slide.index <= 27) return 'insight';
  return 'overview';
}

function normalize(text) {
  return text
    .replace(/《[^》]+》/g, '')
    .replace(/https?:\/\/\S+/g, '')
    .replace(/\s+/g, '')
    .trim();
}

function sentences(text, limit) {
  const clean = normalize(text);
  const parts = clean
    .split(/[。；;]/)
    .map((part) => part.trim())
    .filter((part) => part.length >= 4);
  const result = parts.length ? parts : [clean];
  while (result.length < limit) result.push('信息需持续跟踪');
  return result.slice(0, limit);
}

function renderBullets(items) {
  return `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>`;
}

function imagePathFor(index) {
  const file = path.join(imageDir, `page-${String(index).padStart(2, '0')}.png`);
  return fs.existsSync(file) ? file : null;
}

function renderVisual(slide) {
  const img = imagePathFor(slide.index);
  if (img) {
    return `<div class="visual"><img src="${escapeHtml(img)}" alt="" /></div>`;
  }
  const label = slide.images[0] || `${slide.title} 配图`;
  return `
    <div class="visual visual-placeholder">
      <div class="visual-kicker">IMAGE SLOT</div>
      <strong>${escapeHtml(sectionName(slide.index))}</strong>
      <p>${escapeHtml(label.replace(/^建议图片\d+：/, ''))}</p>
    </div>`;
}

function labels(kind) {
  if (kind === 'policy') return ['事实', '重点', '趋势'];
  if (kind === 'industry') return ['动作', '痛点', '启示'];
  if (kind === 'insight') return ['结论', '数据', '应用'];
  return ['主线', '证据', '判断'];
}

function renderCards(slide, kind) {
  const ls = labels(kind);
  return ls.map((label, idx) => {
    const p = slide.paragraphs[idx] || slide.paragraphs[slide.paragraphs.length - 1] || slide.title;
    return `
      <div class="card">
        <div class="card-title">${escapeHtml(label)}</div>
        ${renderBullets(sentences(p, 2))}
      </div>`;
  }).join('');
}

function renderSlide(slide) {
  const kind = kindOf(slide);
  const isSpecial = ['cover', 'toc', 'divider', 'thanks'].includes(kind);
  const intro = slide.paragraphs.filter((p) => !p.startsWith('来源：')).join('');
  const source = slide.source || '市场资讯周报 · 康比特图文版';

  if (kind === 'thanks') {
    return `
      <section class="slide thanks">
        <header><span>PAGE ${String(slide.index).padStart(2, '0')}</span><b>${escapeHtml(sectionName(slide.index))}</b></header>
        <main class="thanks-main">
          <div class="eyebrow">CPT MARKET INTELLIGENCE</div>
          <h1>THANKS</h1>
        </main>
        <footer><span>${escapeHtml(source)}</span><span>2026.05.09-2026.05.15</span></footer>
      </section>`;
  }

  if (isSpecial) {
    return `
      <section class="slide special">
        <header><span>PAGE ${String(slide.index).padStart(2, '0')}</span><b>${escapeHtml(sectionName(slide.index))}</b></header>
        <main class="special-grid">
          <div class="special-copy">
            <div class="eyebrow">CPT MARKET INTELLIGENCE</div>
            <h1>${escapeHtml(slide.title)}</h1>
            <p>${escapeHtml(normalize(intro).slice(0, 170))}</p>
          </div>
          ${renderVisual(slide)}
        </main>
        <footer><span>${escapeHtml(source)}</span><span>2026.05.09-2026.05.15</span></footer>
      </section>`;
  }

  return `
    <section class="slide">
      <header><span>PAGE ${String(slide.index).padStart(2, '0')}</span><b>${escapeHtml(sectionName(slide.index))}</b></header>
      <div class="title-row">
        <h1>${escapeHtml(slide.title)}</h1>
      </div>
      <main class="content-grid">
        <div class="cards">${renderCards(slide, kind)}</div>
        ${renderVisual(slide)}
      </main>
      <div class="source">${escapeHtml(source)}</div>
      <footer><span>智慧食堂市场资讯周报 · 康比特图文版</span><span>2026.05.09-2026.05.15</span></footer>
    </section>`;
}

const slides = splitSlides(md);
const missingImages = slides
  .map((slide) => ({
    slide,
    file: path.join(imageDir, `page-${String(slide.index).padStart(2, '0')}.png`),
  }))
  .filter(({ file }) => !fs.existsSync(file));

if (missingImages.length && !allowPlaceholders) {
  console.error(
    [
      `Missing ${missingImages.length} slide image(s).`,
      'Refusing to produce a final image-integrated PDF with placeholders.',
      'Generate page-01.png ... page-XX.png first, or pass --allow-placeholders only for a clearly labeled preview.',
      'Missing files:',
      ...missingImages.map(({ slide, file }) => `- 第${slide.index}页 ${slide.title}: ${file}`),
    ].join('\n')
  );
  process.exit(2);
}
const html = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>智慧食堂市场资讯周报_康比特图文版</title>
<style>
@page { size: 1600px 900px; margin: 0; }
* { box-sizing: border-box; }
body {
  margin: 0;
  background: #eef1f5;
  color: #111827;
  font-family: "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", "Microsoft YaHei", Arial, sans-serif;
}
.slide {
  position: relative;
  width: 1600px;
  height: 900px;
  padding: 52px 68px 42px;
  overflow: hidden;
  page-break-after: always;
  background: #ffffff;
}
.slide::before {
  content: "";
  position: absolute;
  left: 68px;
  right: 68px;
  top: 114px;
  height: 1px;
  background: #e5e7eb;
}
header, .title-row, .content-grid, .source, footer, .special-grid, .thanks-main {
  position: relative;
  z-index: 2;
}
header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 42px;
  color: #6b7280;
  font-size: 18px;
}
header span {
  color: #ff5011;
  font-weight: 800;
}
header b {
  font-weight: 700;
  color: #111827;
  border: 1px solid #e5e7eb;
  border-radius: 999px;
  padding: 8px 14px;
}
.title-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 160px;
  gap: 24px;
  align-items: end;
  margin-bottom: 28px;
}
.title-row::after {
  content: "";
  height: 6px;
  border-radius: 999px;
  background: #ff5011;
}
h1 {
  margin: 0;
  font-size: 44px;
  line-height: 1.14;
  font-weight: 780;
  letter-spacing: 0;
}
.content-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 510px;
  gap: 30px;
  height: 582px;
}
.cards {
  display: grid;
  grid-template-rows: repeat(3, 1fr);
  gap: 14px;
}
.card, .visual, .source {
  border: 1px solid #e5e7eb;
  border-radius: 16px;
  box-shadow: 0 10px 26px rgba(17,24,39,.06);
  background: #ffffff;
}
.card {
  padding: 20px 24px;
  display: grid;
  grid-template-columns: 112px 1fr;
  gap: 22px;
  min-width: 0;
}
.card-title {
  font-size: 25px;
  line-height: 1;
  font-weight: 820;
  color: #ff5011;
}
ul {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 8px;
}
li {
  position: relative;
  padding-left: 22px;
  font-size: 18px;
  line-height: 1.28;
}
li::before {
  content: "";
  position: absolute;
  left: 0;
  top: 9px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #ff5011;
}
.visual {
  overflow: hidden;
  background: #f3f4f6;
}
.visual img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.visual-placeholder {
  padding: 32px;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  background:
    radial-gradient(circle at 82% 18%, rgba(255,80,17,.16), transparent 32%),
    linear-gradient(145deg, #ffffff, #f3f4f6);
}
.visual-kicker {
  font-size: 14px;
  color: #ff5011;
  font-weight: 900;
  margin-bottom: 16px;
}
.visual-placeholder strong {
  font-size: 36px;
  line-height: 1.1;
}
.visual-placeholder p {
  margin: 18px 0 0;
  color: #6b7280;
  font-size: 22px;
  line-height: 1.36;
}
.source {
  margin-top: 18px;
  padding: 14px 18px;
  color: #6b7280;
  font-size: 14px;
  line-height: 1.35;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
footer {
  position: absolute;
  left: 68px;
  right: 68px;
  bottom: 34px;
  display: flex;
  justify-content: space-between;
  color: #6b7280;
  font-size: 15px;
}
.special-grid {
  height: 650px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 560px;
  gap: 40px;
  align-items: stretch;
}
.special-copy {
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.eyebrow {
  color: #ff5011;
  font-size: 16px;
  line-height: 1;
  font-weight: 900;
  margin-bottom: 24px;
}
.special-copy h1 {
  font-size: 70px;
  max-width: 840px;
}
.special-copy p {
  margin: 28px 0 0;
  max-width: 760px;
  color: #6b7280;
  font-size: 28px;
  line-height: 1.42;
}
.thanks-main {
  height: 650px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  background: #f3f4f6;
  border: 1px solid #e5e7eb;
  border-radius: 16px;
}
.thanks-main h1 {
  font-size: 118px;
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
