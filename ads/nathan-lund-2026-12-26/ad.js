// Day-of push for Nathan Lund, Sat Dec 26 2026, 5 PM (Sam, Dec 25 2026: "push
// lund"). The show moved to 5 PM so the Vikings game can go on the big screen
// after, and the listing says Nathan will call the whole game in his John
// Madden impression. So the picture is Nathan on a TV with a sportscaster's
// yellow pen drawn over him. No team or league logos anywhere.
// Two stills: the Meta ad (1080x1350) and the Instagram story (1080x1920).
// Usage: node ad.js <outdir>      (photo-clean.jpg is made by clean_photo.py)
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const kit = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', 'social', 'weekly-mics', 'tuesday-hill', 'kit.json'), 'utf8'));
const photo = 'data:image/jpeg;base64,' + fs.readFileSync(path.join(__dirname, 'photo-clean.jpg')).toString('base64');
const K = '#393637', B = '#4b6c86', G = '#918f90', W = '#ffffff';
const NIGHT = '#232122';        // the page: the brand charcoal, a step darker
const SKY = '#a9c4d9';          // the slate blue, lightened to read on the dark page
const PEN = '#ffd82e';          // the sportscaster's pen, the one colour off the palette
const TILT = 8.046;             // the logo band's slope, in degrees
const MONT = `font-family="Montserrat, sans-serif"`;
const MARK = `font-family="'Permanent Marker', cursive"`;

// The official logo (stacked, without the word "Brewing"), drawn from its paths.
// On this dark page its charcoal parts are drawn white.
function logo(cx, cy, width) {
  const names = ['band', 'word', 'inline', 'hopsL', 'hopsR', 'barrel'], map = { K: W, B, G: SKY, W };
  let bb = [1e9, 1e9, -1e9, -1e9], out = '';
  for (const n of names) {
    const p = kit.stacked[n];
    bb = [Math.min(bb[0], p.bb[0]), Math.min(bb[1], p.bb[1]), Math.max(bb[2], p.bb[2]), Math.max(bb[3], p.bb[3])];
    out += p.paths.map(l => l.replace(/@(\w)@/g, (_, c) => map[c])).join('');
  }
  const s = width / (bb[2] - bb[0]);
  return `<g transform="translate(${cx},${cy}) scale(${s}) translate(${-(bb[0] + bb[2]) / 2},${-(bb[1] + bb[3]) / 2})">${out}</g>`;
}

// Where things sit in each size. The photo is 1080x1620; (px, py) is the corner
// of the piece of it that shows in the TV, at 1 photo pixel to 1 ad pixel.
const SIZES = {
  'ad': { w: 1080, h: 1350, file: 'nathan-lund-dec26-4x5.jpg',
    head1: 228, head2: 336, headSize: 108,
    tv: { x: 70, y: 384, w: 940, h: 470 }, px: 60, py: 568,
    bandY: 930, when: 1152, after: 1199, logoY: 1288, logoW: 140 },
  'story': { w: 1080, h: 1920, file: 'nathan-lund-dec26-story-9x16.jpg',
    head1: 400, head2: 520, headSize: 118,
    tv: { x: 60, y: 600, w: 960, h: 640 }, px: 50, py: 540,
    bandY: 1322, when: 1530, after: 1590, logoY: 1676, logoW: 140 },
};

