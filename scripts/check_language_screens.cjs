/* Fixture browser checks for the four Language System screens and lesson reader.
 * PLAYWRIGHT_MODULE_PATH may point to an existing Playwright installation. */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawn, execFileSync } = require('node:child_process');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const root = path.resolve(__dirname, '..');
const out = path.resolve(root, '../outputs/language-screens');
const port = 23000 + Math.floor(Math.random() * 5000);
const base = `http://127.0.0.1:${port}`;
fs.mkdirSync(out, { recursive: true });
const server = spawn(path.join(root, '.venv/Scripts/python.exe'), ['-m', 'uvicorn', 'source.main:create_app', '--factory', '--host', '127.0.0.1', '--port', String(port)], {
  cwd: root, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'],
  env: { ...process.env, EVALUATION_PROVIDER: 'fixture', DATABASE_PATH: path.join(root, '.local', `language-screens-${Date.now()}.sqlite3`) },
});
let logs = '', browser, page;
const checks = [], errors = [], typography = [], httpErrors = [];
server.stdout.on('data', d => { logs = (logs + d).slice(-5000); });
server.stderr.on('data', d => { logs = (logs + d).slice(-5000); });
server.on('error', e => { logs += e.message; });
async function check(name, action) { await action(); checks.push(name); console.log(`PASS ${name}`); }
async function ready() {
  for (let n = 0; n < 240; n++) {
    if (server.exitCode !== null) throw Error(logs);
    try { if ((await fetch(base + '/health')).ok) return; } catch {}
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  throw Error(`Fixture server did not become ready on port ${port}. ${logs}`);
}
async function typeMetrics(selector, label) {
  const metric = await page.locator(selector).first().evaluate(el => {
    const s = getComputedStyle(el);
    return { font: s.fontFamily, size: s.fontSize, color: s.color, background: s.backgroundColor };
  });
  typography.push({ label, ...metric });
  assert.match(metric.font, /Be Vietnam Pro/);
  assert.ok(parseFloat(metric.size) >= 12, `${label} is too small: ${metric.size}`);
  return metric;
}
(async () => {
  try {
    await ready();
    const chrome = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
    browser = await chromium.launch({ headless: true, ...(fs.existsSync(chrome) ? { executablePath: chrome } : {}) });
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
    page = await context.newPage(); page.setDefaultTimeout(15000);
    page.on('pageerror', e => errors.push(e.message));
    page.on('response', r => { if (r.url().startsWith(base) && r.status() >= 400) httpErrors.push(`${r.status()} ${new URL(r.url()).pathname}`); });
    await check('Language question library is public, filters correctly and opens safe details', async () => {
      await page.goto(base + '/question-bank?lang=en');
      assert.equal(await page.locator('.qb-card').count(), 48);
      assert.equal(await page.locator('#app-sidebar').count(), 1);
      assert.equal(await page.locator('header.site-header').count(), 0);
      assert.equal(await page.locator('.qb-language-current').count(), 0);
      assert.equal(await page.locator('.qb-categories').evaluate(el => getComputedStyle(el).position), 'static');
      assert.equal(await page.locator('#qb-difficulty').isVisible(), false);
      await page.locator('[data-difficulty-pill="foundational"]').click();
      assert.equal(await page.locator('[data-difficulty-pill="foundational"]').getAttribute('aria-pressed'), 'true');
      assert.ok(await page.locator('.qb-card:visible').count() > 0);
      assert.equal(await page.locator('.qb-card:visible:not([data-difficulty="foundational"])').count(), 0);
      await page.reload();
      assert.equal(await page.locator('[data-difficulty-pill="foundational"]').getAttribute('aria-pressed'), 'true');
      await page.locator('[data-difficulty-pill="all"]').click();
      await page.locator('.qb-chip[data-category="programming_knowledge"]').click();
      assert.equal(await page.locator('.qb-card:visible:not([data-category="programming_knowledge"])').count(), 0);
      await page.locator('.qb-chip[data-category="all"]').click();
      await page.screenshot({ path: path.join(out, 'question-bank-filters-horizontal.png') });
      await page.locator('#qb-search-input').fill('mutable');
      assert.ok(await page.locator('.qb-card:visible').count() > 0);
      await page.locator('.qb-card:visible .js-qb-detail').first().click();
      await page.locator('#qb-modal[open]').waitFor();
      await page.locator('#qb-modal [role="tab"]').first().waitFor();
      await typeMetrics('#qb-modal-details', 'Question detail body');
      await page.keyboard.press('Escape');
      assert.equal(await page.locator('#qb-modal[open]').count(), 0);
      await page.screenshot({ path: path.join(out, 'question-bank-en.png') });
    });
    const password = 'Local-Fixture-Only-9753!';
    const registered = await context.request.post(base + '/auth/register', { headers: { Origin: base }, form: {
      display_name: 'Language Screens QA', email: 'language-screens@example.test', password, password_confirm: password, next: '/interview',
    } });
    assert.ok(registered.ok(), `Registration returned ${registered.status()}: ${(await registered.text()).slice(-1000)}\n${logs.slice(-2000)}`);
    await check('Authenticated desktop and mobile logos return to the Melbel homepage', async () => {
      for (const width of [1440, 390]) {
        await page.setViewportSize({width, height: 1000});
        await page.goto(base + '/dashboard');
        await page.locator(width > 900 ? '#app-sidebar .v2-brand-link' : '.v2-mobile-topbar .v2-brand-link').click();
        await page.waitForURL(base + '/');
        assert.equal(await page.locator('.v2-home-brand').count(), 1);
        assert.equal(await page.locator('.v2-public-header').count(), 1);
        await page.screenshot({path: path.join(out, `home-authenticated-${width}.png`)});
      }
      await page.setViewportSize({width: 1440, height: 1000});
    });
    await check('Sidebar language and theme controls align side-by-side and persist in VI/EN and light/dark', async () => {
      await page.goto(base + '/dashboard?lang=en');
      const controls = page.locator('#app-sidebar .v2-sidebar__controls');
      const buttons = controls.locator('button');
      assert.equal(await buttons.count(), 4);
      const sizes = await buttons.evaluateAll(nodes => nodes.map(el => {
        const box = el.getBoundingClientRect();
        return {width: box.width, height: box.height};
      }));
      for (const size of sizes) {
        assert.ok(size.height >= 32);
        assert.ok(Math.abs(size.height - sizes[0].height) < 1);
        assert.ok(Math.abs(size.width - sizes[0].width) < 1);
      }
      const themeBox = await controls.locator('.v2-theme-toggle').boundingBox();
      const langBox = await controls.locator('.v2-lang-toggle').boundingBox();
      assert.ok(Math.abs(themeBox.y - langBox.y) < 1);
      assert.ok(Math.abs(themeBox.width - langBox.width) < 1);
      assert.ok(Math.abs(themeBox.height - langBox.height) < 1);
      assert.ok(langBox.x >= themeBox.x + themeBox.width + 7);
      await controls.locator('[data-lang-mode="vi"]').click();
      await page.waitForFunction(() => document.documentElement.lang === 'vi');
      assert.equal(await controls.locator('[data-lang-mode="vi"]').getAttribute('aria-pressed'), 'true');
      assert.match(await controls.innerText(), /VI/);
      await controls.screenshot({path: path.join(out, 'sidebar-controls-light-vi.png')});
      await controls.locator('[data-theme-mode="dark"]').click();
      assert.equal(await page.evaluate(() => document.documentElement.dataset.theme), 'dark');
      assert.equal(await controls.locator('[data-theme-mode="dark"]').getAttribute('aria-pressed'), 'true');
      await page.reload();
      assert.equal(await page.evaluate(() => document.documentElement.dataset.theme), 'dark');
      assert.equal(await page.evaluate(() => document.documentElement.lang), 'vi');
      await controls.screenshot({path: path.join(out, 'sidebar-controls-dark-vi.png')});
      await controls.locator('[data-lang-mode="en"]').click();
      await page.waitForFunction(() => document.documentElement.lang === 'en');
      await controls.screenshot({path: path.join(out, 'sidebar-controls-dark-en.png')});
      await controls.locator('[data-theme-mode="light"]').click();
      await controls.locator('[data-theme-mode="dark"]').focus();
      await page.keyboard.press('Tab');
      assert.equal(await page.evaluate(() => document.activeElement.dataset.langMode), 'vi');
      assert.equal(await page.evaluate(() => document.activeElement.matches(':focus-visible')), true);
    });
    await check('Interview introduction and Melbel configuration use compact Melbel type and teal controls', async () => {
      await page.goto(base + '/interview?lang=en');
      assert.equal(await page.locator('.mock-slide-card').count(), 4);
      assert.equal(await page.locator('.intro-group-chip').count(), 4);
      assert.equal((await typeMetrics('#open-interview-setup', 'Interview primary button')).background, 'rgb(11, 78, 74)');
      await typeMetrics('#welcome-heading', 'Interview title');
      await page.screenshot({ path: path.join(out, 'interview-en.png') });
      await page.locator('#open-interview-setup').click();
      await page.waitForURL('**/setup*');
      await page.locator('[data-track-card="java_backend"]').click();
      await page.locator('[data-level-card="intern"]').click();
      await page.locator('[data-mode-card="per_question"]').click();
      assert.equal(await page.locator('#track-select').inputValue(), 'java_backend');
      assert.equal(await page.locator('#level-select').inputValue(), 'intern');
      assert.equal(await page.locator('#evaluation-timing-input').inputValue(), 'per_question');
      assert.match(await page.locator('#summary-count-text').innerText(), /6/);
      await page.screenshot({ path: path.join(out, 'setup-en.png') });
    });
    await check('Workspace retains its original writing tools and autosaves without Add argument', async () => {
      await page.locator('#start-session-btn').click();
      await page.waitForURL(/\/sessions\/[^/]+$/);
      assert.equal(await page.locator('#insert-argument-btn').count(), 0);
      assert.equal(await page.locator('#editor-toolbar button').count(), 2);
      const answer = page.locator('#answer-text');
      const saved = page.waitForResponse(r => r.url().endsWith('/draft') && r.request().method() === 'PUT' && r.ok());
      await answer.fill('Existing answer kept after removing the extra tool.');
      await saved;
      await page.reload();
      assert.equal(await answer.inputValue(), 'Existing answer kept after removing the extra tool.');
      await page.screenshot({path: path.join(out, 'workspace-original-toolbar.png')});
    });
    await check('Melbel roadmap layout, Language lesson cards and complete reader are interactive', async () => {
      await page.goto(base + '/learning-path?language=java&lang=en');
      await page.locator('#learning-content:not([hidden])').waitFor();
      await page.locator('.lesson-trigger').first().waitFor();
      assert.equal(await page.locator('#phase-list .v2-stage-tab').count(), 5);
      assert.equal(await page.locator('.v2-roadmap-page .v2-lp-body-grid').count(), 1);
      assert.equal(await page.locator('.v2-roadmap-page .v2-lp-rail').count(), 1);
      assert.ok(await page.locator('.v2-path-step .lesson-card').count() > 0);
      assert.equal(await page.locator('.phase-sidebar').count(), 0);
      assert.equal(await page.locator('#phase-list').evaluate(el => getComputedStyle(el).display), 'flex');
      await page.screenshot({ path: path.join(out, 'roadmap-melbel-en.png') });
      await page.locator('#path-canvas-section').scrollIntoViewIfNeeded();
      await page.screenshot({ path: path.join(out, 'roadmap-language-cards.png') });
      await page.locator('.learning-lesson:visible .lesson-trigger').first().click();
      await page.locator('#lesson-dialog[open]').waitFor();
      assert.ok(await page.locator('#lesson-body .unit-card').count() > 0);
      assert.ok(await page.locator('#lesson-body .learning-practice').count() >= 2);
      assert.equal(await page.locator('#lesson-body .lesson-course-details').count(), 1);
      assert.equal(await page.locator('#lesson-body .v2-reader-block').count(), 0);
      const readFont = await typeMetrics('#lesson-body .unit-card__title', 'Lesson unit title');
      await typeMetrics('#lesson-body .practice-card-copy p', 'Lesson practice text');
      const sourceButton = await typeMetrics('#lesson-body .stitch-source-cta', 'Lesson source button');
      assert.ok(parseFloat(readFont.size) >= parseFloat(sourceButton.size));
      const mark = page.locator('#lesson-body [data-check-id]').first();
      await mark.click();
      assert.equal(await mark.getAttribute('aria-pressed'), 'true');
      await page.waitForFunction(() => getComputedStyle(document.querySelector('#lesson-body [data-check-id]')).backgroundColor === 'rgb(11, 78, 74)');
      await page.screenshot({ path: path.join(out, 'lesson-en-desktop.png') });
      await page.locator('#app-sidebar [data-lang-mode="vi"]').evaluate(el => el.click());
      await page.waitForFunction(() => document.documentElement.lang === 'vi');
      assert.equal(await page.locator('#lesson-body [data-check-id]').first().getAttribute('aria-pressed'), 'true');
      await page.keyboard.press('Escape');
      await page.locator('#phase-list .v2-stage-tab').nth(1).click();
      await page.locator('#phase-list .v2-stage-tab').nth(1).press('ArrowLeft');
      assert.match(await page.locator('#phase-list .v2-stage-tab').first().getAttribute('class'), /is-active/);
      await page.locator('#open-today-schedule').click();
      await page.locator('#today-schedule-dialog[open]').waitFor();
      assert.ok(await page.locator('#today-panel-tasks button').count() > 0);
      await page.keyboard.press('Escape');
      await page.locator('#open-learning-settings').click();
      await page.locator('#learning-confirm').check();
      await page.locator('#create-plan').click();
      await page.waitForFunction(() => document.querySelector('#plan-config-tag-text')?.textContent === 'Đã thiết lập');
      await page.locator('#learning-settings').waitFor({ state: 'hidden' });
      await page.screenshot({ path: path.join(out, 'roadmap-vi.png') });
      await page.reload();
      await page.locator('#learning-content:not([hidden])').waitFor();
      await page.locator('.learning-lesson:visible .lesson-trigger').first().click();
      assert.equal(await page.locator('#lesson-body [data-check-id]').first().getAttribute('aria-pressed'), 'true');
      await page.keyboard.press('Escape');
    });
    await check('Melbel typography with light/dark teal survives desktop/mobile and lesson dialogs', async () => {
      for (const [name, route] of [['bank','/question-bank'], ['interview','/interview'], ['setup','/setup'], ['roadmap','/learning-path?language=java']]) {
        await page.goto(base + route);
        if (name === 'roadmap') await page.locator('#learning-content:not([hidden])').waitFor();
        const body = await typeMetrics('body', `${name} body`);
        assert.equal(body.size, '16px');
        for (const width of [1440, 1024, 768, 390, 320]) {
          await page.setViewportSize({ width, height: width < 768 ? 844 : 1000 });
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `${name}: overflow at ${width}`);
        }
        await page.locator('.v2-mobile-topbar [data-theme-toggle]').click();
        assert.equal(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), 'rgb(5, 6, 7)');
        await page.setViewportSize({ width: 390, height: 844 });
        if (name === 'roadmap') {
          await page.locator('.learning-lesson:visible .lesson-trigger').first().click();
          await page.locator('#lesson-dialog[open]').waitFor();
          const box = await page.locator('#lesson-dialog').boundingBox();
          assert.ok(box.x >= 0 && box.x + box.width <= 391);
          await page.screenshot({ path: path.join(out, 'lesson-dark-mobile.png') });
          await page.keyboard.press('Escape');
        }
        await page.screenshot({ path: path.join(out, `${name}-dark-mobile.png`) });
        await page.locator('.v2-mobile-topbar [data-theme-toggle]').click();
        await page.setViewportSize({ width: 1440, height: 1000 });
      }
    });
    await check('All app pages retain Melbel layouts and share Language backgrounds/teal and Melbel typography', async () => {
      for (const route of ['/dashboard', '/jd', '/replays', '/auth/account', '/history', '/notifications', '/profile']) {
        await page.goto(base + route);
        assert.equal(await page.locator('#app-sidebar').count(), 1);
        assert.equal(await page.locator('header.site-header').count(), 0);
        const body = await typeMetrics('body', `${route} global body`);
        assert.equal(body.size, '16px');
        assert.equal((await typeMetrics('#app-sidebar .v2-nav-link', `${route} Melbel sidebar`)).size, '13px');
        assert.equal(await page.locator('#app-sidebar').evaluate(el => getComputedStyle(el).width), '248px');
        assert.equal(body.background, 'rgb(240, 242, 241)');
        assert.equal(await page.locator('link[href*="global_ui.css"]').count(), 1);
        await page.screenshot({ path: path.join(out, `${route.slice(1).replaceAll('/', '-')}-global.png`) });
        await page.setViewportSize({ width: 390, height: 844 });
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `${route} mobile overflow`);
        const toggle = page.locator('.v2-mobile-topbar [data-theme-toggle]');
        await toggle.click();
        assert.equal(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), 'rgb(5, 6, 7)');
        await page.screenshot({ path: path.join(out, `${route.slice(1).replaceAll('/', '-')}-dark-mobile.png`) });
        await toggle.click();
        await page.setViewportSize({ width: 1440, height: 1000 });
      }
    });
    await check('Anonymous homepage, login and registration use Melbel type with the same background and teal', async () => {
      const authenticatedPage = page;
      page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
      page.on('pageerror', e => errors.push(e.message));
      try {
        for (const route of ['/', '/auth/login', '/auth/register']) {
          await page.goto(base + route);
          const body = await typeMetrics('body', `anonymous ${route}`);
          assert.equal(body.size, '16px');
          assert.equal(body.background, 'rgb(240, 242, 241)');
          await page.screenshot({ path: path.join(out, `${route === '/' ? 'home' : route.slice(1).replaceAll('/', '-')}-public.png`) });
          await page.setViewportSize({ width: 390, height: 844 });
          assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `Anonymous ${route} overflow`);
          await page.setViewportSize({ width: 1440, height: 1000 });
        }
      } finally { await page.close(); page = authenticatedPage; }
    });
    assert.deepEqual(errors, []); assert.deepEqual(httpErrors, []);
    console.log(`PASS ${checks.length} browser groups; no JS or local HTTP failures`);
  } catch (error) {
    errors.push(error.stack || String(error)); console.error(error.stack || error); process.exitCode = 1;
    if (page) await page.screenshot({ path: path.join(out, 'failure.png') }).catch(() => {});
  } finally {
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify({ checks, errors, httpErrors, typography, provider: 'fixture' }, null, 2));
    if (browser) await browser.close();
    if (server.exitCode === null) {
      if (process.platform === 'win32') {
        try { execFileSync('taskkill', ['/PID', String(server.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' }); }
        catch { server.kill(); }
      } else server.kill();
    }
  }
})();
