// يفتح شارت TradingView الحقيقي (OANDA:XAUUSD فريم ساعة) بمتصفح مخفي،
// ويصوّره، ويقرا OHLC لكل شمعة من خانة المعلومات بأعلى الشارت (بالمرور على الشموع).
// الاستخدام: node tv_bars.js <مسار الصورة> [الرمز] [last]   → يطبع JSON: {bars:[[o,h,l,c],...], last:[...]}
// ويه TV_COUNT=30: يقرا آخر 30 شمعة بس وبدون صورة (أسرع)، ويضيف at = وقت بداية القراءة.
// ويه last: يقرا الشمعة الأخيرة بس، بدون صورة وبدون مرور على الشموع (للدولار مثلاً).
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');

(async () => {
  const shot = process.argv[2] || path.join(__dirname, 'tv_chart.png');
  const symbol = process.argv[3] || 'OANDA:XAUUSD';
  const onlyLast = process.argv[4] === 'last';
  const html = `<!DOCTYPE html><html><body style="margin:0;background:#131722">
<div id="tv" style="width:1200px;height:700px"></div>
<script src="https://s3.tradingview.com/tv.js"></script>
<script>new TradingView.widget({container_id:"tv",symbol:"${symbol}",interval:"${process.env.TV_INTERVAL || "60"}",timezone:"Asia/Baghdad",
theme:"dark",style:"1",locale:"en",width:1200,height:700,hide_side_toolbar:true,allow_symbol_change:false,save_image:false});</script>
</body></html>`;
  const tmp = path.join(require('os').tmpdir(), 'tv_widget_' + process.pid + '.html');
  fs.writeFileSync(tmp, html);
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({ viewport: { width: 1200, height: 700 } });
    await page.goto('file://' + tmp);
    let frame = null;
    for (let i = 0; i < 40 && !frame; i++) {
      await page.waitForTimeout(500);
      frame = page.frames().find(f => f.url().includes('tradingview.com/widgetembed'));
    }
    if (!frame) throw new Error('widget frame not found');
    const read = () => frame.evaluate(() => {
      const e = document.querySelector('[class*="valuesWrapper"]');
      if (!e) return null;
      const m = e.innerText.replace(/,/g, '').match(/O\s*([\d.]+)\s*H\s*([\d.]+)\s*L\s*([\d.]+)\s*C\s*([\d.]+)/);
      return m ? m.slice(1, 5).map(Number) : null;
    });
    let last = null;
    for (let i = 0; i < 40 && !last; i++) { await page.waitForTimeout(500); last = await read(); }
    if (!last) throw new Error('legend not found');
    if (onlyLast) { console.log(JSON.stringify({ bars: [], last })); return; }
    const count = Number(process.env.TV_COUNT || 0);
    await page.waitForTimeout(count ? 700 : 2000);
    if (!count) await page.screenshot({ path: shot });
    const at = Date.now();
    // نمشي بالماوس من اليمين لليسار ونجمع الشموع المختلفة بالترتيب
    const bars = [];
    let prev = null;
    for (let x = 1118; x >= 5 && !(count && bars.length > count); x -= 1) {
      await page.mouse.move(x, 350);
      const v = await read();
      if (!v || (prev && v.join() === prev.join())) continue;
      // الشمعة المفتوحة تتغير وإحنا نمر عليها (السعر يتحرك)، فنفس الفتح = نفس الشمعة: نحدّثها بدل ما نضيف وحدة جديدة
      if (prev && v[0] === prev[0]) bars[bars.length - 1] = v; else bars.push(v);
      prev = v;
    }
    await page.mouse.move(1150, 690);
    bars.reverse();
    console.log(JSON.stringify({ bars, last, shot, at }));
  } finally {
    await browser.close();
    fs.unlinkSync(tmp);
  }
})().catch(e => { console.log(JSON.stringify({ error: String(e) })); process.exit(1); });
