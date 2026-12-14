// Isolated fixture server + synthetic accounts. No live AI or user database.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const net = require('node:net');
const { spawn } = require('node:child_process');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE_PATH || 'playwright');
const root = path.resolve(__dirname, '..');
const out = path.join(root, '.local', 'interview-sidebar-ux');
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const checks = [], errors = [];
let server, browser, serverLog = '';

async function port() {
  const listener = net.createServer();
  await new Promise(resolve => listener.listen(0, '127.0.0.1', resolve));
  const number = listener.address().port;
  await new Promise(resolve => listener.close(resolve));
  return number;
}

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const database = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'interview-ux-')), 'fixture.sqlite3');
  const number = await port();
  const base = `http://127.0.0.1:${number}`;
  server = spawn(process.env.PYTHON_PATH || path.join(root, '.venv', 'Scripts', 'python.exe'), [
    '-m', 'uvicorn', 'source.main:create_app', '--factory', '--host', '127.0.0.1', '--port', String(number),
  ], { cwd: root, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'], env: {
    ...process.env, EVALUATION_PROVIDER: 'fixture', DATABASE_PATH: database,
    AUTH_REQUIRE_EMAIL_OTP: 'false',
  } });
  server.stdout.on('data', data => { serverLog += data.toString(); });
  server.stderr.on('data', data => { serverLog += data.toString(); });
  server.on('error', error => { serverLog += error.message; });
  const deadline = Date.now() + 45000;
  while (true) {
    try { if ((await fetch(base + '/health')).ok) break; } catch (_) { /* starting */ }
    if (Date.now() > deadline || server.exitCode !== null) throw Error('Fixture server failed: ' + serverLog.slice(-2000));
    await sleep(150);
  }
  browser = await chromium.launch({ headless: true, ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : { channel: 'chrome' }) });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, reducedMotion: 'reduce' });
  async function register(ctx, suffix) {
    const password = 'Synthetic-UX!Only-96472';
    await ctx.request.post(base + '/auth/register', { headers: { Origin: base }, form: {
      email: `ux-${Date.now()}-${suffix}@example.test`, display_name: 'UX Test Learner', password, password_confirm: password,
    } });
    assert.equal((await (await ctx.request.get(base + '/auth/me')).json()).authenticated, true);
  }
  await register(context, 'owner');
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(error.message));
  async function create() {
    const response = await context.request.post(base + '/api/sessions', { data: { evaluation_timing: 'after_session' } });
    assert.equal(response.status(), 201);
    return response.json();
  }
  let session = await create();
  const savedId = session.session_id;
  await page.goto(`${base}/sessions/${savedId}`);
  await page.locator('#answer-prose').fill('Saved answer draft for this browser check.');
  await page.locator('#workspace-back').click();
  await page.locator('#workspace-leave-dialog').waitFor();
  await page.locator('#workspace-leave-dialog').screenshot({ path: path.join(out, 'exit-dialog.png'), animations: 'disabled' });
  await Promise.all([page.waitForURL('**/interview'), page.locator('#workspace-leave-confirm').click()]);
  assert.match((await (await context.request.get(`${base}/api/sessions/${savedId}`)).json()).current_draft, /Saved answer draft/);
  await page.goto(`${base}/sessions/${savedId}`);
  assert.match(await page.locator('#answer-text').inputValue(), /Saved answer draft/);
  await page.locator('#workspace-back').click();
  await Promise.all([page.waitForURL('**/interview'), page.locator('#workspace-leave-discard').click()]);
  assert.equal((await context.request.get(`${base}/api/sessions/${savedId}`)).status(), 404);
  assert.equal(await page.locator(`[data-resume-session="${savedId}"]`).count(), 0);
  await page.locator('#open-interview-setup').click();
  await page.locator('#start-session-btn').click();
  await page.waitForURL(/\/sessions\/[^/]+$/);
  const restartedId = page.url().split('/').at(-1);
  assert.notEqual(restartedId, savedId);
  const fresh = await (await context.request.get(`${base}/api/sessions/${restartedId}`)).json();
  assert.equal(fresh.progress.current_index, 0);
  assert.equal(fresh.progress.answered_count, 0);
  assert.equal(await page.locator('#answer-text').inputValue(), '');
  checks.push('Save exit resumes; discard abandons the old session; starting again creates a different ID at question one');

  await page.locator('#answer-prose').fill('Retain my answer on failure');
  await page.route('**/api/sessions/*/draft', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Synthetic save failure' }) }));
  await page.locator('#workspace-back').click();
  await page.locator('#workspace-leave-confirm').click();
  await page.locator('#workspace-error').waitFor();
  assert(page.url().endsWith(`/sessions/${restartedId}`));
  assert.equal(await page.locator('#answer-text').inputValue(), 'Retain my answer on failure');
  await page.unroute('**/api/sessions/*/draft');
  checks.push('Save failure keeps editor and answer');

  // Submit two attempts for one question; completion must include both languages.
  const questions = (await (await context.request.get(base + '/api/questions')).json()).questions;
  const q = questions.find(item => item.id === 'prog.c02.closure_late_binding.v1');
  let practiceId;
  for (let i = 0; i < 2; i++) {
    const p = await (await context.request.post(`${base}/api/questions/${encodeURIComponent(q.id)}/practice`)).json();
    practiceId = p.session_id;
    const snap = await (await context.request.get(`${base}/api/sessions/${practiceId}`)).json();
    const submitted = await context.request.post(`${base}/api/sessions/${practiceId}/answers`, { data: {
      question_id: snap.current_question.id, question_version: snap.current_question.version,
      text: `**Important evidence ${i + 1}**\n\nA separate answer for this question.`, client_submission_id: `browser-${i}`,
    } });
    assert.equal(submitted.status(), 201);
    assert.equal((await context.request.post(`${base}/api/sessions/${practiceId}/next`, { data: { from_question_index: 0 } })).status(), 200);
  }
  await page.goto(base + '/question-bank');
  await page.locator('[data-completion="done"]').click();
  assert(await page.locator('.qb-card:visible').count() > 0);
  assert.equal(await page.locator('.qb-card:visible:not([data-practiced="true"])').count(), 0);
  await page.locator('#qb-search-input').fill('unmatched-synthetic-search');
  await page.locator('#qb-empty').waitFor();
  await page.locator('#qb-reset-filters').click();
  await page.locator('[data-completion="not_done"]').click();
  assert.equal(await page.locator('.qb-card:visible[data-practiced="true"]').count(), 0);
  await page.reload();
  assert.equal(await page.locator('[data-completion="not_done"]').getAttribute('aria-pressed'), 'true');
  await page.locator('[data-completion="done"]').click();
  await page.locator('#qb-difficulty-trigger').click();
  await page.locator(`.qb-difficulty-checkbox[value="${q.difficulty}"]`).check();
  assert.equal(await page.locator(`.qb-card:visible:not([data-difficulty="${q.difficulty}"])`).count(), 0);
  await page.locator('#qb-difficulty-trigger').click();
  const boxes = await page.evaluate(() => [document.querySelector('#qb-difficulty-trigger'), document.querySelector('.qb-completion-filter')].map(el => ({ top: el.getBoundingClientRect().top, bottom: el.getBoundingClientRect().bottom, left: el.getBoundingClientRect().left })));
  assert(Math.abs(boxes[0].top - boxes[1].top) < 8 && boxes[1].left > boxes[0].left);
  await page.locator(`.qb-card[data-id="${q.id}"] .js-qb-detail`).click();
  await page.getByRole('tab', { name: 'Lịch sử trả lời' }).click();
  await page.locator('.qb-attempt').first().waitFor();
  assert.equal(await page.locator('.qb-attempt').count(), 2);
  assert.match(await page.locator('.qb-attempt').first().innerText(), /Important evidence 2/);
  assert(await page.locator('.qb-attempt strong').first().isVisible());
  const resultHref = await page.locator('.qb-attempt a').first().getAttribute('href');
  assert.match(resultHref, /\/answers\/.+\/result\?revision=1$/);
  await page.locator('#qb-modal').screenshot({ path: path.join(out, 'answer-history.png'), animations: 'disabled' });
  await page.locator('.qb-attempt a').first().click();
  await page.waitForURL(/\/answers\/.+\/result\?revision=1$/);
  assert.match(await page.locator('body').innerText(), /Important evidence 2/);
  const reviewHref = resultHref.replace(/\/answers\/([^/]+)\/result\?revision=(\d+)$/, '/review?answer_id=$1&revision=$2');
  for (const [kind, href] of [['result', resultHref], ['review', reviewHref]]) {
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({ width, height: 1000 });
      await page.goto(base + href);
      if (kind === 'review') await page.locator('#review-content').waitFor();
      const disclosure = page.locator('.v2-prompt-inline-disclosure');
      if (!(await disclosure.evaluate(el => el.open))) await disclosure.locator('summary').click();
      const layout = await page.evaluate(() => {
        const header = document.querySelector('.v2-evidence-header').getBoundingClientRect();
        const details = document.querySelector('.v2-prompt-inline-disclosure').getBoundingClientRect();
        const body = document.querySelector('.v2-prompt-inline-disclosure__body');
        const prose = body.querySelector('.review-question-prompt').getBoundingClientRect();
        const code = body.querySelector('[data-review-code-frame]').getBoundingClientRect();
        const constraints = body.querySelector('[data-review-constraints]').getBoundingClientRect();
        const grid = body.querySelector('.v2-review-reference-grid');
        const gap = parseFloat(getComputedStyle(grid).columnGap);
        const style = getComputedStyle(body);
        const inner = body.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
        return { header: header.width, details: details.width, inner, prose: prose.width, code: code.width, constraints: constraints.width, gap, codeBottom: code.bottom, constraintsTop: constraints.top, overflow: document.documentElement.scrollWidth > innerWidth + 1 };
      });
      assert(Math.abs(layout.header - layout.details) <= 1, JSON.stringify({ kind, width, layout }));
      assert(Math.abs(layout.inner - layout.prose) <= 1, JSON.stringify({ kind, width, layout }));
      if (width >= 900) {
        assert(Math.abs((layout.inner - layout.gap) * .6 - layout.code) <= 1, JSON.stringify({ kind, width, layout }));
        assert(Math.abs((layout.inner - layout.gap) * .4 - layout.constraints) <= 1, JSON.stringify({ kind, width, layout }));
      } else {
        assert(Math.abs(layout.inner - layout.code) <= 1 && Math.abs(layout.inner - layout.constraints) <= 1, JSON.stringify({ kind, width, layout }));
        assert(layout.constraintsTop >= layout.codeBottom, JSON.stringify({ kind, width, layout }));
      }
      assert.equal(await disclosure.locator('.code-block code').textContent(), q.code || (await (await context.request.get(`${base}/api/questions/${encodeURIComponent(q.id)}`)).json()).code);
      assert(await disclosure.locator('.workspace-code-line__number').count() > 0);
      assert(await disclosure.locator('.workspace-code-token--keyword').count() > 0);
      assert.equal(layout.overflow, false, JSON.stringify({ kind, width, layout }));
      await page.screenshot({ path: path.join(out, `prompt-full-width-${kind}-${width}.png`), animations: 'disabled' });
    }
  }
  checks.push('Result/review use syntax colours and line numbers matching the original; 60/40 code/constraints on desktop and stacked on mobile');
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(base + '/question-bank?completion=done');
  await page.route('**/api/questions/*/attempts*', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Synthetic history failure' }) }));
  await page.locator(`.qb-card[data-id="${q.id}"] .js-qb-detail`).click();
  await page.getByRole('tab', { name: 'Lịch sử trả lời' }).click();
  await page.getByText('Chưa tải được lịch sử trả lời.', { exact: true }).waitFor();
  await page.unroute('**/api/questions/*/attempts*');
  await page.locator('#qb-detail-panel-2').getByRole('button', { name: 'Thử tải lại' }).click();
  await page.locator('.qb-attempt').first().waitFor();
  assert.equal(await page.locator('.qb-attempt').count(), 2);
  await page.keyboard.press('Escape');
  await page.locator('#qb-modal').waitFor({ state: 'hidden' });
  await page.goto(base + '/question-bank?lang=en&completion=done');
  await page.locator('.qb-card:visible .js-qb-detail').first().click();
  await page.getByRole('tab', { name: 'Answer history' }).click();
  await page.locator('.qb-attempt').first().waitFor();
  assert.equal(await page.locator('.qb-attempt').count(), 2);
  assert.match(await page.locator('.qb-attempt').first().innerText(), /Important evidence 2/);
  await page.keyboard.press('Escape');
  await page.locator('[data-completion="not_done"]').click();
  await page.locator('.qb-card:visible .js-qb-detail').first().click();
  await page.getByRole('tab', { name: 'Answer history' }).click();
  await page.locator('.qb-attempt-empty').waitFor();
  await page.keyboard.press('Escape');
  await page.goto(base + '/question-bank?lang=vi');
  checks.push('Question tags, combined difficulty/status/search filters, URL restore, history newest-first with bold, working result link and error/retry');

  // User menu, keyboard, quick settings and responsive bounds.
  for (const width of [1440, 390, 320]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(base + '/question-bank');
    const account = page.locator('[data-user-menu-toggle]:visible').first();
    await account.focus(); await page.keyboard.press('Enter');
    await page.locator('#user-menu').waitFor();
    assert.equal(await page.locator('#user-menu form').getAttribute('action'), '/auth/logout');
    let bounds = await page.locator('#user-menu').boundingBox();
    assert(bounds.x >= 0 && bounds.x + bounds.width <= width);
    await page.keyboard.press('Escape');
    assert.equal(await account.evaluate(el => el === document.activeElement), true);
    await page.locator('[data-quick-settings-toggle]:visible').click();
    await page.locator('#quick-settings-popover').waitFor();
    await page.locator('#quick-settings-popover [data-theme-mode="dark"]').click();
    assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
    bounds = await page.locator('#quick-settings-popover').boundingBox();
    assert(bounds.x >= 0 && bounds.x + bounds.width <= width + 1);
    await page.screenshot({ path: path.join(out, `settings-${width}.png`), animations: 'disabled' });
    await page.keyboard.press('Escape');
    await page.locator('[data-quick-settings-toggle]:visible').click();
    await page.locator('#quick-settings-popover [data-theme-mode="light"]').click();
    await page.keyboard.press('Escape');
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    assert.equal(overflow, false);
  }
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(base + '/auth/account');
  assert.equal(await page.locator('#account-security form[action="/auth/logout"]').count(), 0);
  const sizes = await page.evaluate(() => ['.v2-sidebar__notif', '.v2-quick-settings__trigger'].map(selector => {
    const s = getComputedStyle(document.querySelector(selector)); return [s.fontSize, s.lineHeight, s.paddingTop, s.paddingLeft];
  }));
  assert.deepEqual(sizes[0], sizes[1]);
  checks.push('User menu + Escape focus, quick settings size matches notifications, dark/light controls, 320/390/1440 layouts');

  // The real completed fixture payload is replayed with explicit server states to test waiting.
  let completed;
  for (let tries = 0; tries < 50; tries++) {
    completed = await (await context.request.get(`${base}/api/sessions/${practiceId}/summary`)).json();
    if (completed.report?.status !== 'assessing') break;
    await sleep(100);
  }
  assert(completed.report && completed.outcomes.length === 1);
  const waiting = structuredClone(completed);
  waiting.report.status = 'assessing';
  waiting.report.overview.evaluated_count = 0;
  waiting.report.overview.answered_count = 1;
  waiting.outcomes[0].evaluation_status = 'processing';
  waiting.completed_question_count = 0;
  let phase = 'waiting';
  await page.route('**/api/sessions/*/summary*', route => route.fulfill({ status: phase === 'error' ? 503 : 200, contentType: 'application/json', body: JSON.stringify(phase === 'error' ? { detail: 'Synthetic summary failure' } : phase === 'waiting' ? waiting : completed) }));
  await page.goto(`${base}/sessions/${practiceId}/summary`);
  await page.locator('#summary-activity').waitFor();
  assert.equal(await page.locator('#summary-activity .activity-core svg path').count(), 1);
  assert(await page.locator('#summary-activity .activity-core svg').isVisible());
  assert.match(await page.locator('#summary-activity .activity-count').innerText(), /0\/1/);
  assert.equal(await page.locator('#summary-activity progress').evaluate(el => el.value), 0);
  await page.locator('#summary-activity').screenshot({ path: path.join(out, 'grading-wait.png'), animations: 'disabled' });
  phase = 'complete';
  await page.locator('#summary-activity').waitFor({ state: 'hidden', timeout: 12000 });
  phase = 'error';
  await page.reload();
  await page.locator('#summary-error').waitFor();
  assert.equal(await page.locator('#summary-activity').isVisible(), false);
  phase = 'complete';
  await page.locator('#summary-error').getByRole('button').click();
  await page.locator('#summary-content').waitFor();
  assert.equal(await page.locator('#summary-error').isVisible(), false);
  await page.unroute('**/api/sessions/*/summary*');
  checks.push('Grading uses true 0/1 counts, stops when complete, and recovers from a failed summary read (controlled network states)');

  const other = await browser.newContext();
  assert.equal((await other.request.get(`${base}/api/questions/${encodeURIComponent(q.id)}/attempts`)).status(), 401);
  await register(other, 'other');
  const privateHistory = await (await other.request.get(`${base}/api/questions/${encodeURIComponent(q.id)}/attempts`)).json();
  assert.equal(privateHistory.total, 0);
  await other.close();
  await page.goto(base + '/question-bank');
  await page.evaluate(() => sessionStorage.setItem('interviewus.account_profile_draft.v1', 'synthetic-private-draft'));
  await page.locator('[data-user-menu-toggle]:visible').click();
  await Promise.all([page.waitForURL('**/auth/login'), page.locator('#user-menu button[type="submit"]').click()]);
  assert.equal((await (await context.request.get(base + '/auth/me')).json()).authenticated, false);
  assert.equal(await page.evaluate(() => sessionStorage.getItem('interviewus.account_profile_draft.v1')), null);
  checks.push('Question history is private to its owner; menu POST logout signs out this browser');
  assert.deepEqual(errors, []);
  fs.writeFileSync(path.join(out, 'report.json'), JSON.stringify({ passed: true, checks, errors }, null, 2));
  console.log(JSON.stringify({ passed: true, checks, artifacts: out }, null, 2));
})().catch(error => {
  fs.mkdirSync(out, { recursive: true });
  fs.writeFileSync(path.join(out, 'report.json'), JSON.stringify({ passed: false, checks, errors, failure: error.stack, serverLog: serverLog.slice(-1500) }, null, 2));
  console.error(error);
  process.exitCode = 1;
}).finally(async () => {
  await browser?.close();
  if (server && server.exitCode === null) {
    // On Windows the venv launcher owns a child interpreter. Kill only this test server tree.
    if (process.platform === 'win32') await new Promise(resolve => spawn('taskkill', ['/PID', String(server.pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' }).on('close', resolve));
    else server.kill();
  }
});
