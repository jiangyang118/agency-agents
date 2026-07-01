import pptxgen from "/Users/jack/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/pptxgenjs/dist/pptxgen.es.js";

const work = "/Users/jack/code/099-github/agency-agents/outputs/manual-20260524-1644/presentations/four-capabilities-combine";
const out = "/Users/jack/Downloads/四大能力_2页版.pptx";

const pptx = new pptxgen();
pptx.layout = "LAYOUT_WIDE";
pptx.author = "Codex";
pptx.company = "";
pptx.subject = "四大能力 2页合并版";
pptx.title = "四大能力_2页版";
pptx.lang = "zh-CN";
pptx.theme = {
  headFontFace: "Microsoft YaHei",
  bodyFontFace: "Microsoft YaHei",
  lang: "zh-CN",
};
pptx.defineLayout({ name: "CUSTOM_WIDE", width: 13.333333, height: 7.5 });
pptx.layout = "CUSTOM_WIDE";

const slideW = 13.333333;
const slideH = 7.5;

function addFullSlideImage(slide, imagePath) {
  slide.background = { color: "FFFFFF" };
  slide.addImage({ path: imagePath, x: 0, y: 0, w: slideW, h: slideH });
}

const cover = pptx.addSlide();
addFullSlideImage(cover, `${work}/slides/slide-1.png`);

const combined = pptx.addSlide();
combined.background = { color: "FFFFFF" };

const marginX = 0.38;
const marginY = 0.25;
const gapX = 0.20;
const gapY = 0.15;
const cellW = (slideW - marginX * 2 - gapX) / 2;
const cellH = (slideH - marginY * 2 - gapY) / 2;
const imageAspect = 16 / 9;

function addContainedImage(slide, path, col, row) {
  const boxX = marginX + col * (cellW + gapX);
  const boxY = marginY + row * (cellH + gapY);
  let w = cellW;
  let h = w / imageAspect;
  if (h > cellH) {
    h = cellH;
    w = h * imageAspect;
  }
  const x = boxX + (cellW - w) / 2;
  const y = boxY + (cellH - h) / 2;
  slide.addShape(pptx.ShapeType.rect, {
    x,
    y,
    w,
    h,
    fill: { color: "FFFFFF", transparency: 100 },
    line: { color: "D8D8D8", width: 0.75 },
  });
  slide.addImage({ path, x, y, w, h });
}

[
  ["slide-2.png", 0, 0],
  ["slide-3.png", 1, 0],
  ["slide-4.png", 0, 1],
  ["slide-5.png", 1, 1],
].forEach(([name, col, row]) => {
  addContainedImage(combined, `${work}/slides/${name}`, col, row);
});

await pptx.writeFile({ fileName: out });
console.log(out);
