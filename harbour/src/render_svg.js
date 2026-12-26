// Rasterise an SVG with the bundled Chromium, so the fonts and text-on-path come out right.
// usage: node render_svg.js in.svg [out.png|-] [out.pdf|-] [scale]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [inp, png, pdf, scaleArg] = process.argv.slice(2);
  const scale = parseFloat(scaleArg || '1');
  const svg = fs.readFileSync(inp, 'utf8');
  const m = svg.match(/<svg[^>]*\swidth="([\d.]+)"[^>]*\sheight="([\d.]+)"/);
  const w = parseFloat(m[1]), h = parseFloat(m[2]);
  const html = `<!doctype html><html><head><meta charset="utf-8"><style>@page{size:${w}px ${h}px;margin:0}html,body{margin:0;padding:0}svg{display:block}</style></head><body>${svg}</body></html>`;
  const tmp = path.resolve(inp) + '.html';
  fs.writeFileSync(tmp, html);
  const b = await chromium.launch();
  if (png && png !== '-') {
    const pg = await b.newPage({ viewport: { width: Math.ceil(w), height: Math.ceil(h) }, deviceScaleFactor: scale });
    await pg.goto('file://' + tmp); await pg.waitForTimeout(800);
    await pg.screenshot({ path: png });
    await pg.close();
  }
  if (pdf && pdf !== '-') {
    const pg = await b.newPage({ viewport: { width: Math.ceil(w), height: Math.ceil(h) } });
    await pg.goto('file://' + tmp); await pg.waitForTimeout(800);
    await pg.pdf({ path: pdf, width: w + 'px', height: h + 'px', printBackground: true, preferCSSPageSize: true });
    await pg.close();
  }
  await b.close();
  fs.unlinkSync(tmp);
})();
