// The four green room prints (Sam, Dec 25 2026): Say something poster, house
// rules, upcoming shows, and the door sign with the comic's name on the boulder.
// One Letter page each, in colour, in the printed-sign look.
//   node make.js [all|say|rules|shows|door] ["Comic Name"]
// The door sign is the one that changes: node make.js door "Geoff Asmus & Tommy Brennan"
// Upcoming shows are read from shows.json (copied from the show calendar).
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const REPO = process.env.REPO || '/home/user/dojour_tickets';
const hillKit = require(path.join(REPO, 'social/weekly-mics/tuesday-hill/story.js'));
const DEG = Math.PI / 180, A = hillKit.A;
const C = { slate: '#4a6c86', char: '#393636', gray: '#6f6d6e', pale: '#dbe5ee', rule: '#b9bdc2', red: '#b55240' };
const here = f => 'file://' + path.join(__dirname, f);
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');

const HEAD = `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,500;0,900;1,600;1,700&family=Oswald:wght@400;500;600&family=Barlow+Condensed:wght@100&display=swap" rel="stylesheet">
<style>
@page{size:8.5in 11in;margin:0}
*{box-sizing:border-box;margin:0;padding:0}
body{width:8.5in;height:11in;background:#fff;color:${C.char};padding:.4in;font-family:'Playfair Display',serif}
.frame{height:100%;border:2.5px solid ${C.char};padding:5px}
.inner{height:100%;border:.9px solid ${C.rule};position:relative;padding:.5in .55in 0;overflow:hidden}
.band{position:relative;width:max-content;margin:0 auto;transform:rotate(-2.2deg)}
.band::before{content:"";position:absolute;inset:0;background:${C.char};transform:translate(8px,8px)}
.band div{position:relative;background:${C.slate};color:#fff;font:900 50pt/1 'Playfair Display';padding:.1in .45in .17in;white-space:nowrap}
.band em{font-style:italic;font-weight:700;color:${C.pale}}
.cap{font-family:Oswald;font-weight:600;letter-spacing:.06em;text-transform:uppercase}
.foot{position:absolute;left:.55in;right:.5in;bottom:.22in;display:flex;align-items:flex-end;justify-content:space-between}
.foot p{font:italic 600 11.5pt 'Playfair Display';color:${C.gray}}
.foot img{width:.9in}
</style></head><body><div class="frame"><div class="inner">`;
const FOOT = line => `<div class="foot"><p>${line}</p><img src="${here('badge.png')}" alt=""></div></div></div></body></html>`;

// 1. Say something. The words are the ones on the sign that has been up since
// Nov 17 2026 (safe/make_sign.py); only the look changed. The three squares are
// real size (34, 44, 54 mm) so any usual NFC tag covers the middle.
function say() {
  const qr = `<img src="${here('qr.png')}" alt="">`;
  return HEAD + `<style>
.lead{margin-top:.5in;text-align:center;font:900 24pt/1.2 'Playfair Display'}
.sub{margin-top:.12in;text-align:center;font:500 16.5pt/1.45 'Playfair Display'}
.ways{margin-top:.32in;display:flex;justify-content:space-around;align-items:flex-start}
.way{width:3in;text-align:center}
.way .cap{font-size:14pt;color:${C.slate};margin-bottom:.14in}
.box{height:54mm;display:flex;align-items:center;justify-content:center;position:relative}
.box img{width:1.95in;height:1.95in;image-rendering:pixelated}
.sq{position:absolute;border:1.4px solid ${C.char};border-radius:9px;left:50%;top:50%;transform:translate(-50%,-50%)}
.sq.b{border-color:#8d9296;border-width:1px}.sq.c{border-color:${C.rule};border-width:1px}
.sq span{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font:400 7.5pt Oswald;letter-spacing:.08em;color:#8d9296}
.hint{margin-top:.09in;font:400 9.5pt Oswald;letter-spacing:.04em;color:${C.gray}}
.or{margin-top:.24in;text-align:center;font:italic 600 13pt 'Playfair Display';color:${C.gray}}
.link{text-align:center;font:600 25pt Oswald;letter-spacing:.03em;margin-top:.03in}
.who{margin-top:.16in;text-align:center;font:500 13.5pt/1.45 'Playfair Display'}
.red{position:absolute;left:.55in;right:.55in;bottom:.5in;background:${C.red};color:#fff;text-align:center;padding:.13in 0 .15in}
.red b{display:block;font:600 21pt Oswald;letter-spacing:.04em}
.red span{font:500 12.5pt 'Playfair Display'}
</style>
<div class="band"><div>Say <em>something.</em></div></div>
<div class="lead">Someone here make you feel unsafe?</div>
<div class="sub">Cross a line with you, or with someone else?<br>Tell us. You don't have to give your name.</div>
<div class="ways">
 <div class="way"><div class="cap">Scan this</div><div class="box">${qr}</div></div>
 <div class="way"><div class="cap">or hold your phone here</div><div class="box">
  <div class="sq" style="width:54mm;height:54mm"></div><div class="sq b" style="width:44mm;height:44mm"></div>
  <div class="sq c" style="width:34mm;height:34mm"><span>tag goes in the middle</span></div></div>
  <div class="hint">iPhone: top of the phone. Android: the back.</div></div>
</div>
<div class="or">Or go to</div><div class="link">staff.sisyphusbrewing.com/safe</div>
<div class="who">It goes to Sam, to Grace, or to both. You pick.<br>Nothing about your phone is kept.<br>Leave a way to reach you if you want us to follow up.</div>
<div class="red"><b>In danger right now? Call 911.</b><span>Then tell whoever is behind the bar.</span></div>
</div></div></body></html>`;
}