function svg(L) {
  const cx = L.w / 2, tv = L.tv;
  // His head in the photo is near (520, 705); the note sits to his right.
  const hx = tv.x + 520 - L.px, hy = tv.y + 705 - L.py;
  const nx = tv.x + tv.w - 205, ny = hy - 40;
  const pen = `stroke="${PEN}" fill="none" stroke-linecap="round" stroke-linejoin="round"`;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${L.w}" height="${L.h}" viewBox="0 0 ${L.w} ${L.h}">
  <defs>
    <clipPath id="tv"><rect x="${tv.x}" y="${tv.y}" width="${tv.w}" height="${tv.h}" rx="34"/></clipPath>
    <pattern id="lines" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="2" fill="#000" opacity="0.16"/></pattern>
    <radialGradient id="tube" cx="0.5" cy="0.45" r="0.75"><stop offset="0.55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity="0.55"/></radialGradient>
    <filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="5" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  </defs>
  <rect width="${L.w}" height="${L.h}" fill="${NIGHT}"/>

  <text x="${cx}" y="${L.head1}" text-anchor="middle" ${MONT} font-weight="900" font-size="${L.headSize}" letter-spacing="-2" fill="${W}">COMEDY AT 5.</text>
  <text x="${cx}" y="${L.head2}" text-anchor="middle" ${MONT} font-weight="900" font-size="${L.headSize}" letter-spacing="-2" fill="${SKY}">VIKINGS AT 7.</text>

  <!-- the TV -->
  <rect x="${tv.x - 12}" y="${tv.y - 12}" width="${tv.w + 24}" height="${tv.h + 24}" rx="44" fill="#121112"/>
  <g clip-path="url(#tv)">
    <image href="${photo}" x="${tv.x - L.px}" y="${tv.y - L.py}" width="1080" height="1620"/>
    <rect x="${tv.x}" y="${tv.y}" width="${tv.w}" height="${tv.h}" fill="url(#lines)"/>
    <rect x="${tv.x}" y="${tv.y}" width="${tv.w}" height="${tv.h}" fill="url(#tube)"/>
  </g>

  <!-- the pen: twice round his head, an arrow, the note, a play on the curtain -->
  <g ${pen} stroke-width="9" filter="url(#glow)">
    <path d="M ${hx - 96} ${hy + 18} C ${hx - 112} ${hy - 82}, ${hx - 20} ${hy - 128}, ${hx + 62} ${hy - 92} C ${hx + 132} ${hy - 58}, ${hx + 128} ${hy + 62}, ${hx + 52} ${hy + 104} C ${hx - 22} ${hy + 140}, ${hx - 112} ${hy + 96}, ${hx - 104} ${hy + 4} C ${hx - 98} ${hy - 72}, ${hx - 30} ${hy - 112}, ${hx + 40} ${hy - 104}"/>
    <path d="M ${nx - 150} ${ny + 78} C ${nx - 190} ${ny + 96}, ${hx + 200} ${hy + 70}, ${hx + 142} ${hy + 36}"/>
    <path d="M ${hx + 178} ${hy + 22} L ${hx + 142} ${hy + 36} L ${hx + 166} ${hy + 68}"/>
    <g stroke-width="7" transform="translate(${tv.x + 92} ${tv.y + tv.h - 250})">
      <path d="M 0 0 L 34 34 M 34 0 L 0 34"/>
      <path d="M 84 22 L 118 56 M 118 22 L 84 56"/>
      <circle cx="26" cy="110" r="19"/>
      <path d="M 52 96 C 96 84, 128 110, 132 152"/>
      <path d="M 114 134 L 132 154 L 148 130"/>
    </g>
  </g>
  <g transform="translate(${nx} ${ny}) rotate(-5)" fill="${PEN}" ${MARK} font-size="44" text-anchor="middle" filter="url(#glow)">
    <text y="-86">CALLS THE</text>
    <text y="-36">WHOLE GAME</text>
    <text y="14">AS JOHN</text>
    <text y="64">MADDEN</text>
  </g>

  <!-- the logo's tilted band, with his name -->
  <g transform="rotate(${-TILT} ${cx} ${L.bandY})">
    <rect x="-80" y="${L.bandY - 86}" width="${L.w + 160}" height="6" fill="${W}"/>
    <rect x="-80" y="${L.bandY - 70}" width="${L.w + 160}" height="140" fill="${B}"/>
    <rect x="-80" y="${L.bandY + 80}" width="${L.w + 160}" height="6" fill="${W}"/>
    <text x="${cx}" y="${L.bandY + 36}" text-anchor="middle" ${MONT} font-weight="900" font-size="100" letter-spacing="4" fill="${W}">NATHAN LUND</text>
  </g>

  <text x="${cx}" y="${L.when}" text-anchor="middle" ${MONT} font-weight="800" font-size="40" letter-spacing="3" fill="${W}">TONIGHT  ·  SAT DEC 26  ·  5 PM  ·  $29</text>
  <text x="${cx}" y="${L.after}" text-anchor="middle" ${MONT} font-weight="700" font-size="30" letter-spacing="1" fill="${SKY}">Stay after. The game goes on the big screen.</text>
  ${logo(cx, L.logoY, L.logoW)}
</svg>`;
}

(async () => {
  const out = process.argv[2] || __dirname;
  const browser = await chromium.launch();
  for (const key of Object.keys(SIZES)) {
    const L = SIZES[key];
    const html = `<!doctype html><html><head><link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@700;800;900&family=Permanent+Marker&display=swap" rel="stylesheet"><style>html,body{margin:0;background:${NIGHT}}svg{display:block}</style></head><body>${svg(L)}</body></html>`;
    const page = await browser.newPage({ viewport: { width: L.w, height: L.h }, deviceScaleFactor: 1 });
    await page.setContent(html, { waitUntil: 'networkidle' });
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(out, L.file), type: 'jpeg', quality: 93 });
    await page.close();
  }
  await browser.close();
})();
