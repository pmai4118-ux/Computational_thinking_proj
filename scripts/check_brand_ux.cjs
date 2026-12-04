// Browser acceptance on an isolated fixture database, never a live learner account.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const base = process.env.BRAND_PREVIEW_URL || 'http://127.0.0.1:8016';
const output = path.resolve(__dirname, '../../outputs/brand-ux');

(async () => {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH });
  const errors = [], checks = [], failures = [];
  let passed = false;
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(error.message));
  page.on('response', response => { if (response.url().startsWith(base) && response.status() >= 500) errors.push(`${response.status()} ${response.url()}`); });
  try {
    const health = await (await context.request.get(`${base}/health`)).json();
    assert.equal(health.provider, 'fixture', 'Use an isolated fixture server for this check');
    for (const asset of ['/static/img/favicon.svg', '/static/img/favicon-32.png', '/static/img/apple-touch-icon.png', '/static/img/icon-192.png', '/static/img/icon-512.png', '/static/site.webmanifest']) {
      assert.equal((await context.request.get(base + asset)).status(), 200, asset);
    }
    await page.goto(base);
    await page.keyboard.press('Tab');
    assert.equal(await page.evaluate(() => document.activeElement.className), 'skip-link');
    await page.keyboard.press('Enter');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'main-content');
    await page.evaluate(() => document.activeElement.blur());
    assert.equal(await page.locator('h1').count(), 1);
    assert.equal(await page.locator('link[rel="icon"][type="image/svg+xml"]').count(), 1);
    assert(!/viết mã|Big Tech/.test(await page.locator('main').innerText()));
    await page.screenshot({ path: path.join(output, 'home-light.png'), fullPage: true });
    await page.evaluate(() => localStorage.setItem('interviewus.theme', 'dark'));
    await page.reload();
    assert(await page.locator('.site-brand__mark .brand-symbol__dark').isVisible());
    await page.screenshot({ path: path.join(output, 'home-dark.png'), fullPage: true });
    await page.evaluate(() => localStorage.setItem('interviewus.theme', 'light'));
    for (const width of [320, 390, 768, 1440]) {
      await page.setViewportSize({ width, height: 1000 });
      for (const route of ['/', '/auth/login', '/auth/register', '/question-bank']) {
        const response = await page.goto(base + route);
        assert.equal(response.status(), 200, route);
        await page.evaluate(() => document.fonts.ready);
        const metrics = await page.evaluate(() => ({ width: innerWidth, scroll: document.documentElement.scrollWidth,
          images: [...document.images].filter(i => i.getBoundingClientRect().width > 0 && !i.naturalWidth).map(i => i.src),
          motion: getComputedStyle(document.querySelector('#main-content')).animationName,
          footerLogo: document.querySelector('.site-footer__brand-icon')?.getBoundingClientRect().width,
        }));
        checks.push({ route, ...metrics });
        if (metrics.scroll > width + 1) failures.push(`Overflow ${route} at ${width}: ${metrics.scroll}`);
        assert.deepEqual(metrics.images, [], `Broken images on ${route}`);
        assert.equal(metrics.motion, 'none', 'Reduced motion must suppress entrance');
        if (metrics.footerLogo !== undefined) assert.equal(metrics.footerLogo, 24, 'Footer logo must remain 24px');
        if (width === 390 && route === '/') await page.screenshot({ path: path.join(output, 'home-mobile.png'), fullPage: true });
        if (width === 1440 && route === '/auth/login') await page.screenshot({ path: path.join(output, 'login.png'), fullPage: true });
      }
    }
    await page.goto(base + '/auth/register');
    const email = `brand-qa-${Date.now()}@example.test`;
    await page.locator('#auth-name').fill('Kiểm tra giao diện');
    await page.locator('#auth-email').fill(email);
    await page.locator('#auth-password').fill('LocalUX!73920-Example');
    await page.locator('#auth-password-confirm').fill('LocalUX!73920-Example');
    await Promise.all([page.waitForURL('**/auth/account'), page.locator('.auth-submit').click()]);
    assert.equal((await (await context.request.get(base + '/auth/me')).json()).authenticated, true);
    for (const width of [390, 1440]) {
      await page.setViewportSize({ width, height: 1000 });
      for (const route of ['/', '/setup', '/interview', '/dashboard', '/learning-path', '/profile', '/history', '/notifications', '/jd', '/replays', '/auth/account']) {
        const response = await page.goto(base + route, { waitUntil: 'networkidle' });
        assert.equal(response.status(), 200, `Signed-in ${route}`);
        const metrics = await page.evaluate(() => ({ width: innerWidth, scroll: document.documentElement.scrollWidth }));
        checks.push({ signedIn: true, route, ...metrics });
        if (metrics.scroll > width + 1) failures.push(`Overflow signed-in ${route} at ${width}: ${metrics.scroll}`);
        if (route === '/dashboard') {
          const header = await page.locator('.dash-hero').evaluate(el => ({ padding: parseFloat(getComputedStyle(el).paddingLeft), height: el.getBoundingClientRect().height }));
          assert(header.padding >= 20, 'Dashboard header must retain inner spacing');
          if (width === 1440) assert(header.height < 220, 'Dashboard header must stay compact');
        }
        if (width === 1440 && ['/dashboard', '/learning-path'].includes(route)) await page.screenshot({ path: path.join(output, `${route.slice(1)}.png`), fullPage: true });
      }
    }
    await page.goto(base + '/');
    await page.locator('[data-theme-mode="dark"]').first().click();
    assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
    await page.reload();
    assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
    await page.locator('.site-footer').screenshot({ path: path.join(output, 'footer-dark.png') });
    await page.goto(base + '/dashboard');
    await page.locator('.dash-hero').screenshot({ path: path.join(output, 'dashboard-header-dark.png') });
    await page.locator('.account-menu > summary').click();
    await page.locator('#open-app-settings').click();
    await page.locator('#app-settings-dialog').waitFor({ state: 'visible' });
    await page.keyboard.press('Escape');
    await page.locator('#app-settings-dialog').waitFor({ state: 'hidden' });
    await page.emulateMedia({ reducedMotion: 'no-preference' });
    await page.goto(base);
    await page.waitForFunction(() => !document.querySelector('#main-content').classList.contains('ux-enter'));
    assert.equal(await page.locator('main a[href="#"]').count(), 0);
    assert.deepEqual(errors, []);
    assert.deepEqual(failures, []);
    passed = true;
  } finally {
    const result = { passed, checks, errors, failures };
    fs.writeFileSync(path.join(output, 'checks.json'), JSON.stringify(result, null, 2));
    console.log(JSON.stringify(result));
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
