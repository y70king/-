// usage: node render.mjs <outDir> <fps> <startFrame> <endFrame>   (or: node render.mjs <outDir> test t1 t2 ...)
const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
const [out, mode, ...rest] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const page = await browser.newPage({ viewport: { width: +(process.env.VW||1920), height: +(process.env.VH||1080) }, deviceScaleFactor: 1 });
page.on('console', m => { if (m.type() === 'error') console.error('PAGE:', m.text()); });
page.on('pageerror', e => console.error('PAGEERR:', e.message));
await page.goto('http://127.0.0.1:8765/' + (process.env.PAGE || 'index.html'));
await page.waitForFunction(() => window.READY === true, null, { timeout: 120000 });
const stage = await page.$('#stage');
const shot = async (t, file) => { await page.evaluate(t => window.renderAt(t), t); await stage.screenshot({ path: file, type: 'png' }); };
if (mode === 'test') {
  for (const t of rest) { const s = Date.now(); await shot(+t, `${out}/t_${t}.png`); console.log(t, Date.now() - s, 'ms'); }
} else {
  const fps = +mode, a = +rest[0], b = +rest[1];
  const t0 = Date.now();
  for (let f = a; f < b; f++) {
    await shot(f / fps + 1e-4, `${out}/f_${String(f).padStart(5, '0')}.png`);
    if (f % 50 === 0) console.log(`frame ${f} (${((Date.now() - t0) / (f - a + 1)).toFixed(0)} ms/f)`);
  }
}
await browser.close();
})();
