// Christmas Eve showcase art (Sam, Dec 9 2026: "We are going to do a Christmas eve
// comedy showcase at our normal 8pm time ... make a graphic/ad for that ... maybe
// something animated"). The Tuesday hill, on Christmas Eve: he has a Santa hat on,
// the boulder is gift wrapped, it snows, and the boulder still rolls back down.
// Usage: node eve.js still <outdir>            one picture of each size
//        node eve.js frames <variant> <outdir> 300 frames (10 s at 30 a second) for ffmpeg
//        node eve.js probe <variant> <outdir>  a dozen frames to look at
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const S = require('../tuesday-hill/story');
const { MONT, A } = S;
const RED = '#cf3b30', RED_DK = '#a52c23';
const T = Object.assign({}, S.THEMES.slate);

// Snow that loops: every flake falls a whole number of screens in the 10 seconds.
function rnd(seed) { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; }
function snow(W, H, t, DUR, layer) {
  const r = rnd(layer ? 9001 : 4242), n = layer ? 18 : 64; let o = '';
  for (let i = 0; i < n; i++) {
    const x0 = r() * W, y0 = r() * H, size = layer ? 4 + r() * 4.5 : 1.8 + r() * 3.2, laps = layer ? 2 : 1, sway = 14 + r() * 26, ph = r() * 6.28, op = layer ? 0.55 + r() * 0.35 : 0.3 + r() * 0.45;
    const y = ((y0 + laps * (H + 40) * t / DUR) % (H + 40)) - 20;
    const x = x0 + sway * Math.sin(ph + 2 * Math.PI * t / DUR * (1 + (i % 2)));
    o += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${size.toFixed(1)}" fill="#fff" fill-opacity="${op.toFixed(2)}"/>`;
  }
  return o;
}
// The Santa hat. Drawn around the head's middle in head-sizes, then turned so it
// sits on the crown. swing rocks the tip a little as he walks.
function hat(h, swing) {
  const r = h.r * 1.28;
  return `<g transform="translate(${h.cx},${h.cy}) rotate(${HAT_TURN}) scale(${r})">
    <g transform="rotate(${swing} -0.2 -1.5)">
      <path d="M -0.98 -0.5 C -1.0 -1.7, -0.3 -2.35, 0.5 -2.3 C -0.3 -2.9, -1.9 -2.7, -2.5 -1.35 C -1.9 -1.9, -1.2 -1.9, -0.6 -1.5 Z" fill="${RED}"/>
      <circle cx="-2.55" cy="-1.15" r="0.46" fill="#fff"/>
    </g>
    <path d="M -0.98 -0.45 C -1.0 -1.75, 0.2 -2.5, 0.6 -2.25 C 0.95 -1.8, 1.0 -1.1, 0.98 -0.45 Z" fill="${RED}"/>
    <rect x="-1.22" y="-0.86" width="2.44" height="0.66" rx="0.33" fill="#fff" stroke="${T.bg}" stroke-width="0.06"/>
  </g>`;
}
let HAT_TURN = 22;
// The boulder, gift wrapped: ribbon both ways and a bow, all turning with it.
function gift(rock, rot) {
  const { cx, cy, r } = rock, w = r * 0.2;
  return `<clipPath id="rk"><circle cx="${cx}" cy="${cy}" r="${r}"/></clipPath>
  <circle cx="${cx}" cy="${cy}" r="${r}" fill="${T.rock}"/>
  <circle clip-path="url(#rk)" cx="${cx + r * 0.2}" cy="${cy - r * 0.2}" r="${r * 0.92}" fill="${T.rockLit}"/>
  <g clip-path="url(#rk)"><g transform="rotate(${rot} ${cx} ${cy})">
    <rect x="${cx - w / 2}" y="${cy - r}" width="${w}" height="${2 * r}" fill="${RED}"/>
    <rect x="${cx - r}" y="${cy - w / 2}" width="${2 * r}" height="${w}" fill="${RED}"/>
  </g></g>
  <g transform="rotate(${rot} ${cx} ${cy}) translate(${cx},${cy}) scale(${r})">
    <path d="M0 0 L -0.2 0.62 L -0.02 0.52 L 0.1 0.66 Z" fill="${RED_DK}"/><path d="M0 0 L 0.34 0.56 L 0.4 0.36 L 0.6 0.4 Z" fill="${RED_DK}"/>
    <ellipse cx="-0.3" cy="-0.16" rx="0.32" ry="0.2" transform="rotate(28 -0.3 -0.16)" fill="${RED}" stroke="${RED_DK}" stroke-width="0.035"/>
    <ellipse cx="0.3" cy="-0.16" rx="0.32" ry="0.2" transform="rotate(-28 0.3 -0.16)" fill="${RED}" stroke="${RED_DK}" stroke-width="0.035"/>
    <circle r="0.14" fill="${RED_DK}"/>
  </g>`;
}

