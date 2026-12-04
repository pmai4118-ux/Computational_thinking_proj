// Acceptance for the library and the relocated session status; fixture server only.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const base = process.env.LIBRARY_PREVIEW_URL || 'http://127.0.0.1:8016';
const output = path.resolve(__dirname, '../../outputs/question-library');

(async () => {
  fs.mkdirSync(output, { recursive: true });
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH });
  const errors = [], layouts = [];
  let passed = false;
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1050 }, reducedMotion: 'reduce' });
    assert.equal((await (await context.request.get(base + '/health')).json()).provider, 'fixture');
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(base + '/question-bank');
    await page.evaluate(() => document.fonts.ready);
    const total = await page.locator('.qb-card').count();
    assert(total > 0);
    assert.equal(await page.locator('.js-qb-practice').count(), 0, 'Public users cannot launch practice');
    await page.screenshot({ path: path.join(output, 'library-light.png'), fullPage: true });
    await page.locator('#qb-search-input').fill('closure');
    assert.equal(await page.locator('.qb-card:visible').count(), 1);
    await page.reload();
    assert.equal(await page.locator('#qb-search-input').inputValue(), 'closure');
    assert.equal(await page.locator('.qb-card:visible').count(), 1);
    await page.locator('#qb-search-input').fill('');
    await page.locator('[data-category="technical_case"].qb-chip').click();
    assert.equal(await page.locator('.qb-card:visible:not([data-category="technical_case"])').count(), 0);
    assert((await page.locator('#qb-results-heading').innerText()).includes('Tình huống'));
    await page.locator('#qb-difficulty').selectOption('advanced');
    assert(await page.locator('#qb-empty').isVisible());
    await page.reload();
    assert.equal(await page.locator('#qb-difficulty').inputValue(), 'advanced');
    assert.equal(await page.locator('.qb-chip[aria-pressed="true"]').getAttribute('data-category'), 'technical_case');
    await page.locator('#qb-reset-filters').click();
    assert.equal(await page.locator('.qb-card:visible').count(), total);
    assert.equal(await page.locator('#qb-difficulty').inputValue(), 'all');
    await page.locator('.qb-chip').first().focus();
    await page.keyboard.press('ArrowDown');
    assert.equal(await page.locator('.qb-chip[aria-pressed="true"]').getAttribute('data-category'), 'programming_knowledge');
    await page.locator('.qb-chip').first().click();
    await page.route('**/api/questions/*/preview', route => route.abort());
    await page.locator('.js-qb-detail').first().click();
    await page.getByRole('button', { name: 'Thử tải lại', exact: true }).waitFor();
    await page.unroute('**/api/questions/*/preview');
    await page.getByRole('button', { name: 'Thử tải lại', exact: true }).click();
    await page.locator('.qb-question-prompt').waitFor();
    await page.getByRole('tab', { name: 'Thông tin & nguồn' }).click();
    assert(await page.locator('.qb-source-sheet').isVisible());
    await page.keyboard.press('Escape');
    await page.locator('#qb-modal').waitFor({ state: 'hidden' });
    assert.equal(await page.evaluate(() => document.activeElement.classList.contains('js-qb-detail')), true);
    for (const width of [320, 390, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 1000 });
      const m = await page.evaluate(() => ({ width: innerWidth, scroll: document.documentElement.scrollWidth }));
      assert(m.scroll <= width + 1, JSON.stringify(m));
      layouts.push({ public: true, ...m });
      if (width === 390) await page.screenshot({ path: path.join(output, 'library-mobile.png'), fullPage: true });
    }
    await page.evaluate(() => localStorage.setItem('interviewus.theme', 'dark'));
    await page.reload();
    await page.screenshot({ path: path.join(output, 'library-dark.png'), fullPage: true });
    const password = 'Library-UI!Example-74921';
    const registration = await context.request.post(base + '/auth/register', { headers: { Origin: base }, form: { display_name: 'Kiểm tra thư viện', email: `library-${Date.now()}@example.test`, password, password_confirm: password, next: '/question-bank' } });
    assert.equal(registration.status(), 200);
    assert.equal((await (await context.request.get(base + '/auth/me')).json()).authenticated, true);
    await page.evaluate(() => localStorage.setItem('interviewus.theme', 'light'));
    await page.goto(base + '/question-bank');
    assert.equal(await page.locator('.js-qb-practice').count(), total);
    await page.locator('.js-qb-detail').first().click();
    await page.locator('#qb-rubric').waitFor();
    assert(await page.locator('#qb-modal-practice-btn').isVisible());
    await page.keyboard.press('Escape');
    await page.locator('#qb-modal').waitFor({ state: 'hidden' });
    await page.screenshot({ path: path.join(output, 'library-signed-in.png'), fullPage: true });
    const created = await context.request.post(base + '/api/sessions', { data: { evaluation_timing: 'after_session' } });
    assert.equal(created.status(), 201);
    const session = await created.json();
    await page.goto(base + '/sessions/' + session.session_id);
    await page.locator('[data-workspace]').waitFor();
    assert.equal(await page.locator('.workspace-topline').count(), 0, 'No large header above answer workspace');
    assert.equal(await page.locator('.workspace-question .workspace-question__session').count(), 1);
    assert.equal(await page.locator('#question-progress-label').innerText(), 'Câu 1 / 4');
    const placement = await page.evaluate(() => ({ status: document.querySelector('.workspace-question__session').getBoundingClientRect().bottom, question: document.querySelector('#question-heading').getBoundingClientRect().top }));
    assert(placement.status <= placement.question);
    await page.screenshot({ path: path.join(output, 'workspace-desktop.png'), fullPage: true });
    for (const width of [320, 390, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 1000 });
      const m = await page.evaluate(() => ({ width: innerWidth, scroll: document.documentElement.scrollWidth }));
      assert(m.scroll <= width + 1, JSON.stringify(m));
      layouts.push({ workspace: true, ...m });
      if (width === 390) await page.screenshot({ path: path.join(output, 'workspace-mobile.png'), fullPage: true });
    }
    await page.goto(base + '/');
    assert((await page.locator('h1').innerText()).includes('Luyện từng câu'), 'Homepage must retain its original UI');
    assert.deepEqual(errors, []);
    passed = true;
  } finally {
    fs.writeFileSync(path.join(output, 'checks.json'), JSON.stringify({ passed, layouts, errors }, null, 2));
    console.log(JSON.stringify({ passed, layouts, errors }));
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
