// Christmas Eve showcase art (Sam, Dec 9 2026: "We are going to do a Christmas eve
// comedy showcase at our normal 8pm time ... make a graphic/ad for that ... maybe
// something animated"; then, of a first try built on the Tuesday hill: "a little too
// similar to what we just used ... more of a christmas lightbulb/font vibe? and maybe
// a snowman is involved?"). So: strings of Christmas lights, CHRISTMAS EVE spelled in
// light bulbs, and a snowman doing stand-up under a spotlight that is a bit warm for him.
// Usage: node eve.js still <outdir>            one picture of each size
//        node eve.js frames <variant> <outdir> 300 frames (10 s at 30 a second) for ffmpeg
//        node eve.js probe <variant> <outdir>  a few frames to look at
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const S = require('../tuesday-hill/story');
const { MONT, BRAND } = S;
const FONTS = S.FONTS + `<link href="https://fonts.googleapis.com/css2?family=Codystar&display=swap" rel="stylesheet">`;
const NIGHT = '#1c2833', NIGHT2 = '#2f4658', SNOW = '#f3f7fa', SHADE = '#c9d9e6';
const BULBS = ['#ff5347', '#ffd04a', '#4fd06e', '#59b8ff', '#ffffff'];
const DUR = 10, TAU = 2 * Math.PI;
function rnd(seed) { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; }
const f = n => n.toFixed(1);

// Snow that loops: every flake falls a whole number of screens in the 10 seconds.
function snow(W, H, t, front) {
  const r = rnd(front ? 9001 : 4242), n = front ? 16 : 60; let o = '';
  for (let i = 0; i < n; i++) {
    const x0 = r() * W, y0 = r() * H, size = front ? 4 + r() * 4 : 1.6 + r() * 3, laps = front ? 2 : 1, sway = 14 + r() * 26, ph = r() * 6.28, op = front ? 0.5 + r() * 0.35 : 0.25 + r() * 0.45;
    o += `<circle cx="${f(x0 + sway * Math.sin(ph + TAU * t / DUR * (1 + (i % 2))))}" cy="${f(((y0 + laps * (H + 40) * t / DUR) % (H + 40)) - 20)}" r="${f(size)}" fill="#fff" fill-opacity="${op.toFixed(2)}"/>`;
  }
  return o;
}
// How bright bulb i is at time t: each one breathes at its own pace, and loops.
const glow = (i, t) => 0.62 + 0.38 * Math.sin(TAU * ((1 + (i % 3)) * t / DUR) + i * 2.4);

