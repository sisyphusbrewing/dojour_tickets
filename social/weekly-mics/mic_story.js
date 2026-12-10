// The two weekly mic stories, made by themselves (Sam, Dec 9 2026: "the Tuesday
// open mic list should get automatically posted to the Sisyphus Story" and "make
// something that helps automate promotion and graphics for the Thursday
// showcases").
//
//   node mic_story.js tuesday  <outdir>            tonight's list, once it is public (6:35 PM)
//   node mic_story.js thursday <outdir>            tonight's Thursday Showcase receipt
//   node mic_story.js tuesday  <outdir> --sample   made-up names, to look at the art
//
// Tuesday is drawn as a comic's set list taped to the stage floor: the host,
// then the running order the website shows at 6:35, first-timers marked. It
// asks the database to do the 6:30 draw first, in case no staff page was open
// to ask for it. Thursday is the bar receipt Sam OKed on Dec 3 2026
// (thursday-receipt/story.js) with today's date, and the night's curator when
// one is saved on /mic/hosts.html.
//
// The last line printed says whether there is a story to post and its file
// name. It never prints a name: this repo's logs are public.
// Needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (not for --sample).
const fs = require('fs'), path = require('path');
const { execFileSync } = require('child_process');

const TZ = 'America/Chicago';
const ctParts = (d = new Date()) => {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-US', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23', weekday: 'short', }).formatToParts(d).map(x => [x.type, x.value]));
  return { date: `${p.year}-${p.month}-${p.day}`, minutes: +p.hour * 60 + +p.minute, weekday: p.weekday };
};
// "2026-12-15" -> "TUE DEC 15"
const dayLabel = iso => {
  const d = new Date(iso + 'T12:00:00Z');
  return `${['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'][d.getUTCDay()]} ${['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'][d.getUTCMonth()]} ${d.getUTCDate()}`;
};
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// A name as it goes on the list: one line, no stray spaces, never longer than a line can hold.
const tidy = s => String(s == null ? '' : s).replace(/\s+/g, ' ').trim().slice(0, 40);
const MAX_NAMES = 20;   // the most comics the sheet holds; the biggest night so far had 17

// What to do with what the database said. Kept apart from the drawing so it can be checked.
function tuesdayPlan(lineup) {
  if (!lineup || !Array.isArray(lineup.lineup)) return { post: false, why: 'no lineup yet' };
  const names = lineup.lineup.map(x => ({ name: tidy(x.name), first: !!x.first })).filter(x => x.name);
  if (names.length < 3) return { post: false, why: 'fewer than 3 names' };
  return { post: true, date: lineup.mic_date, host: tidy(lineup.host_name), names: names.slice(0, MAX_NAMES), more: Math.max(names.length - MAX_NAMES, 0) };
}
function thursdayPlan(week, showtimes, today) {
  const t = week && week.thursday;
  if (!t || t.date !== today) return { post: false, why: 'not a Thursday' };
  const on = (showtimes || []).some(s => ctParts(new Date(s.starts_at)).date === today);
  if (!on) return { post: false, why: 'no Thursday Showcase on the calendar today' };
  return { post: true, date: today, host: tidy(t.host) };
}