// 2. House rules. First pass in Sam's voice; the words are his to change.
const RULES = [
  ['You keep the door.', 'All of it. 100%, since day one. We sell beer.'],
  ['The clock in here is the clock on stage.', "Blue means nobody's up. Once it starts counting, somebody is, and it might be you."],
  ['We record the show.', 'If we have your email, your set is in it by morning. The link is good for two weeks, so download it.'],
  ['Be good to the staff, the crowd and each other.', "This house is generous right up until someone's a jerk about it."],
  ['Something feel off? Say something.', "To a bartender, to Sam, or on the poster in this room. You don't have to give your name."],
  ['Need anything? Ask.', "That's the whole rule. -Sam"],
];
function rules() {
  return HEAD + `<style>
ol{list-style:none;margin-top:.46in}
li{display:flex;gap:.24in;padding:.15in 0 .18in;border-bottom:.9px solid ${C.rule}}
li:last-child{border-bottom:0}
.n{flex:none;width:.5in;font:italic 700 38pt/1 'Playfair Display';color:${C.slate};text-align:right}
h2{font:600 18pt/1.2 Oswald;letter-spacing:.04em;text-transform:uppercase}
li p{margin-top:.05in;font:500 14pt/1.38 'Playfair Display';color:#4b4949}
</style>
<div class="band"><div>House <em>Rules</em></div></div>
<ol>${RULES.map((r, i) => `<li><span class="n">${i + 1}</span><div><h2>${esc(r[0])}</h2><p>${esc(r[1])}</p></div></li>`).join('')}</ol>
` + FOOT('One must imagine the comic happy.');
}

// 3. Upcoming shows, from shows.json.
function shows() {
  const d = JSON.parse(fs.readFileSync(path.join(__dirname, 'shows.json'), 'utf8'));
  return HEAD + `<style>
ul{list-style:none;margin-top:.42in}
li{display:flex;align-items:baseline;gap:.12in;padding:.1in 0 .12in;border-bottom:.9px solid ${C.rule}}
.when{flex:none;width:1.82in;font:500 11pt Oswald;letter-spacing:.05em;text-transform:uppercase;color:${C.slate}}
.who{font:900 14.5pt/1.1 'Playfair Display';flex:1;white-space:nowrap}
.time{flex:none;text-align:right;font:400 10pt Oswald;letter-spacing:.04em;color:${C.gray}}
.wk{margin-top:.24in;display:flex;gap:.2in}
.wk div{flex:1;background:${C.slate};color:#fff;padding:.09in .16in .11in}
.wk b{display:block;font:600 14pt Oswald;letter-spacing:.06em;text-transform:uppercase}
.wk span{font:italic 600 11.5pt 'Playfair Display';color:${C.pale}}
.mo{margin-top:.11in;text-align:center;font:400 10.5pt Oswald;letter-spacing:.04em;color:${C.gray}}
</style>
<div class="band"><div>Coming <em>Up</em></div></div>
<ul>${d.shows.map(s => `<li><span class="when">${esc(s[1])}</span><div class="who">${esc(s[0])}</div><div class="time">${esc(s[2])}</div></li>`).join('')}</ul>
<div class="wk">${d.weekly.map(w => `<div><b>${esc(w[0])}: ${esc(w[1])}</b><span>${esc(w[2])}</span></div>`).join('')}</div>
<div class="mo">${esc(d.monthly)}</div>
` + FOOT(`Tickets at sisyphusbrewing.com. Printed ${esc(d.asof)}.`);
}

