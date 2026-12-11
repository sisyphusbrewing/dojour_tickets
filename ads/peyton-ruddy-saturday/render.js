// Turns ad.html into the ad picture. Usage: node ads/peyton-ruddy-saturday/render.js <out.jpg>
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const out = process.argv[2] || 'peyton-ruddy-saturday-4x5.jpg';
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'ad.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: out, type: 'jpeg', quality: 93 });
  await browser.close();
})();
