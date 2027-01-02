// Thursday Showcase "tonight" story, drawn as a bar receipt (Sam, Dec 3 2026:
// "Remind comics that they can still sign up at the bar from 6-7 for the open
// slots", and of the first try: "The look needs to change it's too similar to
// the previous posts"). No tilted band, no dark page: one long receipt.
// Usage: node story.js <outdir> ["THU DEC 3"] ["Curator's name"] [file name]
// With a host saved for the night on /mic/hosts.html the receipt names them as
// "TONIGHT'S HOST" (Sam, Jan 1 2027: "put tonight's host on there").
// mic_story.js runs this every Thursday (Sam, Dec 9 2026).
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const K = require('../tuesday-hill/story.js');
const day = process.argv[3] || 'THU DEC 3';
const curator = (process.argv[4] || '').replace(/\s+/g, ' ').trim().toUpperCase().slice(0, 40);
const fileName = process.argv[5] || 'thursday-receipt-story.jpg';
const esc = s => s.replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const seal = K.pieces('barrelmark', ['arcTop', 'barrel', 'hopsL', 'hopsR'], { B: '#393637', W: '#f6f3ea', K: '#393637' });
const zig = n => { let p = []; for (let i = 0; i <= n; i++) p.push(`${(100 * i / n).toFixed(2)}% ${i % 2 ? '100%' : 'calc(100% - 22px)'}`); return p.join(','); };
const zigTop = n => { let p = []; for (let i = n; i >= 0; i--) p.push(`${(100 * i / n).toFixed(2)}% ${i % 2 ? '0' : '22px'}`); return p.join(','); };
const row = (a, b, cls = '') => `<div class="row ${cls}"><span>${a}</span><i></i><span>${b}</span></div>`;
const bars = Array.from({ length: 46 }, (_, i) => `<b style="width:${[4, 9, 3, 6, 12, 3, 5][(i * 5 + (i >> 2)) % 7]}px"></b>`).join('');
const html = `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
<style>
*{margin:0;box-sizing:border-box}
body{width:1080px;height:1920px;overflow:hidden;background:#4b6c86;font-family:'Space Mono',monospace;color:#393637}
.paper{position:absolute;left:112px;top:214px;width:856px;height:1490px;background:#f6f3ea;transform:rotate(-2.2deg);
  clip-path:polygon(${zigTop(30)},${zig(30)});padding:56px 62px 0;text-align:center}
.shadow{position:absolute;left:128px;top:236px;width:856px;height:1490px;background:#2c4356;transform:rotate(-2.2deg);clip-path:polygon(${zigTop(30)},${zig(30)})}
.club{font-weight:700;font-size:31px;letter-spacing:7px;margin-top:14px}
.small{font-size:25px;letter-spacing:3px;margin-top:6px}
hr{border:0;border-top:4px dashed #393637;margin:22px 0}
.big{font-weight:700;font-size:104px;line-height:1.02;letter-spacing:-3px}
.big2{font-weight:700;font-size:57px;letter-spacing:1px;margin-top:8px}
.row{display:flex;align-items:baseline;font-size:36px;font-weight:700;margin:12px 0;text-align:left}
.row em{font-style:normal;white-space:nowrap}
.tight .row{margin:7px 0}.tight hr{margin:17px 0}
.row i{flex:1;border-bottom:4px dotted #8f8d8a;margin:0 12px;transform:translateY(-8px)}
.comics{background:#393637;color:#f6f3ea;padding:26px 10px 30px;margin:0 -24px}
.comics .a{font-weight:700;font-size:35px;letter-spacing:6px}
.comics .b{font-weight:700;font-size:54px;line-height:1.12;margin-top:8px}
.comics .c{font-size:26px;letter-spacing:1.5px;margin-top:12px}
.total{font-size:50px}
.bar{display:flex;justify-content:center;gap:5px;height:60px;margin-top:14px}.bar b{background:#393637;height:100%}
.fine{font-size:28px;letter-spacing:2px;margin-top:14px;font-weight:700}
</style></head><body>
<div class="shadow"></div>
<div class="paper${curator ? ' tight' : ''}">
  <svg width="150" height="104" viewBox="${seal.bb[0]} ${seal.bb[1]} ${seal.w} ${seal.h}">${seal.svg}</svg>
  <div class="club">SISYPHUS COMEDY CLUB</div>
  <div class="small">${day} · MINNEAPOLIS</div>
  <hr>
  <div class="big">TONIGHT</div>
  <div class="big2">THURSDAY SHOWCASE</div>
  <hr>
  ${row('SHOWTIME', '8:00 PM')}
  ${row('ADMISSION', '$0.00')}
  ${curator ? row("TONIGHT'S HOST", `<em class="who">${esc(curator)}</em>`) : ''}
  ${row('3 BOOKED COMICS', 'PAID')}
  ${row('OPEN SLOTS', 'YOURS?')}
  <hr>
  <div class="comics"><div class="a">COMICS</div><div class="b">SIGN UP AT THE BAR<br>6 TO 7 PM</div><div class="c">FIRST-TIMERS ARE GUARANTEED A SPOT</div></div>
  <hr>
  ${row('TOTAL', '$0.00', 'total')}
  <div class="bar">${bars}</div>
  <div class="fine">NO REFUNDS. IT WAS FREE.</div>
</div></body></html>`;
(async () => {
  const out = process.argv[2] || '.';
  const b = await chromium.launch();
  const p = await b.newPage({ deviceScaleFactor: 1, viewport: { width: 1080, height: 1920 } });
  await p.setContent(html, { waitUntil: 'networkidle' });
  await p.evaluate(() => document.fonts.ready);
  // A long curator name gets smaller letters instead of pushing the row wider than the paper.
  await p.evaluate(() => { const e = document.querySelector('.who'); if (!e) return; const r = e.closest('.row'); let s = 36; while (r.scrollWidth > r.clientWidth + 1 && s > 18) { s -= 2; e.style.fontSize = s + 'px'; } });
  await p.screenshot({ path: path.join(out, fileName), type: 'jpeg', quality: 93 });
  await b.close();
})();
