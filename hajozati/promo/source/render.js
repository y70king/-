const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [,, html, outDir, mode] = process.argv;
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.resolve(html));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(500);
  const fps = 30;
  let times;
  if (mode === 'stills') times = (process.env.STILLS || '3').split(',').map(Number);
  else { const d = await page.evaluate(() => window.DURATION); times = []; for (let i = 0; i < d * fps; i++) times.push(i / fps); }
  let i = 0;
  for (const t of times) {
    await page.evaluate(tt => window.render(tt), t);
    const name = mode === 'stills' ? `still_${t}.png` : `f_${String(i).padStart(5, '0')}.jpg`;
    await page.screenshot({ path: path.join(outDir, name), type: mode === 'stills' ? 'png' : 'jpeg', quality: mode === 'stills' ? undefined : 92 });
    i++;
  }
  await browser.close();
})();
