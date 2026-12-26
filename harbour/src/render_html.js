// usage: node render_html.js in.html out.pdf [page.png pageIndex]
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [inp, pdf, png, idx] = process.argv.slice(2);
  const b = await chromium.launch();
  const pg = await b.newPage({ viewport: { width: 559, height: 794 }, deviceScaleFactor: 2.5 });
  await pg.goto('file://' + path.resolve(inp)); await pg.waitForTimeout(700);
  if (pdf && pdf !== '-') await pg.pdf({ path: pdf, width: '148mm', height: '210mm', printBackground: true, preferCSSPageSize: true });
  if (png) {
    const els = await pg.$$('.page');
    if (idx === 'all') { for (let i = 0; i < els.length; i++) await els[i].screenshot({ path: png.replace('%d', String(i + 1).padStart(2, '0')) }); }
    else await els[parseInt(idx || '0')].screenshot({ path: png });
  }
  await b.close();
})();