// A string of lights hung between two points, sagging in the middle.
function lightString(x1, y1, x2, y2, sag, n, t, seed) {
  const P = u => [x1 + (x2 - x1) * u, y1 + (y2 - y1) * u + sag * 4 * u * (1 - u)];
  let wire = `M${x1} ${y1}`, bulbs = '', halo = '';
  for (let i = 1; i <= 40; i++) { const p = P(i / 40); wire += ` L${f(p[0])} ${f(p[1])}`; }
  for (let i = 0; i < n; i++) {
    const u = (i + 0.5) / n, p = P(u), q = P(u + 0.01), ang = Math.atan2(q[1] - p[1], q[0] - p[0]) * 180 / Math.PI + ((i % 2) ? 9 : -9);
    const c = BULBS[(i + seed) % 4], g = glow(i + seed * 7, t);
    halo += `<circle cx="${f(p[0])}" cy="${f(p[1] + 26)}" r="34" fill="${c}" fill-opacity="${(0.55 * g).toFixed(2)}"/>`;
    bulbs += `<g transform="translate(${f(p[0])},${f(p[1])}) rotate(${f(ang)})"><rect x="-6" y="-2" width="12" height="13" rx="2" fill="#0f161c"/><path d="M0 9 C 13 12, 15 34, 0 46 C -15 34, -13 12, 0 9 Z" fill="${c}" fill-opacity="${(0.5 + 0.5 * g).toFixed(2)}"/><ellipse cx="-4" cy="22" rx="2.6" ry="6" fill="#fff" fill-opacity="${(0.55 * g).toFixed(2)}"/></g>`;
  }
  return `<g filter="url(#soft)">${halo}</g><path d="${wire}" fill="none" stroke="#0f161c" stroke-width="4"/>${bulbs}`;
}
// A word spelled in bulbs. dots are the middles of the font's own dots, found once in the browser.
function bulbWord(dots, x, y, r, t, seed) {
  let halo = '', lamp = '';
  dots.forEach((d, i) => {
    const c = BULBS[(i + seed) % 4], g = glow(i * 3 + seed, t), cx = f(x + d[0]), cy = f(y + d[1]);
    halo += `<circle cx="${cx}" cy="${cy}" r="${f(r * 2.4)}" fill="${c}" fill-opacity="${(0.85 * g).toFixed(2)}"/>`;
    lamp += `<circle cx="${cx}" cy="${cy}" r="${f(r)}" fill="${c}"/><circle cx="${cx}" cy="${cy}" r="${f(r * 0.5)}" fill="#fff" fill-opacity="${(0.25 + 0.6 * g).toFixed(2)}"/>`;
  });
  return `<g filter="url(#soft)">${halo}</g>${lamp}`;
}
// The snowman, feet at (x, y), k times life size. He sways a little, and he sweats.
function snowman(x, y, k, t) {
  const sway = 2.2 * Math.sin(TAU * 3 * t / DUR), squash = 1 + 0.012 * Math.sin(TAU * 6 * t / DUR);
  const ball = (cx, cy, r, id) => `<clipPath id="${id}"><circle cx="${cx}" cy="${cy}" r="${r}"/></clipPath><circle cx="${cx}" cy="${cy}" r="${r}" fill="${SHADE}"/><circle clip-path="url(#${id})" cx="${cx + r * 0.2}" cy="${cy - r * 0.16}" r="${r * 0.95}" fill="${SNOW}"/>`;
  let drops = '';
  for (let i = 0; i < 3; i++) {                           // beads of sweat off the hot side of his head
    const u = ((t / DUR) * 5 + i / 3) % 1, a = (-150 - i * 22) * Math.PI / 180;
    const dx = Math.cos(a) * (58 + 46 * u), dy = -304 + Math.sin(a) * (58 + 30 * u) + 70 * u * u;
    drops += `<path transform="translate(${f(dx)},${f(dy)}) scale(${f(1.6 - 0.5 * u)})" d="M0 -11 C 7 -1, 7 7, 0 8 C -7 7, -7 -1, 0 -11 Z" fill="#8fd0ff" fill-opacity="${(1 - u * u).toFixed(2)}"/>`;
  }
  const puddle = 150 + 14 * Math.sin(TAU * 2 * t / DUR);
  return `<g transform="translate(${x},${y}) scale(${k})">
    <ellipse cx="6" cy="4" rx="${f(puddle)}" ry="17" fill="#8fd0ff" fill-opacity=".5"/><ellipse cx="-10" cy="2" rx="${f(puddle * 0.55)}" ry="7" fill="#fff" fill-opacity=".35"/>
    <g transform="rotate(${f(sway)}) scale(1,${squash.toFixed(4)})">
      <path d="M-78 -196 L-168 -250 M-140 -233 L-160 -212 M-146 -237 L-172 -228" stroke="#6b4a2f" stroke-width="8" stroke-linecap="round" fill="none"/>
      ${ball(0, -92, 100, 'sb1')}${ball(0, -214, 74, 'sb2')}
      <path d="M70 -206 L150 -262 M132 -249 L152 -236" stroke="#6b4a2f" stroke-width="8" stroke-linecap="round" fill="none"/>
      <circle cx="18" cy="-232" r="7.5" fill="#22282e"/><circle cx="20" cy="-196" r="7.5" fill="#22282e"/><circle cx="18" cy="-150" r="7.5" fill="#22282e"/>
      ${ball(0, -310, 54, 'sb3')}
      <path d="M-50 -270 C -22 -252, 26 -252, 52 -272 L 56 -252 C 28 -232, -24 -232, -54 -250 Z" fill="#d8392f"/><path d="M-34 -250 L-52 -176 L-24 -180 L-14 -244 Z" fill="#b82c24"/>
      <circle cx="12" cy="-324" r="6.5" fill="#22282e"/><circle cx="40" cy="-320" r="6.5" fill="#22282e"/>
      <path d="M26 -310 L98 -298 L27 -294 Z" fill="#f08a2c"/>
      <path d="M6 -288 Q 26 -272 46 -286" stroke="#22282e" stroke-width="6" stroke-dasharray="1 10" stroke-linecap="round" fill="none"/>
      <g transform="rotate(-9 0 -356)"><rect x="-62" y="-364" width="124" height="13" rx="5" fill="#10161b"/><rect x="-40" y="-436" width="80" height="76" rx="4" fill="#10161b"/><rect x="-40" y="-384" width="80" height="16" fill="${BRAND.B}"/></g>
      ${drops}
    </g></g>`;
}
function micStand(x, y, h) {
  return `<g fill="#dfe7ee"><ellipse cx="${x}" cy="${y}" rx="${h * 0.17}" ry="${h * 0.03}"/><rect x="${x - 4}" y="${y - h}" width="8" height="${h}"/><g transform="translate(${x},${y - h}) rotate(24)"><rect x="-8" y="-10" width="56" height="20" rx="4"/><rect x="-44" y="-8" width="40" height="16"/><circle cx="-56" cy="0" r="18"/></g></g>`;
}

