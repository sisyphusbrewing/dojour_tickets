// Tuesday open mic ad for Tue Dec 22 2026 (Sam, Dec 22 2026: "Can we make an ad
// for our open mic tomorrow?"). Three days before Christmas, so the picture is a
// present that is very obviously a microphone. The wrapping paper's stripes are
// the logo's own tilt. One still, 1080x1350, for Meta feeds.
// Usage: node ad.js <outdir>
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const kit = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'social', 'weekly-mics', 'tuesday-hill', 'kit.json'), 'utf8'));
const K = '#393637', B = '#4b6c86', G = '#918f90', W = '#ffffff';
const PAPER = '#eef2f5';        // the page: white with a little of the blue in it
const B2 = '#5f7f98';           // the paper's lighter stripe
const TILT = 8.046;             // the logo band's slope, in degrees
const MONT = `font-family="Montserrat, sans-serif"`;

// The official logo (stacked, without the word "Brewing"), drawn from its paths.
function logo(cx, cy, width) {
  const names = ['band', 'word', 'inline', 'hopsL', 'hopsR', 'barrel'], map = { K, B, G, W };
  let bb = [1e9, 1e9, -1e9, -1e9], out = '';
  for (const n of names) {
    const p = kit.stacked[n];
    bb = [Math.min(bb[0], p.bb[0]), Math.min(bb[1], p.bb[1]), Math.max(bb[2], p.bb[2]), Math.max(bb[3], p.bb[3])];
    out += p.paths.map(l => l.replace(/@(\w)@/g, (_, c) => map[c])).join('');
  }
  const s = width / (bb[2] - bb[0]);
  return `<g transform="translate(${cx},${cy}) scale(${s}) translate(${-(bb[0] + bb[2]) / 2},${-(bb[1] + bb[3]) / 2})">${out}</g>`;
}