async function db(pathAndQuery, body) {
  const url = process.env.SUPABASE_URL, key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) throw new Error('SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are needed');
  const r = await fetch(`${url}/rest/v1/${pathAndQuery}`, {
    method: body ? 'POST' : 'GET',
    headers: { apikey: key, Authorization: `Bearer ${key}`, 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(`database said ${r.status} for ${pathAndQuery.split('?')[0]}`);
  return r.json();
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

// ---- Tuesday: the set list on the stage floor -------------------------------
// Small steady wobble per line, so the sheet looks written by hand and the same
// list always draws the same way.
const wob = (i, k) => (Math.sin(i * 12.9898 + k * 78.233) * 43758.5453) % 1;
const STAR = 'M0,-17 L4.6,-5.6 16.6,-5.2 7.2,2.4 10.4,14.2 0,7.4 -10.6,14 -7,2.2 -16.4,-5.4 -4.4,-5.8 Z';

// The hop and barrel badge, from the official logo's own paths (tuesday-hill/kit.json).
function badge(colors) {
  const kit = JSON.parse(fs.readFileSync(path.join(__dirname, 'tuesday-hill', 'kit.json'), 'utf8')).barrelmark;
  let bb = [1e9, 1e9, -1e9, -1e9], svg = '';
  for (const n of ['arcTop', 'barrel', 'hopsL', 'hopsR']) {
    const p = kit[n];
    bb = [Math.min(bb[0], p.bb[0]), Math.min(bb[1], p.bb[1]), Math.max(bb[2], p.bb[2]), Math.max(bb[3], p.bb[3])];
    for (const line of p.paths) svg += line.replace(/@(\w)@/g, (_, c) => colors[c]);
  }
  return { svg, bb, w: bb[2] - bb[0], h: bb[3] - bb[1] };
}

function tuesdayHtml(plan) {
  const seal = badge({ B: '#393637', W: '#f4f1e8', K: '#393637' });
  const n = plan.names.length + (plan.more ? 1 : 0);
  const rows = plan.names.map((x, i) => `
    <div class="row" style="transform:rotate(${(wob(i, 1) * 0.9).toFixed(2)}deg) translateX(${(wob(i, 2) * 7).toFixed(1)}px)">
      <span class="num">${i + 1}.</span><span class="name">${esc(x.name)}</span>${x.first ? `<span class="first"><svg viewBox="-19 -19 38 38"><path d="${STAR}"/></svg>first time</span>` : ''}
    </div>`).join('') + (plan.more ? `<div class="row"><span class="num"></span><span class="name">and ${plan.more} more</span></div>` : '');
  const tape = (x, y, r, w = 220) => `<div class="tape" style="left:${x}px;top:${y}px;width:${w}px;transform:rotate(${r}deg)"></div>`;
  return `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Permanent+Marker&family=Montserrat:wght@600;700&display=swap" rel="stylesheet">
<style>
*{margin:0;box-sizing:border-box}
body{width:1080px;height:1920px;overflow:hidden;position:relative;font-family:'Permanent Marker',cursive;color:#393637;
  background:
    radial-gradient(ellipse 760px 900px at 50% 46%, rgba(255,255,255,.17), rgba(255,255,255,0) 70%),
    repeating-linear-gradient(94deg, rgba(0,0,0,0) 0 212px, rgba(0,0,0,.34) 212px 216px),
    repeating-linear-gradient(94deg, rgba(255,255,255,.022) 0 9px, rgba(0,0,0,.03) 9px 23px),
    #2b2929}
/* Everything to read sits on the paper, between y=250 and y=1650, clear of Instagram's own buttons. */
.sheet{position:absolute;left:112px;top:232px;width:856px;height:1436px;background:#f4f1e8;transform:rotate(1.3deg);
  box-shadow:0 26px 60px rgba(0,0,0,.55), 0 3px 8px rgba(0,0,0,.35);padding:58px 60px 40px 58px;display:flex;flex-direction:column}
.tape{position:absolute;height:70px;background:#4b6c86;box-shadow:0 5px 12px rgba(0,0,0,.4);
  background-image:repeating-linear-gradient(90deg, rgba(255,255,255,.05) 0 3px, rgba(0,0,0,.05) 3px 6px)}
.day{font-size:40px;color:#4b6c86;text-align:right;transform:rotate(-1.2deg)}
h1{font-weight:400;font-size:112px;line-height:1;letter-spacing:-1px;white-space:nowrap;transform:rotate(-1.6deg);transform-origin:left;margin-top:-6px}
.under{display:block;width:700px;height:26px;margin:4px 0 0 4px;flex:none}
.under path{fill:none;stroke:#393637;stroke-width:8;stroke-linecap:round}
.host{font-size:50px;margin:18px 0 10px;color:#4b6c86;white-space:nowrap;overflow:hidden}
.list{flex:1 1 0;min-height:0;display:flex;flex-direction:column}
.row{flex:0 0 auto;display:flex;align-items:center;white-space:nowrap;transform-origin:left;overflow:hidden}
.num{width:1.75em;flex:none;color:#6d6a6a}
.name{flex:none}
.first{flex:none;margin-left:.55em;color:#4b6c86;font-size:.6em;display:flex;align-items:center;gap:.25em}
.first svg{width:1.25em;height:1.25em}.first path{fill:none;stroke:#4b6c86;stroke-width:3.4;stroke-linejoin:round}
.sign{flex:none;display:flex;align-items:center;gap:26px;border-top:5px solid #393637;padding-top:22px;margin-top:10px}
.sign div{font-size:34px;line-height:1.24}
.next{flex:none;font-family:Montserrat,sans-serif;font-weight:600;font-size:25px;color:#393637;margin-top:16px;text-align:center}
.next b{font-weight:700}
</style></head><body>
<div class="sheet">
  <div class="day">${esc(dayLabel(plan.date))} &middot; 7 PM &middot; free</div>
  <h1>Tonight&rsquo;s list</h1>
  <svg class="under" viewBox="0 0 700 26"><path d="M6,15 C130,4 270,22 410,11 S610,6 694,14"/></svg>
  <div class="host">${plan.host ? `Host: ${esc(plan.host)}` : '&nbsp;'}</div>
  <div class="list" data-n="${n}">${rows}</div>
  <div class="sign"><svg width="150" height="104" viewBox="${seal.bb[0]} ${seal.bb[1]} ${seal.w} ${seal.h}">${seal.svg}</svg>
    <div>Drawn from a hat at 6:30.<br>The hat has no favorites.</div></div>
  <div class="next">Want on next Tuesday&rsquo;s list? <b>sisyphusbrewing.com/pages/open-mic</b></div>
</div>
${tape(48, 206, -31)}${tape(806, 222, 34)}${tape(44, 1606, 29)}${tape(816, 1622, -33)}
<script>
// Rows share the room the paper has left; a long name gets smaller letters
// instead of running off the paper.
document.fonts.ready.then(function () {
  var list = document.querySelector('.list'), n = Math.max(+list.dataset.n, 9);
  var rowH = Math.min(list.clientHeight / n, 92), size = Math.round(Math.min(rowH * 0.78, 64));
  document.querySelectorAll('.row').forEach(function (r) {
    r.style.height = rowH + 'px'; r.style.fontSize = size + 'px';
    var s = size;
    while (r.scrollWidth > r.clientWidth + 1 && s > 20) { s -= 2; r.style.fontSize = s + 'px'; }
  });
  var h = document.querySelector('.host'), hs = 50;
  while (h.scrollWidth > h.clientWidth + 1 && hs > 26) { hs -= 2; h.style.fontSize = hs + 'px'; }
  document.body.setAttribute('data-ready', '1');
});
</script>
</body></html>`;
}

async function drawTuesday(plan, file) {
  const { chromium } = require('playwright');
  const b = await chromium.launch();
  const p = await b.newPage({ deviceScaleFactor: 1, viewport: { width: 1080, height: 1920 } });
  await p.setContent(tuesdayHtml(plan), { waitUntil: 'networkidle' });
  await p.waitForSelector('body[data-ready]');
  await p.screenshot({ path: file, type: 'jpeg', quality: 93 });
  await b.close();
}

const SAMPLE = { mic_date: '2026-12-15', host_name: 'Sample Host', lineup: ['Ada Lovelace', 'Buster Keaton', 'Mary Shelley', 'Nikola Tesla', 'Dorothy Parker', 'Harry Houdini', 'Amelia Earhart', 'Groucho Marx', 'Hedy Lamarr', 'Erik Satie', 'Bartholomew Featherstonehaugh', 'Mae West'].map((name, i) => ({ name, first: [2, 6, 10].includes(i) })) };

async function main() {
  const [night, out = '.', flag] = process.argv.slice(2);
  const sample = flag === '--sample' || flag === '--sample-big';
  const now = ctParts();
  fs.mkdirSync(out, { recursive: true });
  let plan, file;
  if (night === 'tuesday') {
    let lineup = flag === '--sample-big' ? Object.assign({}, SAMPLE, { lineup: SAMPLE.lineup.concat(SAMPLE.lineup.slice(0, 5)) }) : SAMPLE;
    if (!sample) {
      // The list goes public at 6:35 PM. A few minutes early: wait for it.
      const wait = 18 * 60 + 35 - now.minutes;
      if (wait > 0 && wait <= 12) await sleep(wait * 60000 + 20000);
      await db('rpc/mic_draw', { p_date: now.date }).catch(() => null);   // does nothing unless it is draw time and nobody drew
      lineup = await db('rpc/mic_public_lineup', {});
    }
    plan = tuesdayPlan(lineup);
    if (plan.post) { file = `tuesday-list-${plan.date}.jpg`; await drawTuesday(plan, path.join(out, file)); }
  } else if (night === 'thursday') {
    const week = sample ? { thursday: { date: now.date, host: 'Sample Curator' } } : await db('rpc/mic_week_hosts', {});
    const shows = sample ? [{ starts_at: new Date().toISOString() }]
      : await db(`exchange_showtimes?select=starts_at&show_title=eq.${encodeURIComponent('Thursday Showcase')}&starts_at=gte.${new Date(Date.now() - 12 * 3600e3).toISOString()}&starts_at=lte.${new Date(Date.now() + 24 * 3600e3).toISOString()}`);
    plan = thursdayPlan(week, shows, now.date);
    if (plan.post) {
      file = `thursday-showcase-${plan.date}.jpg`;
      execFileSync('node', [path.join(__dirname, 'thursday-receipt', 'story.js'), out, dayLabel(plan.date), plan.host || '', file], { stdio: ['ignore', 'ignore', 'inherit'] });
    }
  } else {
    throw new Error('say tuesday or thursday');
  }
  if (sample && file) { fs.renameSync(path.join(out, file), path.join(out, 'sample-' + file)); file = 'sample-' + file; }   // a sample never passes for the real one
  const said = plan.post ? { post: true, file, names: plan.names ? plan.names.length : undefined, host: !!plan.host } : { post: false, why: plan.why };
  if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, `post=${said.post}\nfile=${file || ''}\nwhy=${said.why || ''}\n`);
  console.log(JSON.stringify(said));
}

module.exports = { ctParts, dayLabel, tidy, esc, tuesdayPlan, thursdayPlan, tuesdayHtml, MAX_NAMES };
if (require.main === module) main().catch(e => { console.error(String(e.message || e)); process.exit(1); });