// opt: {w, h, L: where each piece sits, dots: the bulb letters, t: seconds in}
function eve(opt) {
  const W = opt.w, H = opt.h, L = opt.L, t = opt.t || 0, cx = W / 2, D = opt.dots;
  const y = S.bandY(cx, L.band), bt = L.bandT, gap = bt * 0.07, rule = bt * 0.075;
  const seal = S.pieces('barrelmark', ['arcTop', 'barrel', 'hopsL', 'hopsR'], { B: '#ffffff', W: NIGHT2, K: '#ffffff' });
  return `<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${NIGHT}"/><stop offset="1" stop-color="${NIGHT2}"/></linearGradient>
    <filter id="soft" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="13"/></filter>
    <linearGradient id="spot" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff3c9" stop-opacity=".02"/><stop offset="1" stop-color="#fff3c9" stop-opacity=".3"/></linearGradient></defs>
  <rect width="${W}" height="${H}" fill="url(#sky)"/>
  ${snow(W, H, t, 0)}
  ${lightString(-30, L.str - 70, W + 30, L.str - 40, 95, 11, t, 0)}
  <text x="${cx}" y="${L.kick}" text-anchor="middle" ${MONT} font-weight="800" font-size="26" letter-spacing="8" fill="#c9d9e6">SISYPHUS COMEDY CLUB</text>
  ${bulbWord(D.l1.dots, cx - D.l1.w / 2, L.w1, D.r, t, 0)}
  ${bulbWord(D.l2.dots, cx - D.l2.w / 2, L.w2, D.r, t, 2)}
  <text x="${cx}" y="${L.sub}" text-anchor="middle" ${MONT} font-weight="900" font-size="${L.subS}" letter-spacing="9" fill="#fff">COMEDY SHOWCASE</text>
  <polygon points="${cx - 60 + L.sx},${L.sub + 26} ${cx + 60 + L.sx},${L.sub + 26} ${cx + 300 + L.sx},${L.floor + 6} ${cx - 300 + L.sx},${L.floor + 6}" fill="url(#spot)"/>
  <ellipse cx="${cx + L.sx}" cy="${L.floor + 6}" rx="300" ry="30" fill="#fff3c9" fill-opacity=".22"/>
  ${micStand(cx + L.sx + 150 * L.k, L.floor + 8, 300 * L.k)}
  ${snowman(cx + L.sx - 30 * L.k, L.floor, L.k, t)}
  ${S.strip(W, y, -bt / 2 - gap - rule, -bt / 2 - gap, '#fff')}${S.strip(W, y, -bt / 2, bt / 2, BRAND.B)}${S.strip(W, y, bt / 2 + gap, bt / 2 + gap + rule, '#fff')}
  <text transform="translate(${cx},${L.band + bt * 0.17}) skewY(-8.046)" text-anchor="middle" ${MONT} font-weight="900" font-size="${bt * 0.46}" letter-spacing="5" fill="#fff">THU DEC 24 · 8 PM · FREE</text>
  <text x="${cx}" y="${L.foot}" text-anchor="middle" ${MONT} font-weight="800" font-size="${L.footS}" letter-spacing="5" fill="#fff">NO TICKETS. JUST WALK IN.</text>
  <text x="${cx}" y="${L.foot + L.footS * 1.65}" text-anchor="middle" ${MONT} font-weight="700" font-size="${L.footS * 0.8}" letter-spacing="3" fill="#c9d9e6">COMICS: SIGN UP AT THE BAR, 6 TO 7 PM</text>
  ${L.seal ? S.place(seal, cx, L.seal, { height: 96 }) : ''}
  ${snow(W, H, t, 1)}`;
}
const VARIANTS = {
  // 4:5 feed: everything to read sits inside what a square crop keeps (y 135 to 1215).
  feed: { w: 1080, h: 1350, font: 150, L: { str: 70, kick: 196, w1: 340, w2: 480, sub: 556, subS: 50, sx: 0, floor: 922, k: 0.8, band: 1030, bandT: 104, foot: 1186, footS: 27 } },
  // 9:16 story and reels: nothing to read in Instagram's covered strips (above 270, below 1536).
  story: { w: 1080, h: 1920, font: 168, L: { str: 150, kick: 330, w1: 500, w2: 664, sub: 760, subS: 54, sx: 0, floor: 1225, k: 1, band: 1335, bandT: 112, foot: 1492, footS: 29, seal: 1720 } },
};
// Find the middle of every dot in the words, as the dotted font draws them.
async function findDots(p, size) {
  return p.evaluate(async size => {
    await document.fonts.load(`${size}px Codystar`);
    const one = word => {
      const c = document.createElement('canvas'); c.width = 1400; c.height = Math.ceil(size * 1.4);
      const g = c.getContext('2d'); g.font = `${size}px Codystar`; g.textBaseline = 'alphabetic';
      const base = Math.round(size * 1.1), w = g.measureText(word).width; g.fillText(word, 10, base);
      const d = g.getImageData(0, 0, c.width, c.height).data, seen = new Uint8Array(c.width * c.height), dots = [];
      for (let i = 0; i < seen.length; i++) {
        if (seen[i] || d[i * 4 + 3] < 110) continue;
        let sx = 0, sy = 0, n = 0; const q = [i]; seen[i] = 1;
        while (q.length) { const j = q.pop(), x = j % c.width, y = (j / c.width) | 0; sx += x; sy += y; n++;
          for (const k of [j - 1, j + 1, j - c.width, j + c.width]) if (k >= 0 && k < seen.length && !seen[k] && d[k * 4 + 3] >= 110) { seen[k] = 1; q.push(k); } }
        if (n > 6) dots.push([sx / n - 10, sy / n - base, n]);
      }
      dots.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
      return { dots, w };
    };
    const l1 = one('CHRISTMAS'), l2 = one('EVE');
    const area = l1.dots.map(d => d[2]).sort((a, b) => a - b)[l1.dots.length >> 1];
    return { l1, l2, r: Math.sqrt(area / Math.PI) * 2.0 };
  }, size);
}
(async () => {
  const mode = process.argv[2];
  const b = await chromium.launch();
  const shoot = async (v, out, shots) => {
    fs.mkdirSync(out, { recursive: true });
    const p = await b.newPage({ deviceScaleFactor: 1, viewport: { width: v.w, height: v.h } });
    await p.setContent(`<!doctype html><html><head><meta charset="utf-8">${FONTS}<style>*{margin:0}body{width:${v.w}px;height:${v.h}px;overflow:hidden}</style></head><body><span style="font-family:Codystar">.</span><svg id="s" xmlns="http://www.w3.org/2000/svg" style="position:absolute;left:0;top:0" width="${v.w}" height="${v.h}" viewBox="0 0 ${v.w} ${v.h}"></svg></body></html>`, { waitUntil: 'networkidle' });
    await p.evaluate(() => document.fonts.ready);
    const dots = await findDots(p, v.font);
    console.log('bulbs in the words:', dots.l1.dots.length + dots.l2.dots.length, 'bulb size', dots.r.toFixed(1), 'width', Math.round(dots.l1.w));
    for (const [name, opt] of shots) {
      await p.evaluate(h => { document.getElementById('s').innerHTML = h; }, eve(Object.assign({}, v, { dots }, opt)));
      await p.screenshot({ path: path.join(out, name + '.png') });
    }
    await p.close();
  };
  if (mode === 'still') for (const [n, v] of Object.entries(VARIANTS)) await shoot(v, process.argv[3], [['christmas-eve-' + n, { t: 3.3 }]]);
  else {
    const v = VARIANTS[process.argv[3]], probe = mode === 'probe';
    const times = probe ? [0, 1.1, 2.3, 4.7, 7.9] : Array.from({ length: 300 }, (_, i) => i / 30);
    await shoot(v, process.argv[4], times.map((t, i) => [(probe ? 'p' : 'f') + String(i).padStart(4, '0'), { t }]));
  }
  await b.close();
})();