// 4. The door sign. The business card's little man (pusher() in the Tuesday
// hill art) pushes a boulder far too big for him, and the boulder carries the
// comic's name. The logo's tilted band is the hill.
function bigRockMan(P0, k, R, col) {
  // Same man, same pose as hillKit.pusher; only the rock is bigger. The rock is
  // set down on the hill wherever its face meets his hands.
  const S = 14 * DEG, g = x => 50 - Math.tan(S) * x, c0 = [72, g(72)];
  const uc = [Math.cos(S), -Math.sin(S)], nc = [-Math.sin(S), -Math.cos(S)];
  const u = [Math.cos(A), -Math.sin(A)], n = [-Math.sin(A), -Math.cos(A)];
  const M = p => { const d = [p[0] - c0[0], p[1] - c0[1]], s = d[0] * uc[0] + d[1] * uc[1], h = d[0] * nc[0] + d[1] * nc[1]; return [P0[0] + k * (s * u[0] + h * n[0]), P0[1] + k * (s * u[1] + h * n[1])]; };
  const small = hillKit.pusher(P0, A, k, col);            // the man himself, drawn by the shared code
  const hand = [56.0, 21.3];                               // where his leading hand sits in that pose
  let lo = 60, hi = 140;
  const centre = x => [x - R * Math.sin(S), g(x) - R * Math.cos(S)];
  for (let i = 0; i < 50; i++) { const m = (lo + hi) / 2, c = centre(m); (Math.hypot(c[0] - hand[0], c[1] - hand[1]) > R + 0.55) ? hi = m : lo = m; }
  const c = M(centre(lo));
  return { man: small.svg, rock: { cx: c[0], cy: c[1], r: R * k } };
}
function door(name) {
  // A stage at night: charcoal backdrop, marquee bulbs round the edge, a warm
  // spotlight on the boulder, the slate hill, the man in white.
  const W = 816, H = 1056, k = 9.2, R = 22, S = 14 * DEG, GOLD = '#f2c14e';
  const col = { man: '#f6f5f1', far: '#b9c2cb' };
  const L = 38, T = 38, Rt = W - 38, B = H - 38;            // the printed panel (0.4 in white edge)
  const ground = x => 842 - (x - L) * Math.tan(S);
  const P0 = [500, ground(500)];
  const s = slopeRockMan(P0, k, R, col, S), r = s.rock;
  let bulbs = '';
  const dot = (x, y, i) => bulbs += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5.2" fill="${i % 2 ? '#fff' : GOLD}"/>`;
  const nx = 27, ny = 36, x0 = L + 17, x1 = Rt - 17, y0 = T + 17, y1 = B - 17; let i = 0;
  for (let a = 0; a < nx; a++) dot(x0 + (x1 - x0) * a / nx, y0, i++);
  for (let a = 0; a < ny; a++) dot(x1, y0 + (y1 - y0) * a / ny, i++);
  for (let a = 0; a < nx; a++) dot(x1 - (x1 - x0) * a / nx, y1, i++);
  for (let a = 0; a < ny; a++) dot(x0, y1 - (y1 - y0) * a / ny, i++);
  const spark = (x, y, z, c) => `<path d="M${x} ${y - z} Q${x} ${y} ${x + z} ${y} Q${x} ${y} ${x} ${y + z} Q${x} ${y} ${x - z} ${y} Q${x} ${y} ${x} ${y - z}Z" fill="${c}"/>`;
  const st = `font-family="'Barlow Condensed', sans-serif" font-weight="100" font-size="72" letter-spacing="5" text-anchor="middle"`;
  const wx = 418, wy = ground(wx) + 128;
  return HEAD.replace('padding:.5in .55in 0', 'padding:0').replace('.frame{height:100%;border:2.5px solid', '.frame{height:100%;border:0 solid').replace(`border:.9px solid ${C.rule};position:relative`, 'border:0;position:relative') + `<style>
svg.scene{position:absolute;left:-.4in;top:-.4in;width:8.5in;height:11in}
h1{position:absolute;left:0;right:0;top:.72in;text-align:center;font:900 50pt/1 'Playfair Display';color:#fff}
h1 em{font-style:italic;font-weight:700;color:${GOLD}}
#nm{position:absolute;display:flex;flex-direction:column;align-items:center;justify-content:center;color:${C.char};font-family:Oswald;font-weight:600;text-transform:uppercase;letter-spacing:.03em;line-height:1.08;text-align:center;transform:rotate(-8deg)}
#nm span{white-space:nowrap}
</style>
<svg class="scene" viewBox="0 0 ${W} ${H}">
 <defs>
  <clipPath id="in"><rect x="${L}" y="${T}" width="${Rt - L}" height="${B - T}"/></clipPath>
  <linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${GOLD}" stop-opacity=".5"/><stop offset="1" stop-color="${GOLD}" stop-opacity=".12"/></linearGradient>
  <radialGradient id="rock" cx=".42" cy=".34" r=".8"><stop offset="0" stop-color="#fff6dc"/><stop offset=".62" stop-color="#ecdfbd"/><stop offset="1" stop-color="#c9b98f"/></radialGradient>
 </defs>
 <g clip-path="url(#in)">
  <rect x="${L}" y="${T}" width="${Rt - L}" height="${B - T}" fill="#2b2929"/>
  <polygon points="${r.cx - 150},${T} ${r.cx - 40},${T} ${r.cx + r.r * 1.5},${B} ${r.cx - r.r * 1.35},${B}" fill="url(#beam)"/>
  ${spark(118, 300, 13, GOLD)}${spark(205, 392, 8, '#fff')}${spark(92, 470, 7, '#fff')}${spark(700, 268, 9, '#fff')}${spark(250, 262, 6, GOLD)}${spark(318, 500, 6, GOLD)}
  <polygon points="${L},${ground(L)} ${Rt},${ground(Rt)} ${Rt},${B} ${L},${B}" fill="${C.slate}"/>
  <polygon points="${L},${ground(L)} ${Rt},${ground(Rt)} ${Rt},${ground(Rt) + 8} ${L},${ground(L) + 8}" fill="#fff"/>
  <g transform="translate(${wx},${wy}) skewY(-14)">
   <text ${st} fill="#fff" stroke="#fff" stroke-width="8.6" stroke-linejoin="round" stroke-linecap="round">YOUR TURN TO PUSH.</text>
   <text ${st} fill="${C.slate}" stroke="${C.slate}" stroke-width=".6">YOUR TURN TO PUSH.</text></g>
  <circle cx="${r.cx}" cy="${r.cy}" r="${r.r}" fill="url(#rock)"/>
  <circle cx="${r.cx - r.r * .56}" cy="${r.cy - r.r * .56}" r="${r.r * .085}" fill="#d8c9a1"/>
  <circle cx="${r.cx + r.r * .66}" cy="${r.cy - r.r * .3}" r="${r.r * .06}" fill="#cdbd93"/>
  <circle cx="${r.cx + r.r * .42}" cy="${r.cy + r.r * .68}" r="${r.r * .08}" fill="#bfae84"/>
  <circle cx="${r.cx - r.r * .62}" cy="${r.cy + r.r * .5}" r="${r.r * .05}" fill="#cdbd93"/>
  ${s.man}
  ${bulbs}
 </g>
</svg>
<h1>Welcome to <em>Sisyphus!</em></h1>
<div id="nm" data-cx="${r.cx - 38.4}" data-cy="${r.cy - 38.4}" data-r="${r.r}"></div>
<script>
// Fit the name inside the boulder: try it on 1, 2 and 3 lines and keep the biggest that stays inside the circle.
const name=${JSON.stringify(name)}, el=document.getElementById('nm'), R=+el.dataset.r*0.86;
el.style.left=(el.dataset.cx-R)+'px'; el.style.top=(el.dataset.cy-R)+'px'; el.style.width=el.style.height=(2*R)+'px';
function splits(w){const out=[[w.join(' ')]];for(let i=1;i<w.length;i++){out.push([w.slice(0,i).join(' '),w.slice(i).join(' ')]);for(let j=i+1;j<w.length;j++)out.push([w.slice(0,i).join(' '),w.slice(i,j).join(' '),w.slice(j).join(' ')]);}return out;}
function fits(lines,px){el.style.fontSize=px+'px';el.innerHTML=lines.map(l=>'<span>'+l.replace(/&/g,'&amp;')+'</span>').join('');
  const sp=[...el.children],n=sp.length,lh=px*1.08;return sp.every((s,i)=>{const y=Math.abs((i-(n-1)/2)*lh)+lh/2;if(y>=R)return false;return s.offsetWidth/2<=Math.sqrt(R*R-y*y);});}
document.fonts.ready.then(()=>{let best=[0,null];for(const L of splits(name.split(/\\s+/))){let lo=8,hi=200;while(hi-lo>.5){const m=(lo+hi)/2;fits(L,m)?lo=m:hi=m;}if(lo>best[0])best=[lo,L];}
  fits(best[1],best[0]);document.body.dataset.done=best[0].toFixed(1);});
</script>
</div></div></body></html>`;
}
// The man and his oversized rock on any slope (the first version used the logo band's 8 degrees).
function slopeRockMan(P0, k, R, col, slope) {
  const S = 14 * DEG, g = x => 50 - Math.tan(S) * x, c0 = [72, g(72)];
  const uc = [Math.cos(S), -Math.sin(S)], nc = [-Math.sin(S), -Math.cos(S)];
  const u = [Math.cos(slope), -Math.sin(slope)], n = [-Math.sin(slope), -Math.cos(slope)];
  const M = p => { const d = [p[0] - c0[0], p[1] - c0[1]], s = d[0] * uc[0] + d[1] * uc[1], h = d[0] * nc[0] + d[1] * nc[1]; return [P0[0] + k * (s * u[0] + h * n[0]), P0[1] + k * (s * u[1] + h * n[1])]; };
  const small = hillKit.pusher(P0, slope, k, col), hand = [56.0, 21.3];
  let lo = 60, hi = 140;
  const centre = x => [x - R * Math.sin(S), g(x) - R * Math.cos(S)];
  for (let i = 0; i < 50; i++) { const m = (lo + hi) / 2, c = centre(m); (Math.hypot(c[0] - hand[0], c[1] - hand[1]) > R + 0.55) ? hi = m : lo = m; }
  const c = M(centre(lo));
  return { man: small.svg, rock: { cx: c[0], cy: c[1], r: R * k } };
}

