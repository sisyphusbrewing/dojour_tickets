// End tag for show clips (Sam, Dec 14 2026: "maybe a fun Sisyphus animation at the end").
// The official logo's tilted band is the hill. The boulder gets away and rolls down
// on its own, then the little man from Sam's business card pushes it back up.
// Usage: node outro.js <wide|reel> <outdir> [probe]
// Then: ffmpeg -framerate 30 -i <outdir>/f%04d.png -f lavfi -i anullsrc=r=48000:cl=stereo -shortest -c:v libx264 -crf 14 -pix_fmt yuv420p -c:a aac out.mp4
// The two finished files sit beside this script; show clips get one joined on the end
// (4.2 seconds, 30 a second, silent).
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const S = require(path.join(__dirname, '..', 'weekly-mics', 'tuesday-hill', 'story.js'));
const shape = process.argv[2] || 'wide', out = process.argv[3] || 'frames', probe = process.argv[4] === 'probe';
const V = shape === 'reel' ? { w: 1080, h: 1920, lw: 900, cy: 1010, k: 9.4, t1: 1370, t2: 1450, fs: 40 }
                           : { w: 1920, h: 1080, lw: 1060, cy: 610, k: 10.6, t1: 905, t2: 975, fs: 40 };
const W = V.w, H = V.h, FPS = 30, DUR = 4.2, BG = '#2b2929';
const T = S.THEMES.dark;
const logo = S.pieces('slant', ['rules', 'word', 'inline'], { K: '#ffffff', W: BG });
const s = V.lw / logo.w, cx = W / 2;
// the top edge of the logo's top rule, carried across the whole picture
const lx = x => cx + (x - logo.cx) * s, ly = y => V.cy + (y - logo.cy) * s;
const gx0 = lx(117.137), gy0 = ly(353.496);
const ground = x => gy0 - (x - gx0) * S.TAN;
const R = 12.5 * V.k;
const CYCLE = 16.5 / 0.62 * V.k * Math.cos(S.A);
const END = W * 0.60, START = -R * 1.6;
const ease = u => u < 0 ? 0 : u > 1 ? 1 : u * u * (3 - 2 * u);
function rockSvg(c, rot) {
  const spots = [[-0.42, -0.1, 0.2], [0.3, 0.38, 0.15], [0.22, -0.48, 0.11], [-0.2, 0.52, 0.09]];
  return `<clipPath id="rk"><circle cx="${c.cx}" cy="${c.cy}" r="${c.r}"/></clipPath>
  <circle cx="${c.cx}" cy="${c.cy}" r="${c.r}" fill="${T.rock}"/>
  <circle clip-path="url(#rk)" cx="${c.cx + c.r * 0.2}" cy="${c.cy - c.r * 0.2}" r="${c.r * 0.92}" fill="${T.rockLit}"/>
  <g clip-path="url(#rk)"><g transform="rotate(${rot} ${c.cx} ${c.cy})">${spots.map(p => `<circle cx="${c.cx + p[0] * c.r}" cy="${c.cy + p[1] * c.r}" r="${p[2] * c.r}" fill="${T.rock}" fill-opacity=".45"/>`).join('')}</g></g>`;
}
function frame(t) {
  let actors = '';
  const T_ROLL0 = 0.15, T_ROLL1 = 1.15, T_PUSH0 = 1.45, T_PUSH1 = 3.75;
  if (t < T_ROLL1) {               // the boulder on its own, downhill, faster and faster
    const u = Math.max(0, (t - T_ROLL0) / (T_ROLL1 - T_ROLL0));
    const x = (W + R * 1.3) - (W + R * 2.8) * Math.pow(u, 1.7);
    const c = { cx: x - Math.sin(S.A) * R, cy: ground(x) - Math.cos(S.A) * R, r: R };
    actors = rockSvg(c, (x / Math.cos(S.A)) / R * 180 / Math.PI);
  } else if (t >= T_PUSH0) {       // and back up it goes
    const u = (t - T_PUSH0) / (T_PUSH1 - T_PUSH0);
    let x = u < 1 ? START + (END - START) * (u * (1.25 - 0.25 * u)) : END + Math.sin((t - T_PUSH1) * 40) * 1.5;
    const man = S.pusher([x, ground(x)], S.A, V.k, T, { phase: 0.57 + (x - END) / CYCLE });
    actors = rockSvg(man.rock, (x - END) / Math.cos(S.A) / R * 180 / Math.PI) + man.svg;
  }
  const a1 = ease((t - 0.9) / 0.45), a2 = ease((t - 1.5) / 0.45), fade = 1 - ease(t / 0.2);
  return `<rect width="${W}" height="${H}" fill="${BG}"/>
  <polygon points="-20,${ground(-20)} ${W + 20},${ground(W + 20)} ${W + 20},${ground(W + 20) + 1.117 * s} -20,${ground(-20) + 1.117 * s}" fill="${S.BRAND.B}" fill-opacity=".55"/>
  ${actors}
  ${S.place(logo, cx, V.cy, { scale: s })}
  <text x="${cx}" y="${V.t1}" text-anchor="middle" ${S.MONT} font-weight="800" font-size="${V.fs}" letter-spacing="${V.fs * 0.26}" fill="#a9c3d8" fill-opacity="${a1}">COMEDY CLUB · MINNEAPOLIS</text>
  <text x="${cx}" y="${V.t2}" text-anchor="middle" ${S.MONT} font-weight="700" font-size="${V.fs * 0.95}" letter-spacing="1.5" fill="#ffffff" fill-opacity="${a2}">sisyphusbrewing.com</text>
  <rect width="${W}" height="${H}" fill="#000" fill-opacity="${fade}"/>`;
}
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  const p = await b.newPage({ deviceScaleFactor: 1, viewport: { width: W, height: H } });
  await p.setContent(`<!doctype html><html><head><meta charset="utf-8">${S.FONTS}<style>*{margin:0}body{width:${W}px;height:${H}px;overflow:hidden;background:#000}</style></head><body><svg id="s" xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${frame(3)}</svg></body></html>`, { waitUntil: 'networkidle' });
  await p.evaluate(() => document.fonts.ready);
  const times = probe ? [0.4, 0.8, 1.1, 1.8, 2.6, 4.1] : Array.from({ length: Math.round(FPS * DUR) }, (_, i) => i / FPS);
  let i = 0;
  for (const t of times) {
    await p.evaluate(h => { document.getElementById('s').innerHTML = h; }, frame(t));
    await p.screenshot({ path: path.join(out, (probe ? 'p' : 'f') + String(i++).padStart(4, '0') + '.png') });
  }
  await b.close();
})();
