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
    const el = (await pg.$$('.page'))[parseInt(idx || '0')];
    await el.screenshot({ path: png });
  }
  await b.close();
})();