// opt: {w, h, top: where the words start, fy: where the bottom lines sit, state: where he is, t: seconds in}
function eve(opt) {
  const W = opt.w, H = opt.h, story = H > 1500;
  const cx = W / 2, cy = story ? 1085 : 800, t = story ? 350 : 290, gap = t * 0.045, rule = t * 0.05;
  const y = S.bandY(cx, cy), ground = x => y(x) - t / 2 - gap - rule;
  const k = S.scaleFor(H), st = opt.state || {}, mx = st.x0 === undefined ? 752 : st.x0;
  const man = S.pusher([mx, ground(mx)], A, k, T, st.gait);
  const sx = 1000, standH = story ? 300 : 255, top = opt.top, hs = story ? 78 : 72;
  const uy = cy + t / 2 + gap + rule + (story ? 96 : 84), fy = opt.fy, time = opt.t || 0, DUR = 10;
  const swing = st.gait ? 7 * Math.sin(st.gait.phase * 4 * Math.PI) : 0;
  const lines = ['CHRISTMAS EVE.', 'STILL PUSHING.'];
  return `<rect width="${W}" height="${H}" fill="${T.bg}"/>
  ${snow(W, H, time, DUR, 0)}
  <text x="84" y="${top}" ${MONT} font-weight="800" font-size="${story ? 27 : 24}" letter-spacing="${story ? 7.5 : 6.5}" fill="${T.accent}">SISYPHUS COMEDY CLUB</text>
  ${lines.map((l, i) => (i === 1 && st.forever === false) ? '' : `<text x="80" y="${top + (story ? 104 : 94) + i * hs * 1.1}" ${MONT} font-weight="900" font-size="${hs}" letter-spacing="1" fill="${T.head}">${l}</text>`).join('')}
  <defs><linearGradient id="sp" x1="1" y1="0" x2="0.55" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0.2"/><stop offset="1" stop-color="#fff" stop-opacity="0.02"/></linearGradient></defs>
  <polygon points="${W + 10},${top - 330} ${W + 10},${top - 60} ${sx + standH * 0.42},${ground(sx + standH * 0.42)} ${sx - standH * 0.75},${ground(sx - standH * 0.75)}" fill="url(#sp)"/>
  ${S.micStand(sx, ground(sx) + 2, standH, T.stand)}
  ${gift(man.rock, st.rot || 0)}
  ${man.svg}
  ${hat(man.head, swing)}
  ${S.strip(W, y, -t / 2 - gap - rule, -t / 2 - gap, T.rule)}
  ${S.strip(W, y, -t / 2, t / 2, T.band)}
  ${S.strip(W, y, t / 2 + gap, t / 2 + gap + rule, T.rule)}
  ${S.inlineWord('SHOWCASE', cx + t * 0.03, cy + t * 0.275, t * 0.75, { fill: T.word, inline: T.inline, track: 0.06 })}
  <text transform="translate(${cx},${uy}) skewY(-8.046)" text-anchor="middle" ${MONT} font-weight="900" font-size="${story ? 56 : 51}" letter-spacing="${story ? 6 : 5}" fill="${T.head}">THU DEC 24 · 8 PM · FREE</text>
  <text x="${cx}" y="${fy}" text-anchor="middle" ${MONT} font-weight="800" font-size="${story ? 33 : 27}" letter-spacing="5" fill="${T.accent}">NO TICKETS. JUST WALK IN.</text>
  <text x="${cx}" y="${fy + (story ? 52 : 46)}" text-anchor="middle" ${MONT} font-weight="700" font-size="${story ? 27 : 23}" letter-spacing="3" fill="${T.dim}">COMICS: SIGN UP AT THE BAR, 6 TO 7 PM</text>
  ${snow(W, H, time, DUR, 1)}`;
}
const VARIANTS = {
  feed: { w: 1080, h: 1350, top: 128, fy: 1196 },      // 4:5, words inside what a square crop keeps
  story: { w: 1080, h: 1920, top: 286, fy: 1482 },     // 9:16, nothing to read in Instagram's covered strips
};
// The same climb as the Tuesday video (tuesday-hill/anim.js): up, strain, back down, again.
const K = h => S.scaleFor(h), TOP = 752, START = -175, D = TOP - START, FIRST = 330;
const up = u => u * (1.3 - 0.3 * u), T1 = 1.9, T2 = 2.8, T3 = 4.3, T4 = 4.8, T5 = 8.6;
function state(t, H) {
  const CYCLE = 16.5 / 0.62 * K(H) * Math.cos(A); let x;
  if (t < T1) x = FIRST + (TOP - FIRST) * up(t / T1);
  else if (t < T2) x = TOP + Math.sin((t - T1) * 44) * 1.8 * (1 - (t - T1) / (T2 - T1));
  else if (t < T3) x = TOP - D * 1.06 * Math.pow((t - T2) / (T3 - T2), 2.1);
  else if (t < T4) x = START - D * 0.06;
  else if (t < T5) x = START + D * up((t - T4) / (T5 - T4));
  else x = TOP;
  return { x0: x, rot: (x - TOP) / Math.cos(A) / (12.5 * K(H)) * 180 / Math.PI, gait: { phase: 0.57 + (x - TOP) / CYCLE }, forever: t >= T2 + 0.3 };
}
(async () => {
  const mode = process.argv[2];
  const b = await chromium.launch();
  const shoot = async (v, out, shots) => {
    fs.mkdirSync(out, { recursive: true });
    const p = await b.newPage({ deviceScaleFactor: 1, viewport: { width: v.w, height: v.h } });
    await p.setContent(`<!doctype html><html><head><meta charset="utf-8">${S.FONTS}<style>*{margin:0}body{width:${v.w}px;height:${v.h}px;overflow:hidden}</style></head><body><svg id="s" xmlns="http://www.w3.org/2000/svg" width="${v.w}" height="${v.h}" viewBox="0 0 ${v.w} ${v.h}">${eve(v)}</svg></body></html>`, { waitUntil: 'networkidle' });
    await p.evaluate(() => document.fonts.ready);
    for (const [name, opt] of shots) {
      await p.evaluate(h => { document.getElementById('s').innerHTML = h; }, eve(Object.assign({}, v, opt)));
      await p.screenshot({ path: path.join(out, name + '.png') });
    }
    await p.close();
  };
  if (mode === 'still') for (const [n, v] of Object.entries(VARIANTS)) await shoot(v, process.argv[3], [['christmas-eve-' + n, { t: 3.3 }]]);
  else {
    const v = VARIANTS[process.argv[3]], probe = mode === 'probe';
    const times = probe ? [0.5, 1.3, 2.2, 3.0, 3.7, 4.3, 5.4, 6.4, 8.0, 9.5] : Array.from({ length: 300 }, (_, i) => i / 30);
    await shoot(v, process.argv[4], times.map((t, i) => [(probe ? 'p' : 'f') + String(i).padStart(4, '0'), { t, state: state(t, v.h) }]));
  }
  await b.close();
})();