function svg() {
  const cx = 540;
  // The present: one outline, mic head, body, stand and base.
  const head = { y: 420, r: 118 };
  const shape = `
    <circle cx="${cx}" cy="${head.y}" r="${head.r}"/>
    <path d="M ${cx - 62} ${head.y + 92} L ${cx + 62} ${head.y + 92} L ${cx + 44} ${head.y + 330} L ${cx - 44} ${head.y + 330} Z"/>
    <rect x="${cx - 17}" y="${head.y + 320}" width="34" height="215" rx="6"/>
    <ellipse cx="${cx}" cy="${head.y + 545}" rx="150" ry="30"/>`;
  const bowY = head.y - head.r + 4;
  const bow = `
    <path d="M ${cx} ${bowY} C ${cx - 40} ${bowY - 78}, ${cx - 150} ${bowY - 84}, ${cx - 128} ${bowY - 18} C ${cx - 116} ${bowY + 14}, ${cx - 40} ${bowY + 10}, ${cx} ${bowY} Z" fill="${K}"/>
    <path d="M ${cx} ${bowY} C ${cx + 40} ${bowY - 78}, ${cx + 150} ${bowY - 84}, ${cx + 128} ${bowY - 18} C ${cx + 116} ${bowY + 14}, ${cx + 40} ${bowY + 10}, ${cx} ${bowY} Z" fill="${K}"/>
    <path d="M ${cx - 8} ${bowY} L ${cx - 70} ${bowY + 74} L ${cx - 44} ${bowY + 80} L ${cx - 34} ${bowY + 58} Z" fill="${K}"/>
    <path d="M ${cx + 8} ${bowY} L ${cx + 70} ${bowY + 74} L ${cx + 44} ${bowY + 80} L ${cx + 34} ${bowY + 58} Z" fill="${K}"/>
    <rect x="${cx - 24}" y="${bowY - 22}" width="48" height="40" rx="12" fill="#2b292a"/>`;
  // The gift tag, tied to the mic's neck.
  const tagX = cx + 150, tagY = head.y + 250;
  const tag = `
    <path d="M ${cx + 40} ${head.y + 150} Q ${cx + 120} ${head.y + 150} ${tagX + 26} ${tagY - 52}" fill="none" stroke="${K}" stroke-width="3"/>
    <g transform="translate(${tagX},${tagY}) rotate(9)">
      <path d="M 0 -62 L 36 -96 L 290 -96 L 290 78 L 0 78 Z" transform="translate(0,10)" fill="#1e2a33" opacity="0.14"/>
      <path d="M 0 -62 L 36 -96 L 290 -96 L 290 78 L 0 78 Z" fill="${W}" stroke="${K}" stroke-width="3" stroke-linejoin="round"/>
      <circle cx="30" cy="-60" r="9" fill="${PAPER}" stroke="${K}" stroke-width="3"/>
      <text x="26" y="-8" ${MONT} font-weight="700" font-size="21" letter-spacing="3" fill="${B}">TO</text>
      <text x="76" y="-8" ${MONT} font-weight="800" font-size="27" fill="${K}">Minneapolis</text>
      <line x1="26" y1="10" x2="264" y2="10" stroke="${G}" stroke-width="1.5"/>
      <text x="26" y="50" ${MONT} font-weight="700" font-size="21" letter-spacing="3" fill="${B}">FROM</text>
      <text x="112" y="50" ${MONT} font-weight="800" font-size="27" fill="${K}">Sisyphus</text>
    </g>`;
  const bandY = 1014;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350" viewBox="0 0 1080 1350">
  <defs>
    <pattern id="wrap" width="68" height="68" patternUnits="userSpaceOnUse" patternTransform="rotate(${-TILT})">
      <rect width="68" height="68" fill="${B}"/>
      <rect y="34" width="68" height="34" fill="${B2}"/>
      <rect y="31" width="68" height="3" fill="${W}"/>
      <rect y="65" width="68" height="3" fill="${W}" opacity="0.55"/>
    </pattern>
    <clipPath id="gift">${shape}</clipPath>
    <linearGradient id="side" x1="0" x2="1"><stop offset="0" stop-color="#1e2a33" stop-opacity="0"/><stop offset="1" stop-color="#1e2a33" stop-opacity="0.30"/></linearGradient>
  </defs>
  <rect width="1080" height="1350" fill="${PAPER}"/>

  <text x="${cx}" y="238" text-anchor="middle" ${MONT} font-weight="900" font-size="92" letter-spacing="-2" fill="${K}">GUESS WHAT IT IS.</text>

  <g transform="translate(540 276) scale(0.82) translate(-540 -250)">
  <ellipse cx="${cx + 14}" cy="${head.y + 566}" rx="196" ry="24" fill="#1e2a33" opacity="0.16"/>
  <g fill="url(#wrap)">${shape}</g>
  <g clip-path="url(#gift)">
    <rect x="${cx}" y="250" width="200" height="760" fill="url(#side)"/>
    <rect x="${cx - 18}" y="250" width="36" height="${head.r * 2 + 60}" fill="${K}"/>
    <path d="M ${cx - 70} ${head.y + 104} L ${cx + 70} ${head.y + 104} L ${cx + 68} ${head.y + 132} L ${cx - 68} ${head.y + 132} Z" fill="${K}"/>
    <ellipse cx="${cx}" cy="${head.y + 536}" rx="150" ry="30" fill="none" stroke="${W}" stroke-width="3" opacity="0.5"/>
  </g>
  ${bow}
  ${tag}
  </g>

  <g transform="rotate(${-TILT} ${cx} ${bandY})">
    <rect x="-80" y="${bandY - 78}" width="1240" height="6" fill="${K}"/>
    <rect x="-80" y="${bandY - 62}" width="1240" height="124" fill="${K}"/>
    <rect x="-80" y="${bandY + 72}" width="1240" height="6" fill="${K}"/>
    <text x="${cx}" y="${bandY + 20}" text-anchor="middle" ${MONT} font-weight="900" font-size="56" letter-spacing="3" fill="${W}">OPEN MIC  ·  TONIGHT  ·  FREE</text>
  </g>

  <text x="${cx}" y="1194" text-anchor="middle" ${MONT} font-weight="800" font-size="32" letter-spacing="3" fill="${K}">TUE DEC 22  ·  7 PM  ·  COMICS SIGN UP BY 6:30</text>
  ${logo(cx, 1282, 160)}
</svg>`;
}

(async () => {
  const out = process.argv[2] || __dirname;
  const html = `<!doctype html><html><head><link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@700;800;900&display=swap" rel="stylesheet"><style>html,body{margin:0;background:${PAPER}}svg{display:block}</style></head><body>${svg()}</body></html>`;
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });
  await page.setContent(html, { waitUntil: 'networkidle' });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: path.join(out, 'open-mic-dec22-4x5.jpg'), type: 'jpeg', quality: 93 });
  await browser.close();
})();
