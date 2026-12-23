// Draws story.html as a 1080x1920 JPEG for Instagram.
// Use: node render.js <outfile.jpg>
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const out = process.argv[2] || 'advice-column-still-on-story.jpg';
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto('file://' + path.join(__dirname, 'story.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: out, type: 'jpeg', quality: 92 });
  await browser.close();
  console.log('wrote', out);
})();