const PAGES = {
  say: [say, '1 - Say something'], rules: [rules, '2 - House rules'],
  shows: [shows, '3 - Coming up'], door: [door, '4 - Door sign'],
};
(async () => {
  const which = process.argv[2] || 'all', name = process.argv[3] || 'Nathan Lund';
  const out = path.join(__dirname, 'out'); fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch();
  for (const key of Object.keys(PAGES)) {
    if (which !== 'all' && which !== key) continue;
    const [fn, label] = PAGES[key], title = key === 'door' ? `${label} - ${name}` : label;
    const html = path.join(out, key + '.html'); fs.writeFileSync(html, fn(name));
    const p = await b.newPage({ viewport: { width: 816, height: 1056 }, deviceScaleFactor: 2 });
    await p.goto('file://' + html); await p.waitForLoadState('networkidle'); await p.evaluate(() => document.fonts.ready);
    if (key === 'door') await p.waitForFunction(() => document.body.dataset.done);
    await p.pdf({ path: path.join(out, `Green room ${title}.pdf`), width: '8.5in', height: '11in', printBackground: true });
    await p.screenshot({ path: path.join(out, key + '.png') });
    console.log(title, key === 'door' ? 'name size ' + await p.evaluate(() => document.body.dataset.done) : '');
    await p.close();
  }
  await b.close();
})();
