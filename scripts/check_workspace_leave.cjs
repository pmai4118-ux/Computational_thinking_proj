// Validate leave/stay behavior against an isolated fixture database.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const base = process.env.LEAVE_PREVIEW_URL || 'http://127.0.0.1:8016';
const out = path.resolve(__dirname, '../../outputs/workspace-leave');

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH });
  const errors = [], layouts = [], saves = [];
  let passed = false;
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
    assert.equal((await (await context.request.get(base + '/health')).json()).provider, 'fixture');
    const password = 'Local-Leave!Example-74921';
    await context.request.post(base + '/auth/register', { headers: { Origin: base }, form: { display_name: 'Kiểm tra quay lại', email: `leave-${Date.now()}@example.test`, password, password_confirm: password } });
    const created = await context.request.post(base + '/api/sessions', { data: { evaluation_timing: 'after_session' } });
    assert.equal(created.status(), 201);
    const session = await created.json(), url = `${base}/sessions/${session.session_id}`;
    const page = await context.newPage();
    page.on('pageerror', e => errors.push(e.message));
    page.on('request', r => { if (r.method() === 'PUT' && r.url().endsWith('/draft')) saves.push(r.postData()); });
    await page.goto(url);
    const field = page.locator('.argument-box__textarea').first();
    await field.fill('Nội dung được giữ khi tiếp tục làm bài.');
    await page.locator('#workspace-back').click();
    await page.locator('#workspace-leave-dialog').waitFor({ state: 'visible' });
    assert.equal(await page.evaluate(() => document.activeElement.id), 'workspace-leave-stay');
    await page.waitForTimeout(750);
    assert.equal(saves.length, 0, 'Confirmation must pause pending autosave');
    await page.locator('#workspace-leave-dialog').screenshot({ path: path.join(out, 'confirm-light.png') });
    await Promise.all([page.waitForResponse(r => r.request().method() === 'PUT' && r.url().endsWith('/draft') && r.status() === 200), page.keyboard.press('Escape')]);
    await page.locator('#workspace-leave-dialog').waitFor({ state: 'hidden' });
    assert.equal(await field.inputValue(), 'Nội dung được giữ khi tiếp tục làm bài.');
    assert.equal(await page.evaluate(() => document.activeElement.id), 'workspace-back');
    assert.equal(saves.length, 1, 'Staying resumes autosave');
    await field.fill('Thay đổi này không được lưu thêm khi rời phiên.');
    await page.locator('#workspace-back').click();
    await Promise.all([page.waitForURL('**/interview'), page.locator('#workspace-leave-confirm').click()]);
    await page.waitForTimeout(750);
    assert.equal(saves.length, 1, 'Confirmed leave must not save the newer changes');
    await page.goto(url);
    assert((await field.inputValue()).includes('Nội dung được giữ khi tiếp tục làm bài.'), 'Previously autosaved draft must survive');
    assert(!(await field.inputValue()).includes('Thay đổi này không được lưu thêm'), 'Discarded changes must not be restored from the browser cache');
    const restored = await (await context.request.get(base + '/api/sessions/' + session.session_id)).json();
    assert.equal(restored.current_draft, JSON.parse(saves[0]).text, 'The saved server draft must be unchanged');
    await page.locator('#workspace-back').click();
    await page.locator('#workspace-leave-stay').click();
    await page.locator('#workspace-leave-dialog').waitFor({ state: 'hidden' });
    assert.equal(page.url(), url);
    await page.locator('[data-theme-mode="dark"]').first().click();
    await page.locator('#workspace-back').click();
    await page.locator('#workspace-leave-dialog').screenshot({ path: path.join(out, 'confirm-dark.png') });
    for (const width of [320, 390, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      const metrics = await page.locator('#workspace-leave-dialog').evaluate(el => ({ width: innerWidth, left: el.getBoundingClientRect().left, right: el.getBoundingClientRect().right, scroll: el.scrollWidth, client: el.clientWidth }));
      assert(metrics.left >= 0 && metrics.right <= width && metrics.scroll <= metrics.client + 1, JSON.stringify(metrics));
      layouts.push(metrics);
      if (width === 390) await page.screenshot({ path: path.join(out, 'confirm-mobile.png') });
    }
    await page.locator('#workspace-leave-close').click();
    await page.locator('#workspace-leave-dialog').waitFor({ state: 'hidden' });
    assert.equal(page.url(), url);
    assert.deepEqual(errors, []);
    passed = true;
  } finally {
    const report = { passed, saves: saves.length, layouts, errors };
    fs.writeFileSync(path.join(out, 'checks.json'), JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report));
    await browser.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
