// Rebuild web icons from the single SVG master. Use an installed Playwright.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const img = path.join(root, 'source/view/static/img');
const output = path.join(root, 'docs/brand');

(async () => {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH });
  try {
    const page = await browser.newPage({ deviceScaleFactor: 1 });
    const svg = fs.readFileSync(path.join(img, 'interviewus-symbol.svg'), 'utf8');
    const inverse = fs.readFileSync(path.join(img, 'interviewus-symbol-inverse.svg'), 'utf8');
    for (const [file, size, background] of [
      ['favicon-32.png', 32, 'transparent'], ['apple-touch-icon.png', 180, '#F4F6F5'],
      ['icon-192.png', 192, '#F4F6F5'], ['icon-512.png', 512, '#F4F6F5'],
    ]) {
      await page.setViewportSize({ width: size, height: size });
      await page.setContent(`<style>body{margin:0;display:grid;place-items:center;width:100vw;height:100vh;background:${background}}svg{width:${size === 32 ? '100%' : '72%'};height:auto;display:block}</style>${svg}`);
      await page.screenshot({ path: path.join(img, file), omitBackground: background === 'transparent' });
    }
    const samples = [16, 24, 32, 48, 96];
    await page.setViewportSize({ width: 1200, height: 720 });
    await page.setContent(`<style>*{box-sizing:border-box}body{margin:0;padding:64px;background:#F4F6F5;color:#162626;font-family:Segoe UI,sans-serif}h1{font-size:36px;font-weight:500;margin:0 0 12px}p{margin:0;color:#4B5D5B}.board{display:grid;grid-template-columns:1fr 1fr;gap:32px;margin-top:48px}.sample{height:280px;border:1px solid #D6DFDD;border-radius:16px;padding:40px;display:flex;gap:32px;align-items:center;justify-content:center;background:white}.sample.dark{background:#1B2827}.sample svg{width:144px;height:144px}.sizes{display:flex;gap:24px;align-items:end;margin-top:32px}.sizes div{display:grid;gap:12px;font-size:12px;color:#4B5D5B}.sizes svg{display:block}</style><h1>interviewUS</h1><p>Đối thoại mở · Logo cho không gian luyện giải thích kỹ thuật</p><div class="board"><div class="sample">${svg}</div><div class="sample dark">${inverse}</div></div><div class="sizes">${samples.map(s=>`<div>${svg.replace('width="256" height="256"', `width="${s}" height="${s}"`)}<span>${s}px</span></div>`).join('')}</div>`);
    await page.screenshot({ path: path.join(output, 'logo-preview.png') });
    console.log('Exported 4 web icons and docs/brand/logo-preview.png');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
