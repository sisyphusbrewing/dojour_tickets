// Gift card post picture (Dec 15 2026): the four real card designs dealt onto a table.
// Usage: CARD=cr80 node make_post.js <out.jpg> [story]
//        CARD=cr80 node make_post.js <out.pdf> sign    letter-size counter sign to laminate (Sam, Dec 15 2026)
const { chromium } = require('playwright');
const R = '/mnt/project-files/gift-cards/round2/';
const { W, H, FONTS } = require(R + 'lib');
const { list } = require(R + 'designs');
const story = process.argv[3] === 'story';
const sign = process.argv[3] === 'sign';
const product = process.argv[3] === 'product';   // square picture for the website listing: the four cards, no words
const PW = 1080, PH = story ? 1920 : sign ? 1398 : product ? 1080 : 1350;   // 1398 = letter paper's shape at this width
const svg = fn => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" style="display:block;width:100%;height:100%">${fn(null)}</svg>`;
const by = k => list.find(d => d[0] === k)[2];
// two rows of two, each card a little crooked, as if dealt onto a table
const cw = 452, ch = cw * H / W;
const deal = [['paperback', -238, 0, -5], ['money', 238, 22, 4], ['wrapped', -232, 318, 3.5], ['classic', 240, 334, -4.5]];
const cards = deal.map(([k, x, y, a]) => `<div class="card" style="left:${x - cw / 2}px;top:${y}px;transform:rotate(${a}deg)">${svg(by(k))}</div>`).join('');
const top = story ? 300 : sign ? 96 : product ? -108 : 70;
const html = `<!doctype html><html><head><meta charset="utf-8">${FONTS}<style>
*{margin:0;box-sizing:border-box}body{width:${PW}px;height:${PH}px;background:#f5f0e3;position:relative;overflow:hidden;font-family:Montserrat}
.frame{position:absolute;inset:${sign ? 44 : 26}px;border:3px solid #393637}.frame:after{content:"";position:absolute;inset:7px;border:1.5px solid #4b6c86}
h1{position:absolute;left:0;right:0;top:${top}px;text-align:center;font-family:'Playfair Display';font-weight:500;font-size:132px;color:#4b6c86;letter-spacing:-1px}
.sub{position:absolute;left:0;right:0;top:${top + 178}px;text-align:center;font-family:'Playfair Display';font-style:italic;font-size:44px;color:#393637}
.fan{position:absolute;left:${PW / 2}px;top:${top + 318}px}
.card{position:absolute;width:${cw}px;height:${ch}px;border-radius:21px;overflow:hidden;box-shadow:0 14px 34px rgba(57,54,55,.33),0 0 0 1px rgba(57,54,55,.12);background:#fff}
.foot{position:absolute;left:0;right:0;bottom:${story ? 330 : sign ? 104 : 84}px;text-align:center}
.rule{display:flex;align-items:center;justify-content:center;gap:22px;font-weight:700;font-size:27px;letter-spacing:9px;color:#393637}
.rule i{display:block;width:90px;height:2px;background:#393637}
.offer{margin-top:26px;font-weight:600;font-size:33px;color:#393637;line-height:1.4}
.offer b{color:#4b6c86;font-weight:800}
.small{margin-top:18px;font-weight:600;font-size:21px;letter-spacing:4px;color:#918f90}
</style></head><body><div class="frame"></div>
${product ? '<style>h1,.sub,.foot{display:none}</style>' : ''}<h1>Pick a card.</h1><div class="sub">Any card. They all buy beer.</div>
<div class="fan">${cards}</div>
<div class="foot"><div class="rule"><i></i>SISYPHUS GIFT CARDS<i></i></div>
<div class="offer">New at the bar. Buy <b>$50</b> in person,<br>get <b>2 beer tokens</b> on us.</div>
<div class="small">NEVER EXPIRES · NO FEES</div></div>
</body></html>`;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: PW, height: PH }, deviceScaleFactor: 1 });
  await p.setContent(html, { waitUntil: 'networkidle' });
  await p.evaluate(() => document.fonts.ready);
  if (sign) {
    // drawn once as a sharp picture, and that picture fills a letter page edge to edge
    const q = await b.newPage({ viewport: { width: PW, height: PH }, deviceScaleFactor: 4.72 });   // 600 dots an inch
    await q.setContent(html, { waitUntil: 'networkidle' });
    await q.evaluate(() => document.fonts.ready);
    const png = process.argv[2].replace(/\.pdf$/, '.png');
    await q.screenshot({ path: png });
    const r = await b.newPage();
    await r.setContent(`<!doctype html><html><head><style>@page{size:8.5in 11in;margin:0}*{margin:0}img{display:block;width:8.5in;height:11in}</style></head><body><img src="data:image/png;base64,${require('fs').readFileSync(png).toString('base64')}"></body></html>`, { waitUntil: 'load' });
    await r.evaluate(() => document.images[0].decode());
    await r.pdf({ path: process.argv[2], width: '8.5in', height: '11in', printBackground: true });
  } else {
    await p.screenshot({ path: process.argv[2], type: 'jpeg', quality: 93 });
  }
  await b.close();
})();
