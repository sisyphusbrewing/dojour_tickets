// Thursday Showcase "tonight" story (Sam, Dec 3 2026: "Remind comics that they can
// still sign up at the bar from 6-7 for the open slots"). The art is the sign-up
// sheet itself: the curator's three spots are taken, the rest of the lines are open.
// Usage: node story.js <outdir>
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const K = require('../tuesday-hill/story.js');
const W = 1080, H = 1920, B = K.BRAND;
const HAND = `font-family="'Caveat', cursive" font-weight="700"`;
const FONTS = K.FONTS + `<link href="https://fonts.googleapis.com/css2?family=Caveat:wght@600;700&display=swap" rel="stylesheet">`;

function sheet(cx, cy, w, h) {
  const x = -w / 2, y = -h / 2, rows = 5, r0 = y + 150, dy = (h - 190) / rows;
  const taken = ['Booked', 'Booked', 'Booked'];
  let o = `<g transform="translate(${cx},${cy}) rotate(-3.2)">
    <rect x="${x + 14}" y="${y + 18}" width="${w}" height="${h}" rx="6" fill="#000" fill-opacity=".35"/>
    <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="#f7f5ef"/>
    <rect x="${-110}" y="${y - 34}" width="220" height="74" rx="14" fill="#8f9194"/>
    <rect x="${-70}" y="${y - 52}" width="140" height="44" rx="22" fill="none" stroke="#8f9194" stroke-width="12"/>
    <text x="0" y="${y + 112}" text-anchor="middle" ${K.MONT} font-weight="900" font-size="46" letter-spacing="7" fill="${B.K}">SIGN-UP SHEET</text>
    <rect x="${x + 60}" y="${y + 136}" width="${w - 120}" height="5" fill="${B.B}"/>`;
  for (let i = 0; i < rows; i++) {
    const ry = r0 + (i + 0.72) * dy;
    o += `<text x="${x + 70}" y="${ry}" ${K.MONT} font-weight="800" font-size="40" fill="${B.B}">${i + 1}.</text>
      <rect x="${x + 140}" y="${ry + 10}" width="${w - 210}" height="3" fill="#b9b7b3"/>`;
    if (taken[i]) o += `<text x="${x + 160}" y="${ry - 2}" ${HAND} font-size="60" fill="${B.K}" transform="rotate(${[-1.5, 1, -0.6][i]} ${x + 160} ${ry})">${taken[i]}</text>`;
    if (i === 3) o += `<text x="${x + 160}" y="${ry - 2}" ${HAND} font-size="58" fill="${B.B}" transform="rotate(-1 ${x + 160} ${ry})">Your name, spelled wrong</text>`;
  }
  return o + '</g>';
}

function art() {
  const cx = W / 2, cy = 640, t = 260, gap = t * 0.045, rule = t * 0.05, y = K.bandY(cx, cy);
  const seal = K.pieces('barrelmark', ['arcTop', 'barrel', 'hopsL', 'hopsR'], { B: '#a9c3d8', W: '#2b2929', K: '#a9c3d8' });
  return `<rect width="${W}" height="${H}" fill="#2b2929"/>
  <text x="84" y="286" ${K.MONT} font-weight="800" font-size="27" letter-spacing="7.5" fill="#a9c3d8">SISYPHUS COMEDY CLUB</text>
  <text x="78" y="418" ${K.MONT} font-weight="900" font-size="128" letter-spacing="1" fill="#fff">TONIGHT.</text>
  ${K.strip(W, y, -t / 2 - gap - rule, -t / 2 - gap, '#8f9194')}
  ${K.strip(W, y, -t / 2, t / 2, B.B)}
  ${K.strip(W, y, t / 2 + gap, t / 2 + gap + rule, '#8f9194')}
  ${K.inlineWord('SHOWCASE', cx + t * 0.03, cy + t * 0.275, t * 0.75, { fill: '#fff', inline: B.K, track: 0.06 })}
  <text transform="translate(${cx},${cy + t / 2 + gap + rule + 92}) skewY(-8.046)" text-anchor="middle" ${K.MONT} font-weight="900" font-size="60" letter-spacing="6" fill="#fff">THURSDAY · 8 PM · FREE</text>
  ${sheet(cx, 1285, 800, 520)}
  <text x="${cx}" y="1608" text-anchor="middle" ${K.MONT} font-weight="800" font-size="35" letter-spacing="3.5" fill="#fff">COMICS: SIGN UP AT THE BAR, 6 TO 7 PM</text>
  <text x="${cx}" y="1654" text-anchor="middle" ${K.MONT} font-weight="700" font-size="27" letter-spacing="4" fill="#a9c3d8">FIRST-TIMERS ARE GUARANTEED A SPOT</text>
  ${K.place(seal, cx, 1770, { height: 96 })}`;
}

(async () => {
  const out = process.argv[2] || '.';
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ deviceScaleFactor: 1, viewport: { width: W, height: H } });
  await p.setContent(`<!doctype html><html><head><meta charset="utf-8">${FONTS}<style>*{margin:0}body{width:${W}px;height:${H}px;overflow:hidden}</style></head><body><svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${art()}</svg></body></html>`, { waitUntil: 'networkidle' });
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({ path: path.join(out, 'thursday-signup-story.jpg'), type: 'jpeg', quality: 93 });
  await b.close();
})();
